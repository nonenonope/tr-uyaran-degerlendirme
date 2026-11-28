import pandas as pd
from rapidfuzz.distance import Levenshtein

UNLULER = set("aeıioöuü")
KALIN_UNLULER = set("aıou")
INCE_UNLULER = set("eiöü")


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


def madde_degerlendir(
    aday: str,
    sozlukce: list[str],
    sozlukce_kumesi: set[str],
    sik_sozcukler: list[str],
    max_sik_komsu: int = 1,
    min_old20: float = 1.80,
) -> dict:
    aday_temiz = tr_kucult(aday)
    uzunluk = len(aday_temiz)

    coltheart_n = sum(
        1
        for w in sozlukce
        if len(w) == uzunluk and sum(c1 != c2 for c1, c2 in zip(aday_temiz, w)) == 1
    )

    uzakliklar = sorted(Levenshtein.distance(aday_temiz, w) for w in sozlukce)
    lev1_n = sum(1 for d in uzakliklar if d == 1)
    k = min(20, len(uzakliklar))
    old20 = round(sum(uzakliklar[:k]) / k, 3) if k > 0 else 0.0

    sik_komsular = [
        w for w in sik_sozcukler if Levenshtein.distance(aday_temiz, w) == 1
    ]

    sozlukcede_var = aday_temiz in sozlukce_kumesi
    risk_notlari = []
    if sozlukcede_var:
        risk_notlari.append("Sözlükçede mevcut")
    if len(sik_komsular) > max_sik_komsu:
        risk_notlari.append("Yüksek sıklıklı komşu fazla")
    if old20 < min_old20:
        risk_notlari.append("OLD20/PLD20 düşük (çağrışım riski)")

    return {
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
        "degerlendirme": "Uygun" if not risk_notlari else " | ".join(risk_notlari),
    }


def listeyi_degerlendir(
    uyaran_df: pd.DataFrame,
    sozluk_df: pd.DataFrame,
    sik_esik_ilk_n: int = 5000,
    max_sik_komsu: int = 1,
    min_old20: float = 1.80,
) -> pd.DataFrame:
    sozluk_df = sozluk_df.copy()
    sozluk_df["sozcuk"] = sozluk_df["sozcuk"].map(tr_kucult)
    sozluk_df = sozluk_df[sozluk_df["sozcuk"] != ""].drop_duplicates("sozcuk")

    if "frekans" in sozluk_df.columns:
        sozluk_df = sozluk_df.sort_values("frekans", ascending=False)

    sozlukce = sozluk_df["sozcuk"].tolist()
    sozlukce_kumesi = set(sozlukce)
    sik_sozcukler = sozlukce[:sik_esik_ilk_n]

    sonuclar = []
    for _, satir in uyaran_df.iterrows():
        metrikler = madde_degerlendir(
            aday=satir["uyaran"],
            sozlukce=sozlukce,
            sozlukce_kumesi=sozlukce_kumesi,
            sik_sozcukler=sik_sozcukler,
            max_sik_komsu=max_sik_komsu,
            min_old20=min_old20,
        )
        if "tur" in uyaran_df.columns:
            metrikler["tur"] = satir["tur"]
        if "kaynak_sozcuk" in uyaran_df.columns:
            metrikler["kaynak_sozcuk"] = satir["kaynak_sozcuk"]
        sonuclar.append(metrikler)

    return pd.DataFrame(sonuclar)
