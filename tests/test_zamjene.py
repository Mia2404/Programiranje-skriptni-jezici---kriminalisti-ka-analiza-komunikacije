import pandas as pd
import pytest

from src import evaluacija, zamjene


def test_jaccard():
    assert zamjene.jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert zamjene.jaccard({"a"}, {"a"}) == 1.0
    assert zamjene.jaccard(set(), set()) == 0.0


def test_kontakti_u_oba_smjera(napravi_kom, zapis):
    df = napravi_kom([zapis("A", "B"), zapis("C", "A"), zapis("B", "C")])
    assert zamjene.kontakti(df, "A") == {"B", "C"}


@pytest.fixture
def zamjena(napravi_kom, zapis):
    zapisi = []
    for d in range(1, 8):
        for k in ("K1", "K2", "K3"):
            zapisi.append(zapis("STARI", k, f"2020-01-{d:02d} 10:00"))
        zapisi.append(zapis("DRUGI", "K9", f"2020-01-{d:02d} 11:00"))
    for d in range(8, 11):
        for k in ("K1", "K2", "K3"):
            zapisi.append(zapis("NOVI", k, f"2020-01-{d:02d} 10:00"))
        zapisi.append(zapis("DRUGI", "K9", f"2020-01-{d:02d} 11:00"))
    return napravi_kom(zapisi)


def test_novi_broj_povezan_sa_starim(zamjena):
    r = zamjene.moguce_zamjene(zamjena)
    assert list(r["novi"]) == ["NOVI"]
    assert r.loc[0, "stari"] == "STARI"
    assert r.loc[0, "slicnost"] == 1.0
    assert r.loc[0, "zajednickih_kontakata"] == 3


def test_gledaju_se_samo_kontakti_prije_pojave_novog(napravi_kom, zapis):
    df = napravi_kom([
        zapis("A", "K1", "2020-01-01 10:00"),
        zapis("B", "K2", "2020-01-01 10:00"),
        zapis("N", "K1", "2020-01-05 10:00"),
        zapis("B", "K1", "2020-01-06 10:00"),
        zapis("A", "K2", "2020-01-09 10:00"),
    ])
    r = zamjene.moguce_zamjene(df)
    red = r[r["novi"] == "N"].iloc[0]
    assert red["stari"] == "A"


def test_novi_broj_bez_zajednickih_kontakata(napravi_kom, zapis):
    df = napravi_kom([
        zapis("A", "K1", "2020-01-01 10:00"),
        zapis("N", "K9", "2020-01-08 10:00"),
        zapis("A", "K1", "2020-01-10 10:00"),
    ])
    r = zamjene.moguce_zamjene(df)
    red = r[r["novi"] == "N"].iloc[0]
    assert red["stari"] is None
    assert red["slicnost"] == 0.0


def test_procijeni_zamjene():
    rjesenje = pd.DataFrame({"stari": ["1", "2", "3"], "novi": ["11", "12", "13"]})
    predlozene = pd.DataFrame({"novi": ["11", "12", "99"], "stari": ["1", "7", "5"]})
    o = evaluacija.procijeni_zamjene(predlozene, rjesenje).set_index("novi")
    assert o.loc["11", "ocjena"] == "točno"
    assert o.loc["99", "ocjena"] == "novi broj nije u rješenju"
    assert list(o.loc["12", "ocjena"]) == ["pogrešan stari broj", "propušteno"]
    assert o.loc["13", "ocjena"] == "propušteno"


def test_vast2008_zamjene_prema_rjesenju():
    from src import database
    putanja = database.BAZE["vast2008"]
    if not putanja.exists():
        pytest.skip("baza vast2008 nije učitana")
    r = zamjene.moguce_zamjene(database.ucitaj_komunikaciju(putanja))
    parovi = dict(zip(r["novi"], r["stari"]))
    assert parovi["309"] == "1"
    assert parovi["306"] == "5"
    assert parovi["397"] == "2"
    assert parovi["300"] == "338"
    izjednacenih = dict(zip(r["novi"], r["izjednacenih"]))
    assert izjednacenih == {"193": 10, "105": 17, "309": 1, "306": 1, "397": 1, "300": 1}


def test_raniji_novi_broj_moze_biti_stari_broj_kasnijeg(napravi_kom, zapis):
    df = napravi_kom([
        zapis("A", "K0", "2020-01-01 10:00"),
        zapis("N1", "K1", "2020-01-04 10:00"),
        zapis("N1", "K2", "2020-01-04 11:00"),
        zapis("N2", "K1", "2020-01-07 10:00"),
        zapis("N2", "K2", "2020-01-07 11:00"),
        zapis("A", "K0", "2020-01-10 10:00"),
    ])
    r = zamjene.moguce_zamjene(df).set_index("novi")
    assert r.loc["N2", "stari"] == "N1"


def test_izjednaceni_stari_brojevi_svi_navedeni(napravi_kom, zapis):
    df = napravi_kom([
        zapis("10", "K1", "2020-01-01 10:00"),
        zapis("9", "K1", "2020-01-01 11:00"),
        zapis("8", "K2", "2020-01-01 12:00"),
        zapis("N", "K1", "2020-01-08 10:00"),
        zapis("10", "K1", "2020-01-10 10:00"),
    ])
    r = zamjene.moguce_zamjene(df).set_index("novi")
    assert r.loc["N", "stari"] == "9, 10"
    assert r.loc["N", "izjednacenih"] == 2
    assert r.loc["N", "zajednickih_kontakata"] == 1


def test_procijeni_zamjene_izjednaceni():
    rjesenje = pd.DataFrame({"stari": ["1", "2"], "novi": ["11", "12"]})
    predlozene = pd.DataFrame({"novi": ["11", "12"], "stari": ["1, 5", "2"]})
    o = evaluacija.procijeni_zamjene(predlozene, rjesenje)
    ocjene = dict(zip(o["novi"] + "/" + o["stari"], o["ocjena"]))
    assert ocjene["11/1, 5"] == "neodređeno: točan broj među izjednačenima"
    assert ocjene["12/2"] == "točno"
    assert ocjene["11/1"] == "propušteno"
