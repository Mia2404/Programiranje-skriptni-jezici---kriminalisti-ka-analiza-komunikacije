import pandas as pd

from src import analysis


def kontakti(df_kom: pd.DataFrame, broj: str) -> set:
    kao_pozivatelj = df_kom.loc[df_kom["pozivatelj"] == broj, "primatelj"]
    kao_primatelj = df_kom.loc[df_kom["primatelj"] == broj, "pozivatelj"]
    return (set(kao_pozivatelj) | set(kao_primatelj)) - {broj}


def jaccard(a: set, b: set) -> float:
    unija = a | b
    return len(a & b) / len(unija) if unija else 0.0


def _kljuc_broja(broj: str):
    return (0, int(broj), broj) if broj.isdigit() else (1, 0, broj)


def _zajednicki_broj(slicnosti: dict, najbolji: list):
    brojevi = {slicnosti[b][1] for b in najbolji}
    if not najbolji:
        return 0
    return brojevi.pop() if len(brojevi) == 1 else None


def moguce_zamjene(df_kom: pd.DataFrame, udio: float = 0.25) -> pd.DataFrame:
    novi = analysis.novi_brojevi(df_kom, udio=udio)
    redci = []
    for broj, prvo in zip(novi["broj"], novi["prvo_pojavljivanje"]):
        poslije = df_kom[df_kom["vrijeme"] >= prvo]
        prije = df_kom[df_kom["vrijeme"] < prvo]
        k_novi = kontakti(poslije, broj)
        slicnosti = {}
        for stari in set(prije["pozivatelj"]) | set(prije["primatelj"]):
            k_stari = kontakti(prije, stari)
            slicnosti[stari] = (jaccard(k_novi, k_stari), len(k_novi & k_stari))
        najveca = max((v[0] for v in slicnosti.values()), default=0.0)
        najbolji = sorted((b for b, v in slicnosti.items() if v[0] == najveca and najveca > 0), key=_kljuc_broja)
        redci.append({
            "novi": broj,
            "prvo_pojavljivanje": prvo,
            "stari": ", ".join(najbolji) if najbolji else None,
            "izjednacenih": len(najbolji),
            "slicnost": najveca,
            "zajednickih_kontakata": _zajednicki_broj(slicnosti, najbolji),
            "kontakata_novog": len(k_novi),
        })
    return pd.DataFrame(redci, columns=["novi", "prvo_pojavljivanje", "stari", "izjednacenih", "slicnost",
                                        "zajednickih_kontakata", "kontakata_novog"])
