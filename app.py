import pandas as pd
import streamlit as st
from degerlendir import listeyi_degerlendir

st.set_page_config(page_title="Türkçe Uyaran Değerlendirme Paneli", layout="wide")
st.title("Türkçe Psikodilbilimsel Uyaran Değerlendirme Paneli")
st.caption("Yalnızca uyaran listesi kontrolü içindir; katılımcı verisi içermez.")

with st.sidebar:
    st.header("1. Veri Yükleme")
    sozluk_dosya = st.file_uploader("Referans Sözlükçe CSV (sütun: sozcuk, opsiyonel: frekans)", type=["csv"])
    uyaran_dosya = st.file_uploader("Uyaran Listesi CSV (sütun: uyaran, opsiyonel: tur, kaynak_sozcuk)", type=["csv"])

    st.header("2. Komşuluk Eşikleri")
    sik_esik_n = st.number_input("Yüksek Sıklıklı Sözcük Havuzu (İlk N)", min_value=500, max_value=50000, value=5000, step=500)
    max_sik_komsu = st.slider("İzin Verilen Maks. Sık Komşu (Lev=1)", 0, 5, 1)
    min_old20 = st.slider("Minimum OLD20 / PLD20 Eşiği", 1.0, 3.5, 1.80, 0.05)

if sozluk_dosya and uyaran_dosya:
    sozluk_df = pd.read_csv(sozluk_dosya)
    uyaran_df = pd.read_csv(uyaran_dosya)

    if "sozcuk" not in sozluk_df.columns or "uyaran" not in uyaran_df.columns:
        st.error("Referans dosyada 'sozcuk', uyaran dosyasında 'uyaran' sütunu bulunmalıdır.")
        st.stop()

    with st.spinner("Komşuluk yoğunluğu metrikleri hesaplanıyor..."):
        rapor_df = listeyi_degerlendir(
            uyaran_df=uyaran_df,
            sozluk_df=sozluk_df,
            sik_esik_ilk_n=int(sik_esik_n),
            max_sik_komsu=max_sik_komsu,
            min_old20=min_old20,
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Uyaran", len(rapor_df))
    c2.metric("Eşiği Geçen", int((rapor_df["degerlendirme"] == "Uygun").sum()))
    c3.metric("İnceleme Gereken", int((rapor_df["degerlendirme"] != "Uygun").sum()))
    c4.metric("Ortalama OLD20/PLD20", round(rapor_df["old20_pld20"].mean(), 3))

    if "tur" in rapor_df.columns:
        st.subheader("Koşul Bazlı İstatistiksel Özet (Gerçek vs. Psödo)")
        ozet = (
            rapor_df.groupby("tur")[["uzunluk", "coltheart_n", "lev1_n", "old20_pld20", "sik_komsu_sayisi"]]
            .agg(["mean", "std"])
            .round(3)
        )
        st.dataframe(ozet, use_container_width=True)

    st.subheader("Madde Bazlı Değerlendirme Tablosu")
    sadece_riskli = st.checkbox("Yalnızca inceleme gereken maddeleri göster")
    gosterilecek = rapor_df[rapor_df["degerlendirme"] != "Uygun"] if sadece_riskli else rapor_df
    st.dataframe(gosterilecek, use_container_width=True)

    csv_cikti = rapor_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="Değerlendirme Raporunu CSV Olarak İndir",
        data=csv_cikti,
        file_name="uyaran_degerlendirme_raporu.csv",
        mime="text/csv",
    )
else:
    st.info("Başlamak için sol menüden referans sözlükçe ve uyaran listesi CSV dosyalarını yükleyin.")
