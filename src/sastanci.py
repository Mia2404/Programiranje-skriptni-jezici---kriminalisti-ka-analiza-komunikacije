import pandas as pd


def _kljuc_broja(broj: str):
    return (0, int(broj), broj) if broj.isdigit() else (1, 0, broj)


def istovremene_lokacije(df_kom: pd.DataFrame, prozor_min: int = 60) -> pd.DataFrame:
    pozivi = df_kom.dropna(subset=["stanica_id", "vrijeme"])[["pozivatelj", "stanica_id", "vrijeme"]]
    prozor = pd.Timedelta(minutes=prozor_min)
    redci = []
    for stanica, grupa in pozivi.groupby("stanica_id"):
        grupa = grupa.sort_values("vrijeme")
        osobe = grupa["pozivatelj"].to_numpy()
        vremena = grupa["vrijeme"].to_numpy()
        for i in range(len(grupa)):
            j = i + 1
            while j < len(grupa) and vremena[j] - vremena[i] <= prozor:
                if osobe[i] != osobe[j]:
                    a, b = sorted((osobe[i], osobe[j]), key=_kljuc_broja)
                    redci.append((a, b, stanica, pd.Timestamp(vremena[i]).normalize()))
                j += 1
    return pd.DataFrame(redci, columns=["osoba_a", "osoba_b", "stanica_id", "dan"])


def susreti(df_kom: pd.DataFrame, prozor_min: int = 60) -> pd.DataFrame:
    lokacije = istovremene_lokacije(df_kom, prozor_min)
    if lokacije.empty:
        return pd.DataFrame(columns=["osoba_a", "osoba_b", "dana", "stanice"])
    tablica = lokacije.groupby(["osoba_a", "osoba_b"]).agg(
        dana=("dan", "nunique"),
        stanice=("stanica_id", lambda s: ", ".join(sorted(set(s), key=_kljuc_broja))),
    ).reset_index()
    kljuc = tablica.apply(lambda r: (-r["dana"], _kljuc_broja(r["osoba_a"]), _kljuc_broja(r["osoba_b"])), axis=1)
    return tablica.iloc[sorted(range(len(tablica)), key=lambda i: kljuc.iloc[i])].reset_index(drop=True)


def prvih_k_parova(tablica: pd.DataFrame, k: int = 10) -> pd.DataFrame:
    if tablica.empty:
        return tablica
    granica = tablica["dana"].iloc[min(k, len(tablica)) - 1]
    return tablica[tablica["dana"] >= granica].reset_index(drop=True)


def parovi_iz_skupa(tablica: pd.DataFrame, skup) -> pd.DataFrame:
    skup = set(skup)
    rang = tablica["dana"].rank(method="min", ascending=False).astype(int)
    oznaka = tablica["osoba_a"].isin(skup) & tablica["osoba_b"].isin(skup)
    return tablica.assign(rang=rang)[oznaka].reset_index(drop=True)
