from pathlib import Path
import pandas as pd
import streamlit as st
from degerlendir import buyuk_unlu_uyumu, listeyi_degerlendir, ses_iskeleti, tr_kucult

st.set_page_config(page_title="Türkçe Uyaran Değerlendirme Paneli", layout="wide")
st.title("Türkçe Psikodilbilimsel Uyaran Değerlendirme Paneli")
st.caption("Yalnızca uyaran listesi kontrolü içindir; katılımcı verisi içermez.")


def csv_oku(kaynak) -> pd.DataFrame:
    return pd.read_csv(kaynak, sep=None, engine="python", encoding="utf-8-sig")


def varsayilan_dosya_bul(aday_yollar: list[str]) -> Path | None:
    for yol in aday_yollar:
        p = Path(yol)
        if p.exists():
            return p
    return None


varsayilan_uyaran = varsayilan_dosya_bul(["uyaranlar_v1.csv", "data/uyaranlar_v1.csv"])
varsayilan_sozluk = varsayilan_dosya_bul(["referans_sozluk.csv", "data/referans_sozluk.csv"])

with st.sidebar:
    st.header("1. Veri Yükleme")
    uyaran_dosya = st.file_uploader(
        "Uyaran Listesi CSV (sütun: uyaran)", type=["csv"]
    )
    if uyaran_dosya is None and varsayilan_uyaran:
        st.success(f"GitHub'dan otomatik bulundu: `{varsayilan_uyaran}`")

    sozluk_dosya = st.file_uploader(
        "Referans Sözlükçe CSV (opsiyonel — komşuluk hesabı için)", type=["csv"]
    )
    if sozluk_dosya is None and varsayilan_sozluk:
        st.success(f"GitHub'dan otomatik bulundu: `{varsayilan_sozluk}`")

    st.header("2. Komşuluk Eşikleri")
    sik_esik_n = st.number_input(
        "Yüksek Sıklıklı Sözcük Havuzu (İlk N)",
        min_value=500,
        max_value=50000,
        value=5000,
        step=500,
    )
    max_sik_komsu = st.slider("İzin Verilen Maks. Sık Komşu (Lev=1)", 0, 5, 1)
    min_old20 = st.slider("Minimum OLD20 / PLD20 Eşiği", 1.0, 3.5, 1.80, 0.05)

uyaran_kaynak = uyaran_dosya if uyaran_dosya is not None else varsayilan_uyaran
sozluk_kaynak = sozluk_dosya if sozluk_dosya is not None else varsayilan_sozluk

if "calisti" not in st.session_state:
    st.session_state["calisti"] = False

if uyaran_kaynak is None:
    st.info("Başlamak için sol menüden `uyaranlar_v1.csv` dosyasını yükleyin (veya GitHub deposuna ekleyin).")
    st.stop()

if st.button("Değerlendirmeyi Başlat", type="primary"):
    st.session_state["calisti"] = True

if not st.session_state["calisti"]:
    st.info("Dosya hazır. Sonuçları görmek için yukarıdaki **Değerlendirmeyi Başlat** butonuna tıklayın.")
    st.stop()

uyaran_df = csv_oku(uyaran_kaynak).reset_index(drop=True)
if "uyaran" not in uyaran_df.columns:
    st.error("Uyaran dosyasında `uyaran` sütunu bulunmalıdır.")
    st.stop()

if sozluk_kaynak is not None:
    sozluk_df = csv_oku(sozluk_kaynak)
    if "sozcuk" not in sozluk_df.columns:
        st.error("Referans sözlükçe dosyasında `sozcuk` sütunu bulunmalıdır.")
        st.stop()

    with st.spinner("Komşuluk yoğunluğu metrikleri hesaplanıyor..."):
        rapor_df = listeyi_degerlendir(
            uyaran_df=uyaran_df,
            sozluk_df=sozluk_df,
            sik_esik_ilk_n=int(sik_esik_n),
            max_sik_komsu=max_sik_komsu,
            min_old20=min_old20,
        )

    for ekstra in ["cift_no", "grup", "somutluk_ort", "imgelem_ort", "goz2003_siklik"]:
        if ekstra in uyaran_df.columns and ekstra not in rapor_df.columns:
            rapor_df[ekstra] = uyaran_df[ekstra]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Uyaran", len(rapor_df))
    c2.metric("Eşiği Geçen", int((rapor_df["degerlendirme"] == "Uygun").sum()))
    c3.metric("İnceleme Gereken", int((rapor_df["degerlendirme"] != "Uygun").sum()))
    c4.metric("Ortalama OLD20/PLD20", round(rapor_df["old20_pld20"].mean(), 3))

    if "tur" in rapor_df.columns:
        st.subheader("Koşul Bazlı İstatistiksel Özet (Gerçek vs. Psödo)")
        ozet = (
            rapor_df.groupby("tur")[
                ["uzunluk", "coltheart_n", "lev1_n", "old20_pld20", "sik_komsu_sayisi"]
            ]
            .agg(["mean", "std"])
            .round(3)
        )
        st.dataframe(ozet, use_container_width=True)

    st.subheader("Madde Bazlı Değerlendirme Tablosu")
    sadece_riskli = st.checkbox("Yalnızca inceleme gereken maddeleri göster")
    gosterilecek = (
        rapor_df[rapor_df["degerlendirme"] != "Uygun"] if sadece_riskli else rapor_df
    )
    st.dataframe(gosterilecek, use_container_width=True)
else:
    st.warning(
        "Referans sözlükçe (`referans_sozluk.csv`) henüz yüklenmediği için şu an yalnızca yapısal ve grup özetleri gösteriliyor. "
        "Coltheart's N ve OLD20/PLD20 hesaplaması için sol menüden referans sözlükçe CSV yükleyin."
    )

    rapor_df = uyaran_df.copy()
    rapor_df["uyaran_temiz"] = rapor_df["uyaran"].map(tr_kucult)
    rapor_df["uzunluk"] = rapor_df["uyaran_temiz"].str.len()
    rapor_df["iskelet"] = rapor_df["uyaran_temiz"].map(ses_iskeleti)
    rapor_df["buyuk_unlu_uyumu"] = rapor_df["uyaran_temiz"].map(buyuk_unlu_uyumu)

    c1, c2, c3 = st.columns(3)
    c1.metric("Toplam Uyaran", len(rapor_df))
    c2.metric("Ünlü Uyumuna Uyan", int(rapor_df["buyuk_unlu_uyumu"].sum()))
    c3.metric("Ortalama Uzunluk", round(rapor_df["uzunluk"].mean(), 2))

    if "grup" in rapor_df.columns and "tur" in rapor_df.columns:
        st.subheader("Grup Bazlı Özet (Gerçek Sözcükler)")
        sayisal = [
            col
            for col in ["uzunluk", "imgelem_ort", "somutluk_ort", "goz2003_siklik"]
            if col in rapor_df.columns
        ]
        gercek_df = rapor_df[rapor_df["tur"] == "gercek"]
        if sayisal and not gercek_df.empty:
            st.dataframe(
                gercek_df.groupby("grup")[sayisal].agg(["mean", "std"]).round(2),
                use_container_width=True,
            )

    st.subheader("Yüklenen Uyaran Tablosu")
    st.dataframe(rapor_df, use_container_width=True)

csv_cikti = rapor_df.to_csv(index=False).encode("utf-8-sig")
st.download_button(
    label="Raporu CSV Olarak İndir",
    data=csv_cikti,
    file_name="uyaran_degerlendirme_raporu.csv",
    mime="text/csv",
)
