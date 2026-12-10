import math
from pathlib import Path

import folium
import networkx as nx
import pandas as pd
from pyvis.network import Network

from src.evaluacija import NEPOZNATO, POZITIVNO

BOJA_ISTAKNUT = "#d62728"
BOJA_OSTALI = "#9ecae1"
BOJA_RUB_RJESENJE = "#000000"


def legenda_mreze(k: int, ima_nepoznatih: bool) -> str:
    tekst = (
        "Čvor je broj, veza znači da su brojevi bili u kontaktu (deblja veza = više kontakata), "
        "veći čvor = više različitih kontakata. "
        f"Crvena ispuna: prvih {k} po posredništvu (uz izjednačene). Debeli crni rub: osoba iz službenog rješenja. "
    )
    if ima_nepoznatih:
        tekst += "Isprekidani rub: ishod nepoznat. "
    tekst += "Prijeđite mišem preko čvora za detalje."
    return f"<p style='font:15px sans-serif;margin:10px'>{tekst}</p>"


OPCIJE_MREZE = """{
  "edges": {"color": {"color": "#bbbbbb", "highlight": "#333333", "inherit": false},
            "scaling": {"min": 1, "max": 6}, "smooth": false},
  "physics": {"barnesHut": {"gravitationalConstant": -8000, "springLength": 120},
              "stabilization": {"iterations": 300}},
  "interaction": {"hover": true}
}"""


def promet_po_stanicama(df_kom: pd.DataFrame, stanice: pd.DataFrame, rjesenje=()) -> pd.DataFrame:
    rjesenje = set(rjesenje)
    pozivi = df_kom.dropna(subset=["stanica_id"])
    po_stanici = pozivi.groupby("stanica_id").agg(
        poziva=("pozivatelj", "size"),
        pozivatelja=("pozivatelj", "nunique"),
    )
    iz_rjesenja = pozivi[pozivi["pozivatelj"].isin(rjesenje)].groupby("stanica_id").agg(
        poziva_rjesenje=("pozivatelj", "size"),
        pozivatelja_rjesenje=("pozivatelj", "nunique"),
    )
    tablica = stanice.set_index("stanica_id").join(po_stanici).join(iz_rjesenja)
    stupci = ["poziva", "pozivatelja", "poziva_rjesenje", "pozivatelja_rjesenje"]
    tablica[stupci] = tablica[stupci].fillna(0).astype(int)
    return tablica.reset_index()


def karta_stanica(promet: pd.DataFrame) -> folium.Map:
    karta = folium.Map(location=[promet["lat"].mean(), promet["lon"].mean()], zoom_start=11, tiles=None)
    najvise = max(int(promet["poziva"].max()), 1)
    for r in promet.itertuples(index=False):
        opis = (
            f"<b>{r.naziv}</b> (stanica {r.stanica_id})<br>"
            f"Poziva upućeno s ove stanice: {r.poziva}<br>"
            f"Različitih pozivatelja: {r.pozivatelja}<br>"
            f"Od toga poziva osoba iz rješenja: {r.poziva_rjesenje}<br>"
            f"Različitih osoba iz rješenja: {r.pozivatelja_rjesenje}"
        )
        folium.CircleMarker(
            location=[r.lat, r.lon],
            radius=4 + 16 * math.sqrt(r.poziva / najvise),
            color=BOJA_ISTAKNUT if r.poziva_rjesenje else "#555555",
            weight=3 if r.poziva_rjesenje else 1,
            fill=True,
            fill_color=BOJA_OSTALI,
            fill_opacity=0.7,
            popup=folium.Popup(opis, max_width=300),
            tooltip=f"{r.naziv}: {r.poziva} poziva",
        ).add_to(karta)
    napomena = (
        "<div style='position:fixed;bottom:20px;left:20px;z-index:1000;background:white;"
        "padding:8px;border:1px solid #999;font:13px sans-serif;max-width:340px'>"
        "Bazne stanice VAST 2008. Položaji su približni (očitani sa službene karte otoka).<br>"
        "Veličina kruga: broj poziva upućenih sa stanice.<br>"
        "Crveni rub: s te stanice zvala je barem jedna osoba iz službenog rješenja.</div>"
    )
    karta.get_root().html.add_child(folium.Element(napomena))
    karta.fit_bounds([[promet["lat"].min(), promet["lon"].min()], [promet["lat"].max(), promet["lon"].max()]],
                     padding=(40, 40))
    return karta


def mreza(G: nx.Graph, istaknuti, oznake_osoba: pd.Series, rang: pd.Series) -> Network:
    istaknuti = set(istaknuti)
    net = Network(height="800px", width="100%", cdn_resources="in_line")
    net.set_options(OPCIJE_MREZE)
    for broj in sorted(G.nodes, key=str):
        kontakata = G.degree(broj)
        oznaka = oznake_osoba.get(broj, NEPOZNATO)
        opis = (
            f"Broj: {broj}\n"
            f"Različitih kontakata: {kontakata}\n"
            f"Rang po posredništvu: {int(rang[broj])} od {len(rang)}\n"
            f"Među prvih po posredništvu: {'da' if broj in istaknuti else 'ne'}\n"
            f"Službeno rješenje: {oznaka}"
        )
        opcije = {
            "label": str(broj),
            "title": opis,
            "size": 8 + 3 * math.sqrt(kontakata),
            "color": {
                "background": BOJA_ISTAKNUT if broj in istaknuti else BOJA_OSTALI,
                "border": BOJA_RUB_RJESENJE if oznaka == POZITIVNO else "#888888",
            },
            "borderWidth": 4 if oznaka == POZITIVNO else 1,
        }
        if oznaka == NEPOZNATO:
            opcije["shapeProperties"] = {"borderDashes": [4, 4]}
        net.add_node(str(broj), **opcije)
    for a, b, podaci in G.edges(data=True):
        net.add_edge(str(a), str(b), value=podaci["tezina"], title=f"{a} – {b}: {podaci['tezina']}")
    return net


def spremi_kartu(karta: folium.Map, putanja: Path) -> Path:
    putanja.parent.mkdir(parents=True, exist_ok=True)
    karta.save(str(putanja))
    return putanja


def spremi_mrezu(net: Network, putanja: Path, legenda: str = "") -> Path:
    putanja.parent.mkdir(parents=True, exist_ok=True)
    html = net.generate_html().replace("<body>", "<body>\n" + legenda, 1)
    putanja.write_text(html, encoding="utf-8")
    return putanja
