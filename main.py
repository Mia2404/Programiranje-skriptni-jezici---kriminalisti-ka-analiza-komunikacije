import argparse
from pathlib import Path

import pandas as pd

from src import analysis, database, evaluacija, montagna, sastanci, skupina, vast2008, vast2018, vizualizacija, zamjene

UCITAVACI = {
    "vast2008": vast2008.ucitaj,
    "vast2018": vast2018.ucitaj,
    "montagna": montagna.ucitaj,
}


def naredba_ucitaj(args):
    nazivi = list(UCITAVACI) if args.skup == "sve" else [args.skup]
    for naziv in nazivi:
        print(f"\n[{naziv}] učitavanje...")
        podaci = UCITAVACI[naziv]()
        if "neispravni" in podaci and not podaci["neispravni"].empty:
            print(f"Izbačeno zapisa s negativnim trajanjem: {len(podaci['neispravni'])}")
        putanja = database.BAZE[naziv]
        database.spremi(putanja, podaci)

        sazetak = database.sazetak(putanja)
        print(f"Osoba/brojeva: {sazetak['osoba']}")
        print(f"Zapisa komunikacije: {sazetak['zapisa']}")
        print("Po vrsti:", sazetak["po_vrsti"])
        if sazetak["od"]:
            print(f"Razdoblje: {sazetak['od']} – {sazetak['do']}")
        else:
            print("Razdoblje: podaci nemaju vrijeme")
        print(f"Zapisa u rješenju (scenarij): {sazetak['scenarij']}")
        print(f"Baza spremljena u: {putanja}")


def naredba_analiziraj(args):
    putanja = database.BAZE[args.baza]
    if args.baza == "vast2018":
        analiziraj_vast2018(putanja)
        return

    df_kom = database.ucitaj_komunikaciju(putanja)
    osobe = database.ucitaj_osobe(putanja).set_index("broj")["ime"]

    G = analysis.izgradi_graf(df_kom)
    print(f"\nMreža: {G.number_of_nodes()} čvorova, {G.number_of_edges()} veza\n")

    cent = analysis.centralnost(G)
    if osobe.notna().any():
        cent.insert(0, "ime", cent.index.map(osobe))
    print("Top 10 po posredništvu (betweenness):")
    print(cent.head(10).round(3).to_string())

    if df_kom["vrijeme"].isna().all():
        print("\nPodaci nemaju vrijeme, pa vremenska analiza nije moguća.")
        return

    print("\nTop 5 po noćnoj aktivnosti:")
    print(analysis.nocna_aktivnost(df_kom).head(5).round(2).to_string())

    print("\nNeuobičajeni porasti aktivnosti:")
    promjene = analysis.promjene_ponasanja(df_kom)
    print(promjene.head(10).round({"z": 2}).to_string() if not promjene.empty else "Nema.")

    print("\nBrojevi koji su se pojavili naknadno:")
    novi = analysis.novi_brojevi(df_kom)
    print(novi.to_string() if not novi.empty else "Nema.")

    print("\nMoguće zamjene brojeva (stari broj s najvećim udjelom zajedničkih kontakata, Jaccard;")
    print("ako je više starih brojeva izjednačeno, navedeni su svi):")
    zam = zamjene.moguce_zamjene(df_kom)
    print(zam.round({"slicnost": 3}).to_string(index=False) if not zam.empty else "Nema.")

    if df_kom["stanica_id"].notna().any():
        print("\nNa istom mjestu u isto vrijeme (pozivi s iste bazne stanice u razmaku do 60 minuta;")
        print("broji se broj različitih dana, prikazano prvih 10 parova uz izjednačene):")
        par = sastanci.prvih_k_parova(sastanci.susreti(df_kom, 60), 10)
        print(par.to_string(index=False) if not par.empty else "Nema.")


def _skupina_vast2018(putanja):
    sc = database.ucitaj_scenarij(putanja)
    osobe = database.ucitaj_osobe(putanja).set_index("broj")["ime"]
    clanovi = set(sc["broj"])
    print("Dohvaćanje zapisa oko skupine...")
    return clanovi, osobe, skupina.zapisi_oko(putanja, clanovi)


def analiziraj_vast2018(putanja):
    clanovi, osobe, df = _skupina_vast2018(putanja)
    print(f"\nSumnjiva skupina prema insajderu: {len(clanovi)} osoba")
    print(f"Zapisa u kojima sudjeluje barem jedan član: {len(df)}")
    print("Po vrsti:", df["tip"].value_counts().to_dict())

    unutra = df[df["pozivatelj"].isin(clanovi) & df["primatelj"].isin(clanovi)]
    print(f"Od toga unutar skupine: {len(unutra)}")

    print("\nBliski suradnici (prvih 10 osoba izvan popisa po broju različitih članova s kojima su u kontaktu):")
    suradnici = skupina.bliski_suradnici(df, clanovi, k=10)
    suradnici.insert(0, "ime", suradnici.index.map(osobe))
    print(suradnici.to_string())

    print("\nKontakti unutar skupine po mjesecima:")
    print(skupina.unutarnji_tijek(df, clanovi).to_string())

    insajder = database.ucitaj_insajder(putanja)
    kupnje = insajder[insajder["tip"] == "kupnja"].copy()
    kupnje.insert(1, "kupac", kupnje["pozivatelj"].map(osobe))
    kupnje.insert(3, "prodavac", kupnje["primatelj"].map(osobe))
    print("\nSumnjive kupnje prema insajderu:")
    print(kupnje[["pozivatelj", "kupac", "primatelj", "prodavac", "vrijeme", "izvor"]].to_string(index=False))

    kupci = sorted(set(kupnje.loc[kupnje["izvor"].str.contains("Other_"), "pozivatelj"]))
    if kupci:
        print("\nKupci iz ostalih sumnjivih kupnji:")
        oko_kupaca = skupina.zapisi_oko(putanja, kupci)
        profili = pd.DataFrame([skupina.profil_osobe(oko_kupaca, k, clanovi) for k in kupci])
        profili.insert(1, "ime", profili["broj"].map(osobe))
        print(profili.to_string(index=False))


def evaluiraj_vast2018(putanja):
    clanovi, osobe, df = _skupina_vast2018(putanja)
    tablica = skupina.izostavi_jednog(df, clanovi)
    tablica.insert(1, "ime", tablica["clan"].map(osobe))
    print(f"\nSkup: vast2018")
    print("Provjera izostavljanjem: svaki član se redom izostavi iz skupine, a ostale osobe se rangiraju")
    print("po broju različitih preostalih članova s kojima su u kontaktu. Gleda se rang izostavljenog člana.")
    print(f"\nČlanova: {len(tablica)}")
    for k in (1, 10, 50):
        print(f"Izostavljeni član na rangu do {k}: {int((tablica['rang'] <= k).sum())}")
    print(f"Nije povezan ni s jednim preostalim članom: {int(tablica['rang'].isna().sum())}")
    print(f"Medijan ranga: {tablica['rang'].median()}, očekivano kod nasumičnog rangiranja: "
          f"{tablica['ocekivano_slucajno'].median()}")
    print("\nRezultat po članu:")
    print(tablica.to_string(index=False))


def naredba_evaluiraj(args):
    if args.baza == "vast2018":
        evaluiraj_vast2018(database.BAZE["vast2018"])
        return

    tablica, rang, oz = evaluacija.evaluiraj(args.baza, k=args.k)
    pozitivnih = int((oz == evaluacija.POZITIVNO).sum())
    print(f"\nSkup: {args.baza}")
    print(f"Osoba u mreži: {len(oz)}")
    print(f"U rješenju: {pozitivnih}, izvan rješenja: {int((oz == evaluacija.IZVAN).sum())}, "
          f"nepoznato: {int((oz == evaluacija.NEPOZNATO).sum())}")
    if args.baza == "montagna":
        print("U rješenju = osobe kojima je sud odredio uhićenje, zatvor ili kućni pritvor, ili su u bijegu.")
        print("Izvan rješenja = odbijen zahtjev za uhićenje, nedostatak dokaza ili nije umiješan.")
        print("Nepoznato = ishod nije naveden u izvoru.")

    prikaz = tablica.copy()
    for stupac in ("preciznost", "odziv"):
        prikaz[stupac] = prikaz[stupac].map(lambda v: "–" if pd.isna(v) else f"{v:.0%}")
    prikaz["ocekivano_slucajno"] = prikaz["ocekivano_slucajno"].round(2)
    print("\nRezultati po metodi:")
    print(prikaz.to_string(index=False))

    print(f"\nRang osoba iz rješenja po posredništvu (od {len(oz)}; izjednačene osobe dijele isti rang):")
    print(rang.to_string(index=False))

    putanja = database.BAZE[args.baza]
    rjesenje_zamjena = database.ucitaj_zamjene(putanja)
    if not rjesenje_zamjena.empty:
        df_kom = database.ucitaj_komunikaciju(putanja)
        ocjene = evaluacija.procijeni_zamjene(zamjene.moguce_zamjene(df_kom), rjesenje_zamjena)
        print("\nZamjene brojeva u usporedbi sa službenim rješenjem:")
        print(ocjene.to_string(index=False))
        brojac = ocjene["ocjena"].value_counts()
        print(f"Točno: {brojac.get('točno', 0)} od {len(rjesenje_zamjena)}, "
              f"pogrešan stari broj: {brojac.get('pogrešan stari broj', 0)}, "
              f"neodređeno: {brojac.get('neodređeno: točan broj među izjednačenima', 0)}, "
              f"novi broj nije u rješenju: {brojac.get('novi broj nije u rješenju', 0)}, "
              f"propušteno: {brojac.get('propušteno', 0)}")

        if df_kom["stanica_id"].notna().any():
            tablica_susreta = sastanci.susreti(df_kom, 60)
            vrh = sastanci.prvih_k_parova(tablica_susreta, 10)
            obiteljski = sastanci.parovi_iz_skupa(tablica_susreta, oz[oz == evaluacija.POZITIVNO].index)
            u_vrhu = sastanci.parovi_iz_skupa(vrh, oz[oz == evaluacija.POZITIVNO].index)
            ocekivano = len(vrh) * len(obiteljski) / len(tablica_susreta) if len(tablica_susreta) else 0.0
            print("\nIsto mjesto u isto vrijeme (prozor 60 minuta):")
            print(f"Parova s barem jednim susretom: {len(tablica_susreta)}, od toga oba iz rješenja: {len(obiteljski)}")
            print(f"Među prvih {len(vrh)} parova oba iz rješenja: {len(u_vrhu)}, "
                  f"očekivano kod nasumičnog odabira: {ocekivano:.2f}")
            print(f"Parovi iz rješenja (rang od {len(tablica_susreta)}):")
            print(obiteljski.to_string(index=False) if not obiteljski.empty else "Nema.")


IZLAZ = Path(__file__).parent / "izlaz"


def naredba_vizualiziraj(args):
    putanja = database.BAZE[args.baza]
    df_kom = database.ucitaj_komunikaciju(putanja)
    G = analysis.izgradi_graf(df_kom)
    oz = evaluacija.oznake(putanja, args.baza).reindex(list(G.nodes)).fillna(evaluacija.NEPOZNATO)
    posrednistvo = analysis.centralnost(G)["posrednistvo"]
    istaknuti = evaluacija.prvih_k(posrednistvo, args.k)
    rang = posrednistvo.round(evaluacija.DECIMALE).rank(method="min", ascending=False)

    net = vizualizacija.mreza(G, istaknuti, oz, rang)
    legenda = vizualizacija.legenda_mreze(args.k, bool((oz == evaluacija.NEPOZNATO).any()))
    datoteka = vizualizacija.spremi_mrezu(net, IZLAZ / f"mreza_{args.baza}.html", legenda)
    print(f"\nMreža: {G.number_of_nodes()} čvorova, {G.number_of_edges()} veza")
    print(f"Crvena ispuna: prvih {args.k} po posredništvu (uz izjednačene: {len(istaknuti)})")
    print(f"Debeli crni rub: osoba iz rješenja ({int((oz == evaluacija.POZITIVNO).sum())})")
    if (oz == evaluacija.NEPOZNATO).any():
        print(f"Isprekidani rub: ishod nepoznat ({int((oz == evaluacija.NEPOZNATO).sum())})")
    print(f"Spremljeno: {datoteka}")

    stanice = database.ucitaj_stanice(putanja)
    if stanice.empty:
        print("\nSkup nema baznih stanica, pa karta nije napravljena.")
        return
    promet = vizualizacija.promet_po_stanicama(df_kom, stanice, oz[oz == evaluacija.POZITIVNO].index)
    datoteka = vizualizacija.spremi_kartu(vizualizacija.karta_stanica(promet), IZLAZ / f"karta_{args.baza}.html")
    print(f"\nKarta: {len(promet)} baznih stanica, {int(promet['poziva'].sum())} poziva s poznatom stanicom")
    print(f"Stanice s kojih je zvala barem jedna osoba iz rješenja: {int((promet['poziva_rjesenje'] > 0).sum())}")
    print(f"Spremljeno: {datoteka}")


def main():
    parser = argparse.ArgumentParser(description="Kriminalistička analiza komunikacije")
    sub = parser.add_subparsers(dest="naredba", required=True)

    p_uc = sub.add_parser("ucitaj", help="učitava skup podataka u SQLite bazu")
    p_uc.add_argument("skup", choices=[*UCITAVACI, "sve"])
    p_uc.set_defaults(func=naredba_ucitaj)

    p_an = sub.add_parser("analiziraj", help="pokreće analizu nad bazom")
    p_an.add_argument("--baza", choices=list(database.BAZE), default="vast2008")
    p_an.set_defaults(func=naredba_analiziraj)

    p_ev = sub.add_parser("evaluiraj", help="uspoređuje rezultate analize s rješenjem")
    p_ev.add_argument("--baza", choices=list(database.BAZE), default="vast2008")
    p_ev.add_argument("--k", type=int, default=10, help="koliko prvih osoba uzeti kod rangiranja")
    p_ev.set_defaults(func=naredba_evaluiraj)

    p_vi = sub.add_parser("vizualiziraj", help="sprema interaktivnu mrežu i kartu baznih stanica u mapu izlaz")
    p_vi.add_argument("--baza", choices=["vast2008", "montagna"], default="vast2008")
    p_vi.add_argument("--k", type=int, default=10, help="koliko prvih osoba po posredništvu istaknuti")
    p_vi.set_defaults(func=naredba_vizualiziraj)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
