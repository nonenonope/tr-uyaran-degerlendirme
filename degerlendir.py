import re
import numpy as np
import pandas as pd
from rapidfuzz import process
from rapidfuzz.distance import Levenshtein
from scipy import stats

UNLULER = set("aeıioöuü")
KALIN_UNLULER = set("aıou")
INCE_UNLULER = set("eiöü")
TR_SOZCUK_DESEN = re.compile(r"^[abcçdefgğhıijklmnoöprsştuüvyz]{2,15}$")


def tr_kucult(metin: str) -> str:
    return str(metin).replace("I", "ı").replace("İ", "i").lower().strip()


def ses_iskeleti(sozcuk: str) -> str:
    return "".join("V" if h in UNLULER else "C" for h in sozcuk)


def buyuk_unlu_uyumu(sozcuk: str) -> bool:
    unluler = [h for h in sozcuk if h in UNLULER]
    if not unluler:
        return False
    kalin_var = any(u in KALIN_UNLULER for u in unluler)
    ince_var = any(u in INCE_UNLULER for u in unluler)
    return not (kalin_var and ince_var)


def wordfreq_sozluk_olustur(sozcuk_sayisi: int = 40000) -> pd.DataFrame:
    from wordfreq import top_n_list, zipf_frequency

    ham_liste = top_n_list("tr", int(sozcuk_sayisi * 1.4))
    satirlar = []
    gorulen = set()

    for w in ham_liste:
        temiz = tr_kucult(w)
        if temiz not in gorulen and TR_SOZCUK_DESEN.match(temiz):
            gorulen.add(temiz)
            satirlar.append(
                {
                    "sozcuk": temiz,
                    "frekans": round(zipf_frequency(temiz, "tr"), 3),
                }
            )
            if len(satirlar) >= sozcuk_sayisi:
                break

    return pd.DataFrame(satirlar)


def _sozluk_hazirla(sozluk_df: pd.DataFrame) -> list[str]:
    df = sozluk_df.copy()
    df["sozcuk"] = df["sozcuk"].map(tr_kucult)
    df = df[df["sozcuk"] != ""].drop_duplicates("sozcuk")
    if "frekans" in df.columns:
        df = df.sort_values("frekans", ascending=False)
    return df["sozcuk"].tolist()


def listeyi_degerlendir(
    uyaran_df: pd.DataFrame,
    sozluk_df: pd.DataFrame,
    sozluk2_df: pd.DataFrame | None = None,
    sik_esik_ilk_n: int = 5000,
    max_sik_komsu: int = 1,
    min_old20: float = 1.65,
) -> pd.DataFrame:
    sozlukce = _sozluk_hazirla(sozluk_df)
    if not sozlukce:
        return pd.DataFrame()

    sozlukce_kumesi = set(sozlukce)
    uzunluk_gruplari: dict[int, list[str]] = {}
    for w in sozlukce:
        uzunluk_gruplari.setdefault(len(w), []).append(w)

    adaylar = uyaran_df["uyaran"].map(tr_kucult).tolist()
    uzaklik_matrisi = process.cdist(adaylar, sozlukce, scorer=Levenshtein.distance)
    sik_limit = min(sik_esik_ilk_n, len(sozlukce))

    sozlukce2 = _sozluk_hazirla(sozluk2_df) if sozluk2_df is not None else []
    sozlukce2_kumesi = set(sozlukce2)
    uzaklik_matrisi2 = (
        process.cdist(adaylar, sozlukce2, scorer=Levenshtein.distance)
        if sozlukce2
        else None
    )

    sonuclar = []
    for i, (_, satir) in enumerate(uyaran_df.iterrows()):
        aday_temiz = adaylar[i]
        uzunluk = len(aday_temiz)
        uzakliklar = uzaklik_matrisi[i]

        sozlukcede_var = aday_temiz in sozlukce_kumesi
        coltheart_n = sum(
            1
            for w in uzunluk_gruplari.get(uzunluk, [])
            if w != aday_temiz and sum(c1 != c2 for c1, c2 in zip(aday_temiz, w)) == 1
        )
        lev1_n = int(np.sum(uzakliklar == 1))

        diger_uzakliklar = np.sort(uzakliklar[uzakliklar > 0])
        k = min(20, len(diger_uzakliklar))
        old20 = round(float(np.mean(diger_uzakliklar[:k])), 3) if k > 0 else 0.0

        sik_idx = np.where(uzakliklar[:sik_limit] == 1)[0]
        sik_komsular = [sozlukce[idx] for idx in sik_idx]

        tur_degeri = (
            tr_kucult(satir["tur"])
            if "tur" in uyaran_df.columns and pd.notna(satir["tur"])
            else ""
        )

        if tur_degeri in ("gercek", "gerçek"):
            degerlendirme = (
                "Gerçek Sözcük" if sozlukcede_var else "Gerçek (Referansta yok)"
            )
        else:
            risk_notlari = []
            if sozlukcede_var:
                risk_notlari.append("Sözlükçede mevcut")
            if len(sik_komsular) > max_sik_komsu:
                risk_notlari.append("Yüksek sıklıklı komşu fazla")
            if old20 < min_old20:
                risk_notlari.append("OLD20/PLD20 düşük (çağrışım riski)")
            degerlendirme = "Uygun" if not risk_notlari else " | ".join(risk_notlari)

        kayit = satir.to_dict()
        kayit.pop("Unnamed: 0", None)
        kayit.update(
            {
                "uyaran": aday_temiz,
                "uzunluk": uzunluk,
                "iskelet": ses_iskeleti(aday_temiz),
                "buyuk_unlu_uyumu": buyuk_unlu_uyumu(aday_temiz),
                "sozlukcede_var": sozlukcede_var,
                "coltheart_n": coltheart_n,
                "lev1_n": lev1_n,
                "old20_pld20": old20,
                "sik_komsu_sayisi": len(sik_komsular),
                "sik_komsular": ", ".join(sik_komsular[:8]),
                "degerlendirme": degerlendirme,
            }
        )

        if uzaklik_matrisi2 is not None:
            u2 = uzaklik_matrisi2[i]
            diger2 = np.sort(u2[u2 > 0])
            k2 = min(20, len(diger2))
            kayit["sozluk2_var"] = aday_temiz in sozlukce2_kumesi
            kayit["old20_sozluk2"] = round(float(np.mean(diger2[:k2])), 3) if k2 > 0 else 0.0

        sonuclar.append(kayit)

    return pd.DataFrame(sonuclar)


def grup_ozeti_hazirla(rapor_df: pd.DataFrame) -> pd.DataFrame:
    if "grup" not in rapor_df.columns:
        return pd.DataFrame()

    df = rapor_df.copy()
    if "tur" in df.columns:
        df = df[df["tur"].map(tr_kucult).isin(["gercek", "gerçek"])]

    if df.empty:
        return pd.DataFrame()

    if "goz2003_siklik" in df.columns:
        df["log10_siklik"] = np.log10(df["goz2003_siklik"].clip(lower=1))

    satirlar = []
    for grup_adi, g in df.groupby("grup"):
        satir = {"grup": grup_adi, "n": len(g)}
        for sutun, etiket in [
            ("uzunluk", "uzunluk"),
            ("imgelem_ort", "imgelem"),
            ("somutluk_ort", "somutluk"),
            ("goz2003_siklik", "goz2003_siklik"),
            ("log10_siklik", "log10_siklik"),
            ("old20_pld20", "old20_pld20"),
        ]:
            if sutun in g.columns and g[sutun].notna().any():
                satir[f"{etiket}_ort"] = round(float(g[sutun].mean()), 2)
                satir[f"{etiket}_ss"] = round(float(g[sutun].std()), 2)
                if sutun == "goz2003_siklik":
                    satir["goz2003_siklik_medyan"] = round(float(g[sutun].median()), 1)
        satirlar.append(satir)

    return pd.DataFrame(satirlar)


def denklik_tablosu_hesapla(rapor_df: pd.DataFrame) -> pd.DataFrame:
    if "grup" not in rapor_df.columns:
        return pd.DataFrame()

    df = rapor_df.copy()
    if "tur" in df.columns:
        df = df[df["tur"].map(tr_kucult).isin(["gercek", "gerçek"])]

    if "goz2003_siklik" in df.columns:
        df["log10_siklik"] = np.log10(df["goz2003_siklik"].clip(lower=1))

    degiskenler = [
        ("uzunluk", "Harf Uzunluğu"),
        ("imgelem_ort", "İmgelem"),
        ("somutluk_ort", "Somutluk"),
        ("log10_siklik", "Log10 Sıklık (Göz 2003)"),
        ("old20_pld20", "OLD20 / PLD20"),
    ]

    satirlar = []
    for sutun, etiket in degiskenler:
        if sutun not in df.columns:
            continue
        gruplar = [
            g[sutun].dropna().values
            for _, g in df.groupby("grup")
            if g[sutun].notna().sum() >= 2
        ]
        if len(gruplar) < 2:
            continue

        f_stat, anova_p = stats.f_oneway(*gruplar)
        h_stat, kw_p = stats.kruskal(*gruplar)
        satirlar.append(
            {
                "degisken": etiket,
                "anova_F": round(float(f_stat), 3),
                "anova_p": round(float(anova_p), 4),
                "kruskal_H": round(float(h_stat), 3),
                "kruskal_p": round(float(kw_p), 4),
                "yorum": "Dengeli (p >= 0.05)" if kw_p >= 0.05 else "Gruplar arası fark var (p < 0.05)",
            }
        )

    return pd.DataFrame(satirlar)
