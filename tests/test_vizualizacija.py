import json
import re

import pandas as pd
import pytest

from src import analysis, database, pregled, vizualizacija
from src.evaluacija import IZVAN, NEPOZNATO, POZITIVNO


def poziv(a, b, stanica):
    return {"pozivatelj": a, "primatelj": b, "vrijeme": pd.Timestamp("2020-01-01 10:00"),
            "tip": "poziv", "tezina": 1, "stanica_id": stanica}


@pytest.fixture
def stanice():
    return pd.DataFrame({"stanica_id": ["1", "2", "3"], "naziv": ["S1", "S2", "S3"],
                         "lat": [24.0, 24.1, 24.2], "lon": [-80.0, -80.1, -80.2]})


@pytest.fixture
def pozivi():
    return pd.DataFrame([
        poziv("A", "B", "1"),
        poziv("A", "C", "1"),
        poziv("B", "A", "1"),
        poziv("C", "A", "2"),
        poziv("D", "A", None),
    ])


def test_promet_po_stanicama(pozivi, stanice):
    t = vizualizacija.promet_po_stanicama(pozivi, stanice, {"A"}).set_index("stanica_id")
    assert t.loc["1", "poziva"] == 3
    assert t.loc["1", "pozivatelja"] == 2
    assert t.loc["1", "poziva_rjesenje"] == 2
    assert t.loc["1", "pozivatelja_rjesenje"] == 1
    assert t.loc["2", "poziva"] == 1
    assert t.loc["2", "poziva_rjesenje"] == 0
    assert t.loc["3", "poziva"] == 0
    assert t["poziva"].sum() == 4


def test_karta_sprema_sve_stanice(pozivi, stanice, tmp_path):
    promet = vizualizacija.promet_po_stanicama(pozivi, stanice, {"A"})
    putanja = vizualizacija.spremi_kartu(vizualizacija.karta_stanica(promet), tmp_path / "k" / "karta.html")
    sadrzaj = putanja.read_text(encoding="utf-8")
    assert sadrzaj.count("L.circleMarker(") == 3
    assert "Upućeno poziva: 3<br>" in sadrzaj
    assert "Položaji stanica su približni" in sadrzaj
    assert sadrzaj.count('"color": "#d62728"') == 1
    assert re.search(r"fitBounds\(\s*\[\[24\.0, -80\.2\], \[24\.2, -80\.0\]\]", sadrzaj)


def cvorovi_i_veze(sadrzaj):
    cvorovi = json.loads(re.search(r"nodes = new vis.DataSet\((\[.*?\])\);", sadrzaj, re.S).group(1))
    veze = json.loads(re.search(r"edges = new vis.DataSet\((\[.*?\])\);", sadrzaj, re.S).group(1))
    return {c["id"]: c for c in cvorovi}, veze


@pytest.fixture
def mala_mreza(napravi_kom, zapis):
    df = napravi_kom([zapis("A", "B"), zapis("A", "B"), zapis("B", "C"), zapis("C", "D"), zapis("D", "E"),
                      zapis("E", "E")])
    return analysis.izgradi_graf(df)


def test_kategorije():
    oz = pd.Series({"A": POZITIVNO, "B": IZVAN, "C": NEPOZNATO})
    assert vizualizacija.kategorija("A", {"A"}, oz) == vizualizacija.POGODAK
    assert vizualizacija.kategorija("B", {"B"}, oz) == vizualizacija.KRIVO
    assert vizualizacija.kategorija("C", {"C"}, oz) == vizualizacija.OZNACEN_NEPOZNAT
    assert vizualizacija.kategorija("A", set(), oz) == vizualizacija.PROMASEN
    assert vizualizacija.kategorija("B", set(), oz) == vizualizacija.OSTALI


def test_pogled_metode(mala_mreza, tmp_path):
    oz = pd.Series({"A": POZITIVNO, "B": IZVAN, "C": NEPOZNATO, "D": IZVAN, "E": POZITIVNO})
    detalji = {"B": ["Posebni redak za B"]}
    net = vizualizacija.pogled_metode(mala_mreza, ["B", "C", "A"], oz, detalji)
    sadrzaj = vizualizacija.spremi_mrezu(net, tmp_path / "m.html", "Naslov", "Objašnjenje",
                                         [vizualizacija.POGODAK]).read_text(encoding="utf-8")
    cvorovi, veze = cvorovi_i_veze(sadrzaj)

    assert set(cvorovi) == {"A", "B", "C", "E"}
    boje = {b: c["color"]["background"] for b, c in cvorovi.items()}
    assert boje == {"A": "#2ca02c", "B": "#ff7f0e", "C": "#c7c7c7", "E": "#ffffff"}
    assert {(min(v["from"], v["to"]), max(v["from"], v["to"])): v["value"] for v in veze} == \
        {("A", "B"): 2, ("B", "C"): 1}
    assert "Posebni redak za B" in cvorovi["B"]["title"]
    assert "Označen ovom metodom: da" in cvorovi["B"]["title"]
    assert "Označen ovom metodom: ne" in cvorovi["E"]["title"]
    assert "Prema službenom rješenju: član skupine" in cvorovi["E"]["title"]
    assert "Broj različitih sugovornika: 1\n" in cvorovi["E"]["title"]
    assert "<h1>Naslov</h1>" in sadrzaj
    assert "<h1></h1>" not in sadrzaj
    assert "Pogodak – metoda je označila broj koji pripada skupini" in sadrzaj
    assert "zelena točka" not in sadrzaj


def test_pogled_clanova_i_cijele_mreze(mala_mreza):
    oz = pd.Series({"A": POZITIVNO, "B": POZITIVNO, "C": IZVAN})
    cvorovi, veze = cvorovi_i_veze(vizualizacija.pogled_clanova(mala_mreza, oz).generate_html())
    assert set(cvorovi) == {"A", "B"}
    assert len(veze) == 1
    cvorovi, veze = cvorovi_i_veze(vizualizacija.pogled_cijele_mreze(mala_mreza, oz).generate_html())
    assert set(cvorovi) == {"A", "B", "C", "D", "E"}
    assert len(veze) == 4
    assert {b for b, c in cvorovi.items() if c["color"]["background"] == "#ffffff"} == {"A", "B"}


def test_legenda_i_crte():
    sve = vizualizacija.legenda_zamjena(vizualizacija.BOJE_ZAMJENA)
    assert len(sve) == 4
    assert [x[2] for x in vizualizacija.legenda_zamjena(["točno", "novi broj nije u rješenju"])] == [
        "Točno pronađena zamjena", "Pogrešna zamjena ili zamjena koje nema u rješenju"]
    tekst = vizualizacija.legenda([vizualizacija.POGODAK], dodatno=sve)
    assert "Pogodak – metoda je označila broj koji pripada skupini" in tekst
    assert "Zamjena iz rješenja koju metoda nije pronašla" in tekst
    assert "strelica" not in tekst
    assert "dashed" in tekst


def test_hrvatski_oblici():
    assert vizualizacija.u_danima(1) == "u jednom danu"
    assert vizualizacija.u_danima(2) == "u 2 različita dana"
    assert vizualizacija.u_danima(5) == "u 5 različitih dana"
    assert vizualizacija.u_danima(12) == "u 12 različitih dana"
    assert vizualizacija.u_danima(22) == "u 22 različita dana"
    assert vizualizacija.broj_hr(0.25) == "0,25"
    assert vizualizacija.broj_hr(12.5, 1) == "12,5"
    assert vizualizacija.tisuce(12274) == "12 274"
    assert vizualizacija.od_ukupno_parova(12274) == "od ukupno 12 274 para"
    assert vizualizacija.od_ukupno_parova(12275) == "od ukupno 12 275 parova"
    assert vizualizacija.od_ukupno_parova(11) == "od ukupno 11 parova"
    assert vizualizacija.od_ukupno_parova(21) == "od ukupno 21 para"
    assert pregled.datum_hr(pd.Timestamp("2006-06-03 12:05"), True) == "3. 6. 2006. u 12.05"
    assert vizualizacija.jos_genitiv(1, ("osobe", "osobe", "osoba")) == "još jedne osobe"
    assert vizualizacija.jos_genitiv(3, ("broja", "broja", "brojeva")) == "još 3 broja"
    assert vizualizacija.jos_genitiv(13, ("broja", "broja", "brojeva")) == "još 13 brojeva"
    assert vizualizacija.jos_genitiv(23, ("broja", "broja", "brojeva")) == "još 23 broja"
    assert vizualizacija.jos_genitiv(105, ("osobe", "osobe", "osoba")) == "još 105 osoba"


def test_opis_ranga():
    r = pregled.opis_ranga(pd.Series({"a": 3.0, "b": 1.0, "c": 1.0, "d": 0.5}))
    assert r["a"] == "1. od 4"
    assert r["b"] == "2. od 4 (jednaka vrijednost kao kod još jednog broja)"
    assert r["d"] == "4. od 4"


def test_kljuc_broja():
    assert sorted(["10", "9", "N10", "N2", "x"], key=vizualizacija.kljuc_broja) == ["9", "10", "N2", "N10", "x"]


def test_vast2008_pregled(tmp_path):
    if not database.BAZE["vast2008"].exists():
        pytest.skip("baza vast2008 nije učitana")
    stranica, okviri = pregled.napravi_pregled("vast2008", tmp_path)
    rezultati = {o["naslov"]: o["rezultat"] for o in okviri}
    assert list(rezultati) == [
        "Članovi skupine", "Broj sugovornika", "Posredovanje u mreži", "Bliskost ostalima u mreži",
        "Važnost sugovornika", "Noćni pozivi", "Nagli porast broja poziva", "Novi telefonski brojevi",
        "Zamjena telefonskih brojeva", "Istovremena prisutnost na istoj lokaciji", "Karta baznih stanica",
        "Cijela mreža poziva"]
    assert rezultati["Članovi skupine"] == [
        "Članova skupine: 10", "Parova članova u kontaktu: 14", "Ukupno poziva među članovima: 64"]
    assert rezultati["Posredovanje u mreži"] == [
        "Označeno: 10", "Pogođeno: 3", "Pogrešno označeno: 7", "Nepronađeni članovi: 7 od 10",
        "Očekivani broj pogodaka pri nasumičnom odabiru: 0,25"]
    assert rezultati["Broj sugovornika"][1] == "Pogođeno: 8"
    assert rezultati["Bliskost ostalima u mreži"][1] == "Pogođeno: 3"
    assert rezultati["Važnost sugovornika"][1] == "Pogođeno: 4"
    assert rezultati["Noćni pozivi"][:3] == ["Označeno: 11", "Pogođeno: 0", "Pogrešno označeno: 11"]
    assert rezultati["Nagli porast broja poziva"][:2] == ["Označeno: 17", "Pogođeno: 5"]
    assert rezultati["Novi telefonski brojevi"][:2] == ["Označeno: 6", "Pogođeno: 4"]
    assert rezultati["Zamjena telefonskih brojeva"] == [
        "Zamjena u rješenju: 5", "Točno pronađene: 3", "Pogrešan stari broj: 1", "Propuštene: 2",
        "Prijedlozi za brojeve izvan rješenja: 2"]
    assert rezultati["Istovremena prisutnost na istoj lokaciji"] == [
        "Prikazanih parova: 18", "Parova u kojima su oba broja članovi skupine: 0",
        "Očekivano pri nasumičnom odabiru: 0,01",
        "Najčešće istovremeno prisutni članovi: 2 i 200, u 2 različita dana (3230. mjesto od ukupno 12 274 para)"]
    assert rezultati["Karta baznih stanica"] == [
        "Baznih stanica: 30", "Stanica preko kojih je zvao barem jedan član skupine: 15"]
    assert rezultati["Cijela mreža poziva"] == ["Brojeva: 400", "Parova u kontaktu: 916"]
    for o in okviri:
        assert (tmp_path / o["datoteka"]).exists()
    sadrzaj = stranica.read_text(encoding="utf-8")
    assert sadrzaj.count("class='okvir'") == 12
    assert sadrzaj.count("Ako više brojeva ima jednaku vrijednost kao deseti, označeni su svi.") == 5

    cvorovi, veze = cvorovi_i_veze((tmp_path / "vast2008" / "posrednistvo.html").read_text(encoding="utf-8"))
    boje = {b: c["color"]["background"] for b, c in cvorovi.items()}
    assert sorted(b for b, x in boje.items() if x == "#2ca02c") == ["1", "2", "5"]
    assert sum(1 for x in boje.values() if x == "#ff7f0e") == 7
    assert sum(1 for x in boje.values() if x == "#ffffff") == 7
    assert "Mjesto po posredovanju: 1. od 400" in cvorovi["1"]["title"]

    cvorovi, veze = cvorovi_i_veze((tmp_path / "vast2008" / "porasti.html").read_text(encoding="utf-8"))
    assert ("Nagli porast: 8. 6. 2006.\nUpućenih poziva tog dana: 9\nProsjek prethodnih 7 dana: 0,0 poziva na dan"
            in cvorovi["309"]["title"])
    assert "Mjesto po udjelu noćnih poziva" not in cvorovi["309"]["title"]
    assert "Nagli porast: nije zabilježen" in cvorovi["1"]["title"]
    cvorovi, veze = cvorovi_i_veze((tmp_path / "vast2008" / "nocna.html").read_text(encoding="utf-8"))
    assert ("Mjesto po udjelu noćnih poziva: 313. od 400 (jednaka vrijednost kao kod još 6 brojeva)"
            in cvorovi["1"]["title"])
    assert "Broj poziva između brojeva 1 i 3: 2" in [v["title"] for v in veze]

    cvorovi, veze = cvorovi_i_veze((tmp_path / "vast2008" / "zamjene.html").read_text(encoding="utf-8"))
    zelene = sorted((v["from"], v["to"]) for v in veze if v["color"] == "#2ca02c")
    isprekidane = sorted((v["from"], v["to"]) for v in veze if v["dashes"])
    assert zelene == [("1", "309"), ("2", "397"), ("5", "306")]
    assert isprekidane == [("200", "300"), ("3", "360")]
    sadrzaj = (tmp_path / "vast2008" / "zamjene.html").read_text(encoding="utf-8")
    assert "Točan stari broj nalazi se među više jednako sličnih" not in sadrzaj
    assert "Zamjena iz rješenja koju metoda nije pronašla" in sadrzaj
    naslovi = {(v["from"], v["to"]): v["title"] for v in veze}
    assert naslovi[("1", "309")] == ("Prijedlog metode: novi broj 309 zamijenio je stari broj 1\n"
                                     "Sličnost kruga sugovornika: 75,0 %\nOcjena: točno")
    assert naslovi[("200", "300")] == ("Prema rješenju: stari broj 200 zamijenjen je novim brojem 300\n"
                                       "Ocjena: metoda ovu zamjenu nije pronašla")


def test_montagna_pregled(tmp_path):
    if not database.BAZE["montagna"].exists():
        pytest.skip("baza montagna nije učitana")
    stranica, okviri = pregled.napravi_pregled("montagna", tmp_path)
    rezultati = {o["naslov"]: o["rezultat"] for o in okviri}
    assert len(okviri) == 6
    assert rezultati["Posredovanje u mreži"][:3] == ["Označeno: 10", "Pogođeno: 10", "Pogrešno označeno: 0"]
    assert "Nepoznat ishod: 1" in rezultati["Broj sugovornika"]
    assert rezultati["Cijela mreža kontakata"] == ["Osoba: 144", "Parova u kontaktu: 326"]
    assert rezultati["Članovi skupine"] == [
        "Članova skupine: 42", "Parova članova u kontaktu: 123",
        "Ukupno kontakata (poziva i sastanaka) među članovima: 442"]
    cvorovi, _ = cvorovi_i_veze((tmp_path / "montagna" / "stupanj.html").read_text(encoding="utf-8"))
    assert "Broj različitih sugovornika: 26\n" in cvorovi["N47"]["title"]
    assert "Osoba: N47" in cvorovi["N47"]["title"]
    assert "Označena ovom metodom: da" in cvorovi["N47"]["title"]
    assert "Prema izvoru: član skupine" in cvorovi["N47"]["title"]
    cvorovi, _ = cvorovi_i_veze((tmp_path / "montagna" / "posrednistvo.html").read_text(encoding="utf-8"))
    naslovi = " ".join(c["title"] for c in cvorovi.values())
    assert "(jednaka vrijednost kao kod još 105 osoba)" in naslovi
    assert "brojeva)" not in naslovi
