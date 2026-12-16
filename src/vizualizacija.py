import html
import math
import re
from pathlib import Path

import folium
import networkx as nx
import pandas as pd
from pyvis.network import Network

from src.evaluacija import IZVAN, NEPOZNATO, POZITIVNO

POGODAK = "pogodak"
KRIVO = "pogrešno označen"
OZNACEN_NEPOZNAT = "ishod nepoznat"
PROMASEN = "promašaj"
CLAN = "član skupine"
OSTALI = "ostali"

BOJE = {
    POGODAK: {"background": "#2ca02c", "border": "#000000"},
    KRIVO: {"background": "#ff7f0e", "border": "#7f3f00"},
    OZNACEN_NEPOZNAT: {"background": "#c7c7c7", "border": "#555555"},
    PROMASEN: {"background": "#ffffff", "border": "#000000"},
    CLAN: {"background": "#ffffff", "border": "#000000"},
    OSTALI: {"background": "#dbe9f6", "border": "#99aabb"},
}

DEBELI_RUB = (POGODAK, PROMASEN, CLAN)

TEKSTOVI = {
    "cvor": "Telefonski broj",
    "veza": "Broj poziva između brojeva",
    "jedinice": ("broja", "broja", "brojeva"),
    "oznacen": "Označen ovom metodom",
    "rjesenje_naslov": "Prema službenom rješenju",
    "rjesenje": {POZITIVNO: "član skupine", IZVAN: "nije član skupine", NEPOZNATO: "ishod nije poznat"},
    "legenda": {
        POGODAK: "Pogodak – metoda je označila broj koji pripada skupini",
        KRIVO: "Pogrešno označen – metoda je označila broj koji ne pripada skupini",
        OZNACEN_NEPOZNAT: "Ishod nepoznat – metoda je označila broj čiji ishod nije poznat",
        PROMASEN: "Promašaj – broj iz skupine koji metoda nije označila",
        CLAN: "Broj koji pripada skupini",
        OSTALI: "Ostali brojevi",
    },
}

INTERAKCIJA = ("Za pojedinosti postavite pokazivač miša na točku ili crtu. Točke se mogu pomicati mišem, "
               "a prikaz se uvećava kotačićem miša.")
VELICINA = "Veća točka označava više različitih sugovornika, a deblja crta više međusobnih kontakata."

OPCIJE_MREZE = """{
  "edges": {"color": {"color": "#aaaaaa", "highlight": "#333333", "inherit": false},
            "scaling": {"min": 1, "max": 8}, "smooth": false},
  "nodes": {"font": {"size": 14}},
  "physics": {"barnesHut": {"gravitationalConstant": -6000, "springLength": 140},
              "stabilization": {"iterations": 300}},
  "interaction": {"hover": true, "tooltipDelay": 100}
}"""


def broj_hr(x, decimala: int = 2) -> str:
    return f"{x:.{decimala}f}".replace(".", ",")


def u_danima(n: int) -> str:
    if n == 1:
        return "u jednom danu"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"u {n} različita dana"
    return f"u {n} različitih dana"


def od_ukupno_parova(n: int) -> str:
    oblik = "para" if n % 10 in (1, 2, 3, 4) and n % 100 not in (11, 12, 13, 14) else "parova"
    return f"od ukupno {tisuce(n)} {oblik}"


def jos_genitiv(n: int, oblici: tuple) -> str:
    jedan, dva, pet = oblici
    if n == 1:
        return f"još jednog {jedan}" if jedan == "broja" else f"još jedne {jedan}"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"još {n} {dva}"
    return f"još {n} {pet}"


def tisuce(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def kljuc_broja(broj) -> tuple:
    broj = str(broj)
    if broj.isdigit():
        return (0, int(broj), broj)
    if broj[1:].isdigit():
        return (1, int(broj[1:]), broj)
    return (2, 0, broj)


def kategorija(broj, oznaceni: set, oznake_osoba: pd.Series) -> str:
    oznaka = oznake_osoba.get(broj, NEPOZNATO)
    if broj in oznaceni:
        return {POZITIVNO: POGODAK, IZVAN: KRIVO}.get(oznaka, OZNACEN_NEPOZNAT)
    return PROMASEN if oznaka == POZITIVNO else OSTALI


def sugovornika(G: nx.Graph, broj) -> int:
    return len(set(G.neighbors(broj)) - {broj}) if broj in G else 0


def _dodaj_cvor(net: Network, G: nx.Graph, broj, kat: str, retci: list, t: dict, velicina_od=None, **dodatno):
    kontakata = sugovornika(G, broj)
    opis = "\n".join([f"{t['cvor']}: {broj}", f"Broj različitih sugovornika: {kontakata}", *retci])
    net.add_node(
        str(broj),
        label=str(broj),
        title=opis,
        size=(velicina_od if velicina_od is not None else 10 + 3 * math.sqrt(kontakata)),
        color=BOJE[kat],
        borderWidth=4 if kat in DEBELI_RUB else 1,
        **dodatno,
    )


def _nova_mreza() -> Network:
    net = Network(height="calc(100vh - 190px)", width="100%", cdn_resources="in_line")
    net.set_options(OPCIJE_MREZE)
    return net


def _dodaj_veze(net: Network, G: nx.Graph, cvorovi, t: dict):
    for a, b, podaci in G.subgraph(cvorovi).edges(data=True):
        if a == b:
            continue
        prvi, drugi = sorted((a, b), key=kljuc_broja)
        net.add_edge(str(a), str(b), value=podaci["tezina"], title=f"{t['veza']} {prvi} i {drugi}: {podaci['tezina']}")


def _rjesenje(broj, oznake_osoba: pd.Series, t: dict) -> str:
    return f"{t['rjesenje_naslov']}: {t['rjesenje'][oznake_osoba.get(broj, NEPOZNATO)]}"


def pogled_clanova(G: nx.Graph, oznake_osoba: pd.Series, t: dict = TEKSTOVI) -> Network:
    clanovi = sorted(oznake_osoba[oznake_osoba == POZITIVNO].index, key=kljuc_broja)
    net = _nova_mreza()
    for broj in clanovi:
        _dodaj_cvor(net, G, broj, CLAN, [_rjesenje(broj, oznake_osoba, t)], t)
    _dodaj_veze(net, G, [b for b in clanovi if b in G], t)
    return net


def pogled_metode(G: nx.Graph, oznaceni, oznake_osoba: pd.Series, detalji: dict,
                  t: dict = TEKSTOVI) -> Network:
    oznaceni = set(oznaceni)
    clanovi = set(oznake_osoba[oznake_osoba == POZITIVNO].index)
    cvorovi = sorted(oznaceni | clanovi, key=kljuc_broja)
    net = _nova_mreza()
    for broj in cvorovi:
        kat = kategorija(broj, oznaceni, oznake_osoba)
        retci = [*detalji.get(broj, []),
                 f"{t['oznacen']}: {'da' if broj in oznaceni else 'ne'}",
                 _rjesenje(broj, oznake_osoba, t)]
        _dodaj_cvor(net, G, broj, kat, retci, t)
    _dodaj_veze(net, G, [b for b in cvorovi if b in G], t)
    return net


def pogled_cijele_mreze(G: nx.Graph, oznake_osoba: pd.Series, t: dict = TEKSTOVI) -> Network:
    net = _nova_mreza()
    for broj in sorted(G.nodes, key=kljuc_broja):
        kat = CLAN if oznake_osoba.get(broj) == POZITIVNO else OSTALI
        _dodaj_cvor(net, G, broj, kat, [_rjesenje(broj, oznake_osoba, t)], t)
    _dodaj_veze(net, G, G.nodes, t)
    return net


BOJE_ZAMJENA = {
    "točno": "#2ca02c",
    "pogrešan stari broj": "#ff7f0e",
    "novi broj nije u rješenju": "#ff7f0e",
    "neodređeno: točan broj među izjednačenima": "#bcbd22",
    "propušteno": "#000000",
}

OCJENA_ZAMJENE = {
    "točno": "točno",
    "pogrešan stari broj": "pogrešan stari broj",
    "novi broj nije u rješenju": "novi broj nije u rješenju",
    "neodređeno: točan broj među izjednačenima": "točan stari broj među jednako sličnima",
    "propušteno": "metoda ovu zamjenu nije pronašla",
}

LEGENDA_ZAMJENA = [
    (("točno",), False, "Točno pronađena zamjena"),
    (("pogrešan stari broj", "novi broj nije u rješenju"), False, "Pogrešna zamjena ili zamjena koje nema u rješenju"),
    (("neodređeno: točan broj među izjednačenima",), False, "Točan stari broj nalazi se među više jednako sličnih"),
    (("propušteno",), True, "Zamjena iz rješenja koju metoda nije pronašla"),
]


def legenda_zamjena(prisutne) -> list:
    prisutne = set(prisutne)
    return [(BOJE_ZAMJENA[ocjene[0]], isprekidano, tekst)
            for ocjene, isprekidano, tekst in LEGENDA_ZAMJENA if prisutne & set(ocjene)]


def pogled_zamjena(G: nx.Graph, ocjene: pd.DataFrame, predlozene: pd.DataFrame, oznake_osoba: pd.Series,
                   t: dict = TEKSTOVI) -> Network:
    net = _nova_mreza()
    slicnost = dict(zip(predlozene["novi"], predlozene["slicnost"]))
    izjednacenih = dict(zip(predlozene["novi"], predlozene["izjednacenih"]))
    veze, cvorovi = [], set()
    for r in ocjene.itertuples(index=False):
        for stari in str(r.stari).split(", "):
            veze.append((stari, r.novi, r.ocjena))
            cvorovi |= {stari, r.novi}
    uloga = {}
    for stari, novi, _ in veze:
        uloga.setdefault(novi, set()).add("novi")
        uloga.setdefault(stari, set()).add("stari")
    nazivi_uloga = {frozenset({"novi"}): "novi broj", frozenset({"stari"}): "stari broj",
                    frozenset({"novi", "stari"}): "stari i novi broj"}
    for broj in sorted(cvorovi, key=kljuc_broja):
        kat = CLAN if oznake_osoba.get(broj) == POZITIVNO else OSTALI
        _dodaj_cvor(net, G, broj, kat, [
            f"Uloga u prikazu: {nazivi_uloga[frozenset(uloga[broj])]}",
            _rjesenje(broj, oznake_osoba, t),
        ], t, velicina_od=16, font={"size": 22})
    for stari, novi, ocjena in veze:
        if ocjena == "propušteno":
            opis = f"Prema rješenju: stari broj {stari} zamijenjen je novim brojem {novi}\n"
        else:
            opis = (f"Prijedlog metode: novi broj {novi} zamijenio je stari broj {stari}\n"
                    f"Sličnost kruga sugovornika: {broj_hr(100 * slicnost[novi], 1)} %\n")
            if izjednacenih[novi] > 1:
                opis += f"Jednako sličnih starih brojeva: {izjednacenih[novi]}, pa metoda ne može odabrati jedan\n"
        opis += f"Ocjena: {OCJENA_ZAMJENE[ocjena]}"
        net.add_edge(stari, novi, arrows="to", color=BOJE_ZAMJENA[ocjena], width=3,
                     dashes=ocjena == "propušteno", title=opis)
    return net


def pogled_susreta(G: nx.Graph, parovi: pd.DataFrame, oznake_osoba: pd.Series, t: dict = TEKSTOVI) -> Network:
    net = _nova_mreza()
    cvorovi = sorted(set(parovi["osoba_a"]) | set(parovi["osoba_b"]), key=kljuc_broja)
    for broj in cvorovi:
        kat = CLAN if oznake_osoba.get(broj) == POZITIVNO else OSTALI
        _dodaj_cvor(net, G, broj, kat, [_rjesenje(broj, oznake_osoba, t)], t)
    for r in parovi.itertuples(index=False):
        net.add_edge(str(r.osoba_a), str(r.osoba_b), value=int(r.dana), label=str(r.dana),
                     title=f"Brojevi {r.osoba_a} i {r.osoba_b} zvali su preko iste bazne stanice u razmaku od "
                           f"najviše 60 minuta {u_danima(int(r.dana))}.\nBazne stanice: {r.stanice}")
    return net


def legenda(kategorije, t: dict = TEKSTOVI, dodatno=()) -> str:
    stavke = "".join(
        f"<li><span class='tocka' style='background:{BOJE[k]['background']};"
        f"border:{3 if k in DEBELI_RUB else 1}px solid {BOJE[k]['border']}'></span>"
        f"{html.escape(t['legenda'][k])}</li>"
        for k in kategorije
    )
    stavke += "".join(
        f"<li><span class='crta' style='border-top:3px {'dashed' if isprekidano else 'solid'} {boja}'></span>"
        f"{html.escape(tekst)}</li>"
        for boja, isprekidano, tekst in dodatno
    )
    return f"<ul class='legenda'>{stavke}</ul>"


STIL_PODSTRANICE = """<style>
.zaglavlje{font:15px/1.45 system-ui,sans-serif;padding:10px 16px;border-bottom:1px solid #ddd;color:#222}
.zaglavlje h1{font-size:20px;margin:0 0 4px}
.zaglavlje p{margin:2px 0}
.legenda{list-style:none;padding:0;margin:6px 0 0;display:flex;flex-wrap:wrap;gap:4px 18px}
.legenda li{display:flex;align-items:center;gap:6px}
.tocka{display:inline-block;width:14px;height:14px;border-radius:50%;box-sizing:border-box}
.crta{display:inline-block;width:26px;height:0}
.card{border:none !important}
</style>"""


def spremi_mrezu(net: Network, putanja: Path, naslov: str, objasnjenje: str, kategorije, t: dict = TEKSTOVI,
                 dodatno=(), velicina: str = VELICINA) -> Path:
    putanja.parent.mkdir(parents=True, exist_ok=True)
    zaglavlje = (
        f"{STIL_PODSTRANICE}<div class='zaglavlje'><h1>{html.escape(naslov)}</h1>"
        f"<p>{html.escape(objasnjenje)}</p>"
        f"<p>{html.escape(velicina)} {html.escape(INTERAKCIJA)}</p>"
        f"{legenda(kategorije, t, dodatno)}</div>"
    )
    sadrzaj = re.sub(r"<center>\s*<h1></h1>\s*</center>", "", net.generate_html())
    sadrzaj = sadrzaj.replace("<body>", "<body>\n" + zaglavlje, 1)
    putanja.write_text(sadrzaj, encoding="utf-8")
    return putanja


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
            f"<b>{r.naziv} (stanica {r.stanica_id})</b><br>"
            f"Upućeno poziva: {r.poziva}<br>"
            f"Različitih pozivatelja: {r.pozivatelja}<br>"
            f"Poziva članova skupine: {r.poziva_rjesenje}<br>"
            f"Različitih članova skupine: {r.pozivatelja_rjesenje}"
        )
        folium.CircleMarker(
            location=[r.lat, r.lon],
            radius=4 + 16 * math.sqrt(r.poziva / najvise),
            color="#d62728" if r.poziva_rjesenje else "#555555",
            weight=3 if r.poziva_rjesenje else 1,
            fill=True,
            fill_color="#9ecae1",
            fill_opacity=0.7,
            popup=folium.Popup(opis, max_width=300),
            tooltip=f"{r.naziv} – upućeno poziva: {r.poziva}",
        ).add_to(karta)
    napomena = (
        "<div style='position:fixed;bottom:20px;left:20px;z-index:1000;background:white;"
        "padding:8px 10px;border:1px solid #999;font:14px/1.4 sans-serif;max-width:400px'>"
        "<b>Bazne stanice na otoku (VAST 2008)</b><br>"
        "Svaki krug predstavlja jednu baznu stanicu; što je krug veći, preko nje je upućeno više poziva.<br>"
        "Crveni rub: preko te stanice zvao je barem jedan član skupine.<br>"
        "Za pojedinosti kliknite na krug. Položaji stanica su približni jer su očitani sa službene karte, "
        "a podloga nije prikazana jer je otok izmišljen.</div>"
    )
    karta.get_root().html.add_child(folium.Element(napomena))
    karta.fit_bounds([[promet["lat"].min(), promet["lon"].min()], [promet["lat"].max(), promet["lon"].max()]],
                     padding=(40, 40))
    return karta


def spremi_kartu(karta: folium.Map, putanja: Path) -> Path:
    putanja.parent.mkdir(parents=True, exist_ok=True)
    karta.save(str(putanja))
    return putanja


STIL_PREGLEDA = """<style>
body{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f4f5f7;color:#222}
header{padding:20px 28px 6px}
header h1{margin:0 0 6px;font-size:24px}
header p{margin:3px 0;max-width:1000px}
.okviri{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:16px;padding:16px 28px 40px}
.okvir{background:#fff;border:1px solid #d7dae0;border-radius:10px;padding:14px 16px;cursor:pointer;
       display:flex;flex-direction:column;gap:6px;transition:box-shadow .15s}
.okvir:hover{box-shadow:0 4px 14px rgba(0,0,0,.12);border-color:#9aa3b0}
.okvir h2{font-size:17px;margin:0}
.okvir .tehnicki{font-size:12px;color:#667}
.okvir .opis{margin:0;color:#333}
.okvir .napomena{margin:0;font-size:13px;color:#555}
.okvir .rezultat{margin:4px 0 0;padding:8px 10px;background:#f6f7f9;border-radius:6px}
.okvir .otvori{margin-top:auto;color:#1f5fbf;font-weight:600}
#prozor{display:none;position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:10}
#prozor .unutra{position:absolute;inset:2.5vh 2.5vw;background:#fff;border-radius:10px;overflow:hidden;
                display:flex;flex-direction:column}
#prozor .traka{display:flex;justify-content:space-between;align-items:center;padding:6px 12px;
               border-bottom:1px solid #ddd;background:#fafafa}
#prozor button{font-size:15px;padding:4px 12px;cursor:pointer}
#prozor iframe{flex:1;border:0;width:100%}
</style>"""

SKRIPTA_PREGLEDA = """<script>
function otvori(datoteka){
  document.getElementById('okvir-iframe').src = datoteka;
  document.getElementById('nova-kartica').href = datoteka;
  document.getElementById('prozor').style.display = 'block';
}
function zatvori(){
  document.getElementById('prozor').style.display = 'none';
  document.getElementById('okvir-iframe').src = 'about:blank';
}
document.addEventListener('keydown', function(e){ if (e.key === 'Escape') zatvori(); });
</script>"""


def stranica_pregleda(naslov: str, uvod: list, okviri: list) -> str:
    kartice = ""
    for o in okviri:
        napomena = f"<p class='napomena'>{html.escape(o['napomena'])}</p>" if o.get("napomena") else ""
        rezultat = "<br>".join(html.escape(r) for r in o["rezultat"])
        kartice += (
            f"<div class='okvir' onclick=\"otvori('{html.escape(o['datoteka'])}')\">"
            f"<h2>{html.escape(o['naslov'])}</h2>"
            f"<div class='tehnicki'>{html.escape(o['tehnicki'])}</div>"
            f"<p class='opis'>{html.escape(o['opis'])}</p>{napomena}"
            f"<p class='rezultat'>{rezultat}</p>"
            "<span class='otvori'>Otvori prikaz →</span></div>"
        )
    odlomci = "".join(f"<p>{html.escape(t)}</p>" for t in uvod)
    return (
        "<!DOCTYPE html><html lang='hr'><head><meta charset='utf-8'>"
        f"<title>{html.escape(naslov)}</title>{STIL_PREGLEDA}</head><body>"
        f"<header><h1>{html.escape(naslov)}</h1>{odlomci}</header>"
        f"<main class='okviri'>{kartice}</main>"
        "<div id='prozor'><div class='unutra'><div class='traka'>"
        "<a id='nova-kartica' href='#' target='_blank'>Otvori u novoj kartici</a>"
        "<button onclick='zatvori()'>Zatvori ✕</button></div>"
        "<iframe id='okvir-iframe' src='about:blank'></iframe></div></div>"
        f"{SKRIPTA_PREGLEDA}</body></html>"
    )
