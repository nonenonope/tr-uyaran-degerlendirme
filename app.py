import os
import pandas as pd
import streamlit as st
from degerlendir import (
    denklik_tablosu_hesapla,
    grup_ozeti_hazirla,
    listeyi_degerlendir,
    wordfreq_sozluk_olustur,
)

st.set_page_config(page_title="Türkçe Uyaran Değerlendirme Paneli", layout="wide")
st.title("Türkçe Psikodilbilimsel Uyaran Değerlendirme Paneli")
st.caption("Yalnızca uyaran listesi kontrolü içindir; katılımcı verisi içermez.")


def csv_oku(kaynak) -> pd.DataFrame:
    df = pd.read_csv(kaynak, sep=None, engine="python", encoding="utf-8-sig")
    df.columns = [str(c).replace("\ufeff", "").strip() for c in df.columns]
    return df


@st.cache_data(show_spinner=False)
def dahili_sozluk_getir(boyut: int) -> pd.DataFrame:
    return wordfreq_sozluk_olustur(sozcuk_sayisi=boyut)


with st.sidebar:
    st.header("1. Referans Sözlükçe")
    sozluk_secenekleri = ["Otomatik Türkçe Sözlükçe (wordfreq)", "Kendi CSV Dosyamı Yükle"]
    if os.path.exists("sozluk_olker_2011.csv"):
        sozluk_secenekleri.insert(1, "Depodaki Ölker (2011) Sözlüğü")

    sozluk_kaynagi = st.radio("Birincil kaynak", sozluk_secenekleri)

    sozluk_df = None
    if sozluk_kaynagi == "Otomatik Türkçe Sözlükçe (wordfreq)":
        sozluk_boyutu = st.slider(
            "Sözlükçe büyüklüğü", min_value=10000, max_value=60000, value=40000, step=5000
        )
        with st.spinner("Türkçe referans sözlükçe hazırlanıyor..."):
            sozluk_df = dahili_sozluk_getir(sozluk_boyutu)
        st.caption(f"Hazır: {len(sozluk_df):,} yüzey biçim (Zipf sıklığı ile)")
    elif sozluk_kaynagi == "Depodaki Ölker (2011) Sözlüğü":
        sozluk_df = csv_oku("sozluk_olker_2011.csv")
        st.caption(f"Hazır: {len(sozluk_df):,} madde başı (Ölker, 2011)")
    else:
        sozluk_dosya = st.file_uploader(
            "Birincil Sözlükçe CSV (sütun: sozcuk)", type=["csv"]
        )
        if sozluk_dosya:
            sozluk_df = csv_oku(sozluk_dosya)

    sozluk2_dosya = st.file_uploader(
        "İsteğe Bağlı 2. Sözlükçe CSV (örn. Sayın & Doğan 2024)", type=["csv"]
    )
    sozluk2_df = None
    if sozluk2_dosya is not None:
        sozluk2_df = csv_oku(sozluk2_dosya)
    elif os.path.exists("sozluk_sayin_dogan_2024.csv"):
        if st.checkbox("Depodaki Sayın & Doğan (2024) listesini 2. sözlükçe olarak ekle", value=True):
            sozluk2_df = csv_oku("sozluk_sayin_dogan_2024.csv")

    st.header("2. Uyaran Listesi")
    uyaran_dosya = st.file_uploader("Uyaran Listesi CSV (sütun: uyaran)", type=["csv"])

    st.header("3. Psödo Komşuluk Eşikleri")
    sik_esik_n = st.number_input(
        "Yüksek Sıklıklı Havuz (İlk N sözcük)",
        min_value=500,
        max_value=50000,
        value=5000,
        step=500,
    )
    max_sik_komsu = st.slider("İzin Verilen Maks. Sık Komşu (Lev=1)", 0, 5, 1)
    min_old20 = st.slider(
        "Minimum OLD20 / PLD20 Eşiği",
        1.0,
        3.5,
        1.65,
        0.05,
        help="4–5 harfli Türkçe yüzey biçim sözlüklerinde 1.60–1.75 bandı önerilir.",
    )

uyaran_df = None
if uyaran_dosya is not None:
    uyaran_df = csv_oku(uyaran_dosya)
elif os.path.exists("uyaranlar_v2.csv"):
    uyaran_df = csv_oku("uyaranlar_v2.csv")
    st.info("Depodaki `uyaranlar_v2.csv` otomatik yüklendi.")
elif os.path.exists("uyaranlar_v1.csv"):
    uyaran_df = csv_oku("uyaranlar_v1.csv")
    st.info("Depodaki `uyaranlar_v1.csv` otomatik yüklendi.")

if sozluk_df is not None and uyaran_df is not None:
    if "sozcuk" not in sozluk_df.columns or "uyaran" not in uyaran_df.columns:
        st.error("Referans dosyada 'sozcuk', uyaran dosyasında 'uyaran' sütunu bulunmalıdır.")
        st.stop()
    if sozluk2_df is not None and "sozcuk" not in sozluk2_df.columns:
        st.error("2. sözlükçe dosyasında da 'sozcuk' sütunu bulunmalıdır.")
        st.stop()

    with st.spinner("Komşuluk yoğunluğu ve grup denklik testleri hesaplanıyor..."):
        rapor_df = listeyi_degerlendir(
            uyaran_df=uyaran_df,
            sozluk_df=sozluk_df,
            sozluk2_df=sozluk2_df,
            sik_esik_ilk_n=int(sik_esik_n),
            max_sik_komsu=max_sik_komsu,
            min_old20=min_old20,
        )

    # En kritik değerlendirme sütunlarını tablonun en soluna çek
    oncelikli = [
        "cift_no", "uyaran", "tur", "kaynak_sozcuk", "degerlendirme",
        "sozlukcede_var", "old20_pld20", "sik_komsu_sayisi", "sik_komsular",
        "sozluk2_var", "old20_sozluk2", "coltheart_n", "lev1_n",
    ]
    sirali_sutunlar = [c for c in oncelikli if c in rapor_df.columns] + [
        c for c in rapor_df.columns if c not in oncelikli
    ]
    rapor_df = rapor_df[sirali_sutunlar]

    psodo_df = rapor_df[rapor_df["tur"] == "psodo"] if "tur" in rapor_df.columns else rapor_df

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Uyaran", len(rapor_df))
    c2.metric("Eşiği Geçen Psödo", int((psodo_df["degerlendirme"] == "Uygun").sum()))
    c3.metric("Revizyon Gereken Psödo", int((psodo_df["degerlendirme"] != "Uygun").sum()))
    c4.metric("Psödo Ort. OLD20/PLD20", round(psodo_df["old20_pld20"].mean(), 3))

    tab1, tab2, tab3 = st.tabs(
        ["Madde Bazlı Değerlendirme", "Koşul ve Grup Özetleri", "Grup Denklik Testleri"]
    )

    with tab1:
        filtre_secim = st.radio(
            "Gösterim",
            ["Tümü", "Yalnızca Psödosözcükler", "Yalnızca Revizyon Gereken Psödosözcükler"],
            horizontal=True,
        )
        if filtre_secim == "Yalnızca Psödosözcükler":
            gosterilecek = psodo_df
        elif filtre_secim == "Yalnızca Revizyon Gereken Psödosözcükler":
            gosterilecek = psodo_df[psodo_df["degerlendirme"] != "Uygun"]
        else:
            gosterilecek = rapor_df

        st.dataframe(gosterilecek, use_container_width=True, hide_index=True)
        st.download_button(
            label="Madde Raporunu CSV İndir",
            data=rapor_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="uyaran_madde_raporu.csv",
            mime="text/csv",
        )

    with tab2:
        if "tur" in rapor_df.columns:
            st.subheader("Gerçek vs. Psödosözcük Karşılaştırması")
            kosul_ozet = (
                rapor_df.groupby("tur")
                .agg(
                    n=("uyaran", "count"),
                    uzunluk_ort=("uzunluk", "mean"),
                    uzunluk_ss=("uzunluk", "std"),
                    coltheart_n_ort=("coltheart_n", "mean"),
                    lev1_n_ort=("lev1_n", "mean"),
                    old20_ort=("old20_pld20", "mean"),
                    old20_ss=("old20_pld20", "std"),
                    sik_komsu_ort=("sik_komsu_sayisi", "mean"),
                )
                .round(3)
                .reset_index()
            )
            st.dataframe(kosul_ozet, use_container_width=True, hide_index=True)

        grup_ozet = grup_ozeti_hazirla(rapor_df)
        if not grup_ozet.empty:
            st.subheader("4 Gerçek Sözcük Grubu Özeti")
            st.dataframe(grup_ozet, use_container_width=True, hide_index=True)
            st.download_button(
                label="Grup Özetini CSV İndir",
                data=grup_ozet.to_csv(index=False).encode("utf-8-sig"),
                file_name="grup_ozeti.csv",
                mime="text/csv",
            )

    with tab3:
        denklik_df = denklik_tablosu_hesapla(rapor_df)
        if not denklik_df.empty:
            st.subheader("4 Grup Arası İstatistiksel Denklik (ANOVA & Kruskal-Wallis)")
            st.caption(
                "Amaç: Somutluk ve sıklıkta anlamlı fark (p < 0.05) oluşurken, harf uzunluğu ve OLD20 gibi kontrol değişkenlerinde denge (p >= 0.05) sağlamaktır."
            )
            st.dataframe(denklik_df, use_container_width=True, hide_index=True)
            st.download_button(
                label="Denklik Tablosunu CSV İndir",
                data=denklik_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="grup_denklik_testleri.csv",
                mime="text/csv",
            )
else:
    st.info("Sol menüden uyaran listesi CSV dosyasını yükleyin.")
