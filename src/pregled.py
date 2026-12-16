from pathlib import Path

import networkx as nx
import pandas as pd

from src import analysis, database, evaluacija, sastanci, vizualizacija, zamjene
from src.evaluacija import IZVAN, NEPOZNATO, POZITIVNO
from src.vizualizacija import (CLAN, KRIVO, OSTALI, OZNACEN_NEPOZNAT, POGODAK, PROMASEN, broj_hr,
                               od_ukupno_parova, u_danima)

VAST2008 = {
    "naslov": "VAST 2008 – pregled rezultata analize",
    "uvod": [
        "Podaci: VAST Challenge 2008, Mini Challenge 3 – telefonski pozivi između 400 brojeva na izmišljenom "
        "otoku od 1. do 10. lipnja 2006. Od 9834 zapisa uklonjena su 4 zapisa s negativnim trajanjem, pa se "
        "analizira 9830 poziva.",
        "Službeno rješenje navodi 10 brojeva koje koristi skupina (obitelj Catalano/Vidro). Metode ne koriste "
        "rješenje; ono služi isključivo za provjeru rezultata.",
        "Svaki okvir prikazuje jednu metodu ili dio podataka. Klikom na okvir otvara se interaktivni prikaz.",
    ],
    "tekstovi": vizualizacija.TEKSTOVI,
    "prikazani": "Prikazani su samo brojevi koje je metoda označila i članovi skupine.",
    "izjednaceni": "Ako više brojeva ima jednaku vrijednost kao deseti, označeni su svi.",
    "clanovi_podnaslov": "službeno rješenje",
    "clanovi_opis": "Prikazuje brojeve koje službeno rješenje navodi kao skupinu i pozive među njima. "
                    "Upravo njih metode trebaju pronaći.",
    "ukupno_medu_clanovima": "Ukupno poziva među članovima",
    "cijela_naslov": "Cijela mreža poziva",
    "cijela_opis": "Prikazuje sve brojeve i sve veze bez ikakvog odabira. Zbog gustoće mreže metode su "
                   "prikazane zasebno.",
    "brojac": "Brojeva",
    "opisi": {
        "stupanj": "Mjeri s koliko je različitih brojeva pojedini broj bio u kontaktu. Broj s mnogo sugovornika "
                   "može pripadati organizatoru.",
        "posrednistvo": "Mjeri koliko se često broj nalazi na najkraćem putu između drugih brojeva. Broj koji "
                        "povezuje inače nepovezane dijelove mreže može pripadati posredniku ili vođi.",
        "blizina": "Mjeri koliko je broj u prosjeku blizu svim ostalim brojevima u mreži. Broj blizak svima može "
                   "brzo prenijeti informaciju.",
        "pagerank": "Broj je to važniji što je češće u kontaktu s brojevima koji su i sami važni.",
    },
}

MONTAGNA = {
    "naslov": "Montagna – pregled rezultata analize",
    "uvod": [
        "Podaci: Montagna Operation (Zenodo, CC BY 4.0) – stvarna istraga sicilijanske mafije. Veze su pozivi i "
        "sastanci iz rješenja o istražnom zatvoru Suda u Messini. Analizirane su 144 osobe koje se pojavljuju "
        "u vezama.",
        "Članom skupine smatra se osoba kojoj je sud odredio uhićenje, zatvor ili kućni pritvor, kao i osoba "
        "koja je u bijegu (42 osobe). Članom se ne smatra osoba za koju je zahtjev za uhićenje odbijen, za koju nije bilo "
        "dovoljno dokaza ili koja nije bila umiješana (6 osoba). Za ostale osobe izvor ne navodi ishod.",
        "Svaki okvir prikazuje jednu metodu ili dio podataka. Klikom na okvir otvara se interaktivni prikaz.",
    ],
    "tekstovi": {
        "cvor": "Osoba",
        "veza": "Broj kontakata (poziva i sastanaka) između osoba",
        "jedinice": ("osobe", "osobe", "osoba"),
        "oznacen": "Označena ovom metodom",
        "rjesenje_naslov": "Prema izvoru",
        "rjesenje": {POZITIVNO: "član skupine", IZVAN: "nije član skupine", NEPOZNATO: "ishod nije naveden"},
        "legenda": {
            POGODAK: "Pogodak – metoda je označila osobu koja pripada skupini",
            KRIVO: "Pogrešno označena – metoda je označila osobu koja ne pripada skupini",
            OZNACEN_NEPOZNAT: "Ishod nepoznat – metoda je označila osobu čiji ishod izvor ne navodi",
            PROMASEN: "Promašaj – osoba iz skupine koju metoda nije označila",
            CLAN: "Osoba koja pripada skupini",
            OSTALI: "Ostale osobe",
        },
    },
    "prikazani": "Prikazane su samo osobe koje je metoda označila i članovi skupine.",
    "izjednaceni": "Ako više osoba ima jednaku vrijednost kao deseta, označene su sve.",
    "clanovi_podnaslov": "prema izvoru",
    "clanovi_opis": "Prikazuje osobe koje se prema izvoru smatraju članovima skupine i kontakte među njima. "
                    "Upravo njih metode trebaju pronaći.",
    "ukupno_medu_clanovima": "Ukupno kontakata (poziva i sastanaka) među članovima",
    "cijela_naslov": "Cijela mreža kontakata",
    "cijela_opis": "Prikazuje sve osobe i sve veze bez ikakvog odabira. Zbog gustoće mreže metode su "
                   "prikazane zasebno.",
    "brojac": "Osoba",
    "opisi": {
        "stupanj": "Mjeri s koliko je različitih osoba pojedina osoba bila u kontaktu. Osoba s mnogo sugovornika "
                   "može biti organizator.",
        "posrednistvo": "Mjeri koliko se često osoba nalazi na najkraćem putu između drugih osoba. Osoba koja "
                        "povezuje inače nepovezane dijelove mreže može biti posrednik ili vođa.",
        "blizina": "Mjeri koliko je osoba u prosjeku blizu svim ostalim osobama u mreži. Osoba bliska svima može "
                   "brzo prenijeti informaciju.",
        "pagerank": "Osoba je to važnija što je češće u kontaktu s osobama koje su i same važne.",
    },
}

SKUPOVI = {"vast2008": VAST2008, "montagna": MONTAGNA}

CENTRALNOSTI = [
    ("stupanj", "stupanj", "Broj sugovornika", "centralnost stupnja", "Mjesto po broju sugovornika"),
    ("posrednistvo", "posredništvo", "Posredovanje u mreži", "centralnost posredništva", "Mjesto po posredovanju"),
    ("blizina", "blizina", "Bliskost ostalima u mreži", "centralnost bliskosti", "Mjesto po bliskosti"),
    ("pagerank", "PageRank", "Važnost sugovornika", "PageRank", "Mjesto po važnosti sugovornika"),
]


def datum_hr(t: pd.Timestamp, s_vremenom: bool = False) -> str:
    tekst = f"{t.day}. {t.month}. {t.year}."
    return f"{tekst} u {t.hour}.{t.minute:02d}" if s_vremenom else tekst


def opis_ranga(vrijednosti: pd.Series, jedinice: tuple = ("broja", "broja", "brojeva")) -> dict:
    zaokruzeno = vrijednosti.round(evaluacija.DECIMALE)
    rang = zaokruzeno.rank(method="min", ascending=False)
    koliko = zaokruzeno.map(zaokruzeno.value_counts())
    rezultat = {}
    for broj in vrijednosti.index:
        tekst = f"{int(rang[broj])}. od {len(vrijednosti)}"
        if koliko[broj] > 1:
            tekst += f" (jednaka vrijednost kao kod {vizualizacija.jos_genitiv(int(koliko[broj]) - 1, jedinice)})"
        rezultat[broj] = tekst
    return rezultat


def rezultat_metode(oznaceni, oz: pd.Series) -> list:
    p = evaluacija.procijeni(oznaceni, oz)
    ukupno = int((oz == POZITIVNO).sum())
    retci = [f"Označeno: {p['oznaceno']}", f"Pogođeno: {p['pogodaka']}", f"Pogrešno označeno: {p['izvan_rjesenja']}"]
    if p["nepoznato"]:
        retci.append(f"Nepoznat ishod: {p['nepoznato']}")
    retci.append(f"Nepronađeni članovi: {ukupno - p['pogodaka']} od {ukupno}")
    retci.append(f"Očekivani broj pogodaka pri nasumičnom odabiru: {broj_hr(p['ocekivano_slucajno'])}")
    return retci


def _kategorije_metode(oz: pd.Series) -> list:
    kategorije = [POGODAK, KRIVO]
    if (oz == NEPOZNATO).any():
        kategorije.append(OZNACEN_NEPOZNAT)
    return kategorije + [PROMASEN]


def napravi_pregled(baza: str, izlaz: Path, k: int = 10) -> tuple[Path, list]:
    s = SKUPOVI[baza]
    t = s["tekstovi"]
    putanja = database.BAZE[baza]
    df_kom = database.ucitaj_komunikaciju(putanja)
    G = analysis.izgradi_graf(df_kom)
    oz = evaluacija.oznake(putanja, baza).reindex(list(G.nodes)).fillna(NEPOZNATO)
    mapa = izlaz / baza
    okviri = []
    clanovi = list(oz[oz == POZITIVNO].index)
    kategorije = _kategorije_metode(oz)

    def okvir(datoteka, naslov, tehnicki, opis, rezultat, napomena=""):
        okviri.append({"datoteka": f"{baza}/{datoteka}", "naslov": naslov, "tehnicki": tehnicki,
                       "opis": opis, "napomena": napomena, "rezultat": rezultat})

    def metoda(datoteka, naslov, tehnicki, opis, oznaceni, detalji, napomena=""):
        net = vizualizacija.pogled_metode(G, oznaceni, oz, detalji, t)
        vizualizacija.spremi_mrezu(net, mapa / datoteka, naslov,
                                   " ".join(x for x in (opis, napomena, s["prikazani"]) if x), kategorije, t)
        okvir(datoteka, naslov, tehnicki, opis, rezultat_metode(oznaceni, oz), napomena)

    pod = G.subgraph(clanovi)
    parovi_clanova = [(a, b) for a, b in pod.edges() if a != b]
    vizualizacija.spremi_mrezu(vizualizacija.pogled_clanova(G, oz, t), mapa / "clanovi.html", "Članovi skupine",
                               s["clanovi_opis"], [CLAN], t)
    okvir("clanovi.html", "Članovi skupine", s["clanovi_podnaslov"], s["clanovi_opis"], [
        f"Članova skupine: {len(clanovi)}",
        f"Parova članova u kontaktu: {len(parovi_clanova)}",
        f"{s['ukupno_medu_clanovima']}: {int(sum(pod[a][b]['tezina'] for a, b in parovi_clanova))}",
    ])

    oznaceni_po_metodi, cent = evaluacija.metode(df_kom, G, k)
    for mjera, kljuc, naslov, tehnicki, redak in CENTRALNOSTI:
        rang = opis_ranga(cent[mjera], t["jedinice"])
        metoda(f"{mjera}.html", naslov, f"{tehnicki}, prvih {k}", s["opisi"][mjera],
               oznaceni_po_metodi[f"Centralnost – {kljuc}, prvih {k}"],
               {b: [f"{redak}: {rang[b]}"] for b in G.nodes}, s["izjednaceni"])

    if df_kom["vrijeme"].notna().any():
        nocna = analysis.nocna_aktivnost(df_kom)
        rang = opis_ranga(nocna, t["jedinice"])
        detalji = {b: [f"Udio noćnih poziva (od 22 do 4 sata): {broj_hr(100 * nocna[b], 0)} %",
                       f"Mjesto po udjelu noćnih poziva: {rang[b]}"]
                   if b in nocna.index else ["Udio noćnih poziva: broj nije upućivao pozive"] for b in G.nodes}
        metoda("nocna.html", "Noćni pozivi", f"udio noćnih poziva, prvih {k}",
               "Mjeri udio poziva koje je broj uputio između 22 i 4 sata. Pretpostavka je da se sumnjivi "
               "dogovori češće odvijaju noću.",
               oznaceni_po_metodi[f"Noćna aktivnost, prvih {k}"], detalji, s["izjednaceni"])

        dnevno = analysis.dnevna_aktivnost(df_kom)
        prosjek = dnevno.rolling(7, min_periods=7).mean().shift(1)
        porasti = analysis.promjene_ponasanja(df_kom)
        detalji = {b: [] for b in G.nodes}
        for r in porasti.sort_values("dan").itertuples(index=False):
            detalji[r.broj] += [
                f"Nagli porast: {datum_hr(r.dan)}",
                f"Upućenih poziva tog dana: {int(dnevno.loc[r.dan, r.broj])}",
                f"Prosjek prethodnih 7 dana: {broj_hr(prosjek.loc[r.dan, r.broj], 1)} poziva na dan"]
        for b in G.nodes:
            if not detalji[b]:
                detalji[b] = ["Nagli porast: nije zabilježen"]
        metoda("porasti.html", "Nagli porast broja poziva", "promjena ponašanja, z > 3",
               "Bilježi dan na koji je broj uputio znatno više poziva nego inače, odnosno dan na koji je broj "
               "poziva za više od tri standardne devijacije veći od prosjeka prethodnih sedam dana. Nagla promjena "
               "ponašanja može upućivati na pripremu nekog događaja.",
               oznaceni_po_metodi["Nagli porasti aktivnosti (z > 3)"], detalji)

        prvo = pd.concat([df_kom[["pozivatelj", "vrijeme"]].rename(columns={"pozivatelj": "broj"}),
                          df_kom[["primatelj", "vrijeme"]].rename(columns={"primatelj": "broj"})]
                         ).groupby("broj")["vrijeme"].min()
        pocetak, kraj = df_kom["vrijeme"].min(), df_kom["vrijeme"].max()
        granica = pocetak + (kraj - pocetak) * 0.25
        metoda("novi.html", "Novi telefonski brojevi", "brojevi koji se pojavljuju nakon prve četvrtine razdoblja",
               f"Izdvaja brojeve koji su se prvi put pojavili nakon prve četvrtine promatranog razdoblja, odnosno "
               f"nakon {datum_hr(granica, True)}. Pojava novog broja može značiti da je netko promijenio telefon.",
               oznaceni_po_metodi["Brojevi koji su se pojavili naknadno"],
               {b: [f"Prvo pojavljivanje: {datum_hr(prvo[b], True)}"] for b in G.nodes})

        rjesenje_zamjena = database.ucitaj_zamjene(putanja)
        if not rjesenje_zamjena.empty:
            predlozene = zamjene.moguce_zamjene(df_kom)
            ocjene = evaluacija.procijeni_zamjene(predlozene, rjesenje_zamjena)
            brojac = ocjene["ocjena"].value_counts()
            opis = ("Za svaki novi broj traži se stari broj s najsličnijim krugom sugovornika. Ako novi broj zove "
                    "iste ljude koje je prije zvao neki stari broj, vjerojatno oba broja koristi ista osoba.")
            vizualizacija.spremi_mrezu(
                vizualizacija.pogled_zamjena(G, ocjene, predlozene, oz, t), mapa / "zamjene.html",
                "Zamjena telefonskih brojeva",
                f"{opis} Strelica vodi od starog prema novom broju. Za ocjenu postavite pokazivač miša na strelicu.",
                [CLAN, OSTALI], t, vizualizacija.legenda_zamjena(ocjene["ocjena"]),
                "Sve točke su jednake veličine; boja strelice pokazuje ocjenu zamjene.")
            retci = [f"Zamjena u rješenju: {len(rjesenje_zamjena)}",
                     f"Točno pronađene: {brojac.get('točno', 0)}",
                     f"Pogrešan stari broj: {brojac.get('pogrešan stari broj', 0)}"]
            if brojac.get("neodređeno: točan broj među izjednačenima", 0):
                retci.append("Točan stari broj među jednako sličnima: "
                             f"{brojac['neodređeno: točan broj među izjednačenima']}")
            retci += [f"Propuštene: {brojac.get('propušteno', 0)}",
                      f"Prijedlozi za brojeve izvan rješenja: {brojac.get('novi broj nije u rješenju', 0)}"]
            okvir("zamjene.html", "Zamjena telefonskih brojeva", "sličnost kruga sugovornika", opis, retci)

    if df_kom["stanica_id"].notna().any():
        tablica = sastanci.susreti(df_kom, 60)
        vrh = sastanci.prvih_k_parova(tablica, k)
        clanski = sastanci.parovi_iz_skupa(tablica, clanovi)
        u_vrhu = sastanci.parovi_iz_skupa(vrh, clanovi)
        ocekivano = len(vrh) * len(clanski) / len(tablica) if len(tablica) else 0.0
        opis = ("Dva broja smatraju se istovremeno prisutnima na istoj lokaciji ako su pozive uputila preko iste "
                "bazne stanice u razmaku od najviše 60 minuta. Za svaki par broji se u koliko se različitih dana "
                "to dogodilo.")
        vizualizacija.spremi_mrezu(
            vizualizacija.pogled_susreta(G, vrh, oz, t), mapa / "susreti.html",
            "Istovremena prisutnost na istoj lokaciji",
            f"{opis} Prikazano je prvih {k} parova (ako više parova ima jednak broj dana kao deseti, prikazani "
            "su svi).", [CLAN, OSTALI], t,
            velicina="Veća točka označava više različitih sugovornika. Broj na crti označava broj dana; deblja "
                     "crta znači više dana.")
        retci = [f"Prikazanih parova: {len(vrh)}",
                 f"Parova u kojima su oba broja članovi skupine: {len(u_vrhu)}",
                 f"Očekivano pri nasumičnom odabiru: {broj_hr(ocekivano)}"]
        if not clanski.empty:
            prvi = clanski.iloc[0]
            retci.append(f"Najčešće istovremeno prisutni članovi: {prvi['osoba_a']} i {prvi['osoba_b']}, "
                         f"{u_danima(int(prvi['dana']))} ({int(prvi['rang'])}. mjesto "
                         f"{od_ukupno_parova(len(tablica))})")
        okvir("susreti.html", "Istovremena prisutnost na istoj lokaciji", "ista bazna stanica, razmak do 60 minuta",
              opis, retci)

        promet = vizualizacija.promet_po_stanicama(df_kom, database.ucitaj_stanice(putanja), clanovi)
        vizualizacija.spremi_kartu(vizualizacija.karta_stanica(promet), mapa / "karta.html")
        okvir("karta.html", "Karta baznih stanica", "lokacije poziva",
              "Prikazuje bazne stanice (odašiljače) na otoku. Veći krug znači da je preko te stanice upućeno više "
              "poziva.",
              [f"Baznih stanica: {len(promet)}",
               f"Stanica preko kojih je zvao barem jedan član skupine: {int((promet['poziva_rjesenje'] > 0).sum())}"])

    vizualizacija.spremi_mrezu(vizualizacija.pogled_cijele_mreze(G, oz, t), mapa / "cijela_mreza.html",
                               s["cijela_naslov"], s["cijela_opis"], [CLAN, OSTALI], t)
    okvir("cijela_mreza.html", s["cijela_naslov"], "svi zapisi", s["cijela_opis"],
          [f"{s['brojac']}: {G.number_of_nodes()}",
           f"Parova u kontaktu: {G.number_of_edges() - nx.number_of_selfloops(G)}"])

    stranica = izlaz / f"pregled_{baza}.html"
    stranica.parent.mkdir(parents=True, exist_ok=True)
    stranica.write_text(vizualizacija.stranica_pregleda(s["naslov"], s["uvod"], okviri), encoding="utf-8")
    return stranica, okviri
