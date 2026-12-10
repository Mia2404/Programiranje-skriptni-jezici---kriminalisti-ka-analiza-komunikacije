import pandas as pd
import pytest

from src import database, sastanci


def poziv(a, stanica, vrijeme, b="X"):
    return {"pozivatelj": a, "primatelj": b, "vrijeme": pd.Timestamp(vrijeme), "tip": "poziv",
            "tezina": 1, "stanica_id": stanica}


def test_isto_mjesto_u_prozoru_granica_ukljucena():
    df = pd.DataFrame([
        poziv("A", "1", "2020-01-01 10:00"),
        poziv("B", "1", "2020-01-01 11:00"),
        poziv("C", "1", "2020-01-01 11:01"),
    ])
    t = sastanci.susreti(df, 60)
    parovi = set(zip(t["osoba_a"], t["osoba_b"]))
    assert ("A", "B") in parovi
    assert ("B", "C") in parovi
    assert ("A", "C") not in parovi


def test_razlicite_stanice_nisu_susret():
    df = pd.DataFrame([poziv("A", "1", "2020-01-01 10:00"), poziv("B", "2", "2020-01-01 10:05")])
    assert sastanci.susreti(df, 60).empty


def test_ista_osoba_nije_par():
    df = pd.DataFrame([poziv("A", "1", "2020-01-01 10:00"), poziv("A", "1", "2020-01-01 10:05")])
    assert sastanci.susreti(df, 60).empty


def test_broje_se_razliciti_dani():
    df = pd.DataFrame([
        poziv("A", "1", "2020-01-01 10:00"),
        poziv("B", "1", "2020-01-01 10:10"),
        poziv("A", "1", "2020-01-01 15:00"),
        poziv("B", "1", "2020-01-01 15:10"),
        poziv("A", "2", "2020-01-03 09:00"),
        poziv("B", "2", "2020-01-03 09:30"),
    ])
    t = sastanci.susreti(df, 60)
    assert len(t) == 1
    assert t.loc[0, "dana"] == 2
    assert t.loc[0, "stanice"] == "1, 2"


def test_samo_lokacija_pozivatelja():
    df = pd.DataFrame([poziv("A", "1", "2020-01-01 10:00", b="B"), poziv("C", "1", "2020-01-01 10:05", b="D")])
    t = sastanci.susreti(df, 60)
    assert set(zip(t["osoba_a"], t["osoba_b"])) == {("A", "C")}


def test_zapisi_bez_stanice_se_preskacu():
    df = pd.DataFrame([poziv("A", None, "2020-01-01 10:00"), poziv("B", None, "2020-01-01 10:05")])
    assert sastanci.susreti(df, 60).empty


def test_brojcani_poredak_osoba():
    df = pd.DataFrame([poziv("10", "1", "2020-01-01 10:00"), poziv("9", "1", "2020-01-01 10:05")])
    t = sastanci.susreti(df, 60)
    assert (t.loc[0, "osoba_a"], t.loc[0, "osoba_b"]) == ("9", "10")


def test_prvih_k_parova_ukljucuje_izjednacene():
    t = pd.DataFrame({"osoba_a": list("abcd"), "osoba_b": list("wxyz"), "dana": [5, 3, 3, 1], "stanice": "1"})
    assert len(sastanci.prvih_k_parova(t, 2)) == 3
    assert len(sastanci.prvih_k_parova(t, 1)) == 1


def test_parovi_iz_skupa_s_rangom():
    t = pd.DataFrame({"osoba_a": ["a", "a", "b"], "osoba_b": ["b", "c", "c"], "dana": [5, 3, 3], "stanice": "1"})
    r = sastanci.parovi_iz_skupa(t, {"b", "c"})
    assert list(zip(r["osoba_a"], r["osoba_b"], r["rang"])) == [("b", "c", 2)]


def test_vast2008_susreti():
    putanja = database.BAZE["vast2008"]
    if not putanja.exists():
        pytest.skip("baza vast2008 nije učitana")
    t = sastanci.susreti(database.ucitaj_komunikaciju(putanja), 60)
    assert len(t) == 12274
    vrh = sastanci.prvih_k_parova(t, 10)
    assert len(vrh) == 18
    assert set(zip(vrh["osoba_a"], vrh["osoba_b"])) >= {("128", "266"), ("128", "287")}
    obitelj = set(database.ucitaj_scenarij(putanja)["broj"])
    assert len(sastanci.parovi_iz_skupa(t, obitelj)) == 10
    assert sastanci.parovi_iz_skupa(vrh, obitelj).empty
