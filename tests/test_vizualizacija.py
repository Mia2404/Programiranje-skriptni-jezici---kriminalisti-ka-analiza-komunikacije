import json
import re

import pandas as pd
import pytest

from src import analysis, database, evaluacija, vizualizacija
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
    html = putanja.read_text(encoding="utf-8")
    assert html.count("L.circleMarker(") == 3
    assert "Poziva upućeno s ove stanice: 3" in html
    assert "Položaji su približni" in html
    assert html.count('"color": "' + vizualizacija.BOJA_ISTAKNUT + '"') == 1
    assert re.search(r"fitBounds\(\s*\[\[24\.0, -80\.2\], \[24\.2, -80\.0\]\]", html)


def _cvorovi_i_veze(html):
    cvorovi = json.loads(re.search(r"nodes = new vis.DataSet\((\[.*?\])\);", html, re.S).group(1))
    veze = json.loads(re.search(r"edges = new vis.DataSet\((\[.*?\])\);", html, re.S).group(1))
    return {c["id"]: c for c in cvorovi}, veze


def test_mreza_oznake(napravi_kom, zapis, tmp_path):
    df = napravi_kom([zapis("A", "B"), zapis("A", "B"), zapis("B", "C"), zapis("C", "D")])
    G = analysis.izgradi_graf(df)
    oz = pd.Series({"A": POZITIVNO, "B": IZVAN, "C": NEPOZNATO})
    rang = pd.Series({"A": 3, "B": 1, "C": 1, "D": 3})
    net = vizualizacija.mreza(G, ["B", "C"], oz, rang)
    legenda = vizualizacija.legenda_mreze(2, True)
    html = vizualizacija.spremi_mrezu(net, tmp_path / "mreza.html", legenda).read_text(encoding="utf-8")
    cvorovi, veze = _cvorovi_i_veze(html)

    assert set(cvorovi) == {"A", "B", "C", "D"}
    assert {(min(v["from"], v["to"]), max(v["from"], v["to"])): v["value"] for v in veze} == \
        {("A", "B"): 2, ("B", "C"): 1, ("C", "D"): 1}
    assert [b for b, c in cvorovi.items() if c["color"]["background"] == vizualizacija.BOJA_ISTAKNUT] == ["B", "C"]
    assert [b for b, c in cvorovi.items() if c["borderWidth"] == 4] == ["A"]
    assert [b for b, c in cvorovi.items() if "shapeProperties" in c] == ["C", "D"]
    assert "Rang po posredništvu: 3 od 4" in cvorovi["A"]["title"]
    assert "Službeno rješenje: u rješenju" in cvorovi["A"]["title"]
    assert html.count("Čvor je broj") == 1
    assert "prvih 2 po posredništvu" in html


def test_legenda_bez_nepoznatih():
    assert "Isprekidani" not in vizualizacija.legenda_mreze(10, False)
    assert "Isprekidani" in vizualizacija.legenda_mreze(10, True)


def test_vast2008_vizualizacija(tmp_path):
    putanja = database.BAZE["vast2008"]
    if not putanja.exists():
        pytest.skip("baza vast2008 nije učitana")
    df = database.ucitaj_komunikaciju(putanja)
    oz = evaluacija.oznake(putanja, "vast2008")
    rjesenje = oz[oz == POZITIVNO].index
    promet = vizualizacija.promet_po_stanicama(df, database.ucitaj_stanice(putanja), rjesenje)
    assert len(promet) == 30
    assert promet["poziva"].sum() == 9830
    assert (promet["poziva_rjesenje"] > 0).sum() == 15

    G = analysis.izgradi_graf(df)
    posrednistvo = analysis.centralnost(G)["posrednistvo"]
    rang = posrednistvo.round(evaluacija.DECIMALE).rank(method="min", ascending=False)
    net = vizualizacija.mreza(G, evaluacija.prvih_k(posrednistvo, 10), oz, rang)
    cvorovi, veze = _cvorovi_i_veze(vizualizacija.spremi_mrezu(net, tmp_path / "m.html").read_text(encoding="utf-8"))
    assert len(cvorovi) == 400
    assert len(veze) == 916
    assert {b for b, c in cvorovi.items() if c["borderWidth"] == 4} == set(rjesenje)
