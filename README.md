# Kriminalistička analiza komunikacije

Aplikacija za analizu komunikacije osumnjičenika na temelju zapisa o komunikaciji (pozivi, e-mailovi,
sastanci, kupnje). Iz podataka gradi mrežu kontakata, identificira ključne osobe pomoću mjera
centralnosti, prati kretanje kroz bazne stanice i otkriva promjene u ponašanju kroz vrijeme.

Projekt radi isključivo nad **vanjskim, javno dostupnim skupovima podataka s poznatim rješenjem**.
Podatke nije izradio autor projekta, pa rezultat analize nije moguće prilagoditi podacima.
Rješenje se koristi samo za provjeru točnosti, nikad u samoj analizi.

## Skupovi podataka

| Skup | Vrsta | Sadržaj | Rješenje |
|---|---|---|---|
| VAST 2008 MC3 | sintetički, izradili organizatori VAST Challengea | 9 834 poziva, 400 brojeva, 30 baznih stanica, 1.–10. 6. 2006. | službeno rješenje (`CellCallsSolution.doc`) |
| VAST 2018 MC3 | sintetički, izradili organizatori VAST Challengea | 10,6 mil. poziva, 14,6 mil. e-mailova, 762 tis. kupnji, 127 tis. sastanaka, svibanj 2015. – prosinac 2017. | insajderov popis 20 osoba i zapisi koje je označio kao sumnjive |
| Montagna | stvarni podaci sudskog postupka | mreža prisluškivanih poziva (150 zapisa veza, ukupno 276 poziva) i praćenih sastanaka (289 zapisa veza, ukupno 456 sastanaka), bez vremena | uloge osoba i ishod postupka (uhićen, u bijegu…) |

### VAST 2008 – Mini Challenge 3: Cell Phone Calls

- Izvor: Visual Analytics Benchmark Repository,
  https://visualdata.wustl.edu/varepository/VAST_Challenge_2008/challenges/MC3_-_Cell_Phone_Calls/
- `data/CellPhoneCallRecords.csv` – originalni zapisi poziva.
- `data/vast2008_stanice.csv` – **približne** koordinate 30 baznih stanica. Očitane su s karte
  `Cell Locations on Isla.ppt` iz službenog paketa podataka: položaj oznake svake stanice preračunat je
  u geografske koordinate pomoću koordinatne mreže ucrtane na karti. U službenom opisu podataka navodi se
  da položaji stanica na karti nisu precizni.
- Rješenje: imena osoba i zamjene brojeva preuzete su iz službenog rješenja (`CellCallsSolution.doc`),
  koje navodi da je raspored osoba po brojevima "jedan mogući raspored". Imena se spremaju samo u
  tablicu `scenarij`; analiza radi isključivo s brojevima.
- 4 zapisa imaju negativno trajanje poziva; pri učitavanju se izbacuju.

### VAST 2018 – Mini Challenge 3

- Izvor: Visual Analytics Benchmark Repository, VAST Challenge 2018, Mini-Challenge 3.
- Datoteke su prevelike za GitHub (oko 650 MB) i nisu dio repozitorija. Za učitavanje treba ove datoteke
  iz službenog paketa kopirati u `data/vast2018/`:
  `calls.csv`, `emails.csv`, `purchases.csv`, `meetings.csv`, `CompanyIndex.csv`,
  `Suspicious_calls.csv`, `Suspicious_emails.csv`, `Suspicious_purchases.csv`,
  `Suspicious_meetings.csv`, `Other_suspicious_purchases.csv`.
- Vrijeme je u izvornim datotekama zadano u sekundama od 11. 5. 2015. u 14:00 (prema
  `Backgrounder_on_Kasios_International_data.docx`).
- Sumnjiva skupina: 20 imena iz insajderova pisma (`Insider_letter_to_M_Vogel.docx`).
- U službenom paketu podataka nema rješenja; rezultati se mogu usporediti s objavljenim odgovorima timova.
- Uočena nedosljednost: sumnjiva kupnja iz `Suspicious_purchases.csv` (1847246 → 2038003) ima vrijeme
  74 565 933 s, a u `purchases.csv` ista kupnja ima vrijeme 74 525 933 s (razlika 40 000 s).

### Montagna Operation

- Izvor: Cavallaro L. i sur., *Criminal Network: The Sicilian Mafia. "Montagna Operation"*, Zenodo,
  https://doi.org/10.5281/zenodo.3938818, licenca CC BY 4.0.
- Podaci potječu iz rješenja o istražnom zatvoru Suda u Messini (14. 3. 2007.).
- `data/montagna/` – izvorne datoteke bez izmjena.
- Svaki redak datoteka s pozivima i sastancima je jedna veza između dvije osobe, a stupac `Weight`
  je broj poziva odnosno sastanaka. Datoteke sadrže 95 osoba i 120 različitih parova u pozivima te
  95 osoba i 249 različitih parova u sastancima. Opis skupa na Zenodu navodi drukčije brojeve
  (100 čvorova i 124 brida za pozive, 101 čvor i 256 bridova za sastanke).
- Uočene nepravilnosti u izvornim datotekama, koje se pri učitavanju ne mijenjaju:
  - u pozivima se jednom pojavljuje oznaka `52` umjesto oblika `N52` (veza N18 – 52, težina 4),
  - u sastancima postoji veza osobe same sa sobom (N47 – N47),
  - neki parovi se pojavljuju u više redaka (pozivi: N43 – N47, N66 – N61; sastanci: N22 – N18,
    N43 – N47, N47 – N27); težine takvih redaka se zbrajaju,
  - osobe `52` i `N35` nemaju redak u datoteci s ulogama, a osoba N154 ima ulogu, ali se ne pojavljuje
    ni u pozivima ni u sastancima.

## Pokretanje

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

pip install -r requirements.txt

python main.py ucitaj vast2008
python main.py ucitaj montagna
python main.py ucitaj vast2018     # traje nekoliko minuta
python main.py ucitaj sve

python main.py analiziraj --baza vast2008
python main.py analiziraj --baza montagna

python main.py analiziraj --baza vast2018

python main.py evaluiraj --baza vast2008
python main.py evaluiraj --baza montagna
python main.py evaluiraj --baza vast2018

python main.py vizualiziraj --baza vast2008   # pregledna stranica izlaz/pregled_vast2008.html
python main.py vizualiziraj --baza montagna   # pregledna stranica izlaz/pregled_montagna.html

python app.py                      # web sučelje na http://127.0.0.1:5000

python -m pytest                   # automatski testovi
```

## Metode analize i njihove postavke

Postavke su odabrane unaprijed i jednake su za sve skupove podataka; ne prilagođavaju se rezultatima.

| Metoda | Postavka |
|---|---|
| mreža kontakata | dvije osobe su povezane ako su barem jednom komunicirale; težina veze je broj kontakata |
| centralnost | stupanj, posredništvo, blizina i PageRank (networkx); za posredništvo i blizinu udaljenost je 1 / težina |
| noćna aktivnost | udio odlaznih kontakata između 22:00 i 03:59 |
| nagli porasti | dnevni broj odlaznih kontakata uspoređuje se s prosjekom prethodnih 7 dana; porast je z > 3 |
| novi brojevi | brojevi koji se prvi put pojavljuju nakon prve četvrtine promatranog razdoblja |
| isto mjesto u isto vrijeme | dvije osobe uputile su poziv s iste bazne stanice u razmaku do 60 minuta (poznata je samo lokacija pozivatelja); za svaki par broji se broj različitih dana |
| zamjene brojeva | za svaki novi broj traži se stari broj s najvećim Jaccardovim koeficijentom između kontakata novog broja od njegove prve pojave i kontakata starog broja prije tog trenutka; nema praga; ako više starih brojeva ima istu najveću sličnost, navode se svi |

Granica za nove brojeve izražena je kao udio razdoblja, a ne kao fiksan broj dana, jer skupovi traju
različito dugo (VAST 2008 10 dana, VAST 2018 oko 2,6 godina).

## Analiza skupine u VAST 2018

VAST 2018 ima 26 milijuna zapisa i 642 631 osobu, pa se ne analizira cijela mreža, nego podmreža oko
skupine koju je naveo insajder. Zadatak iz službenog obrasca natjecanja je pronaći skupinu u podacima,
utvrditi tko je s njom blisko povezan, opisati kako se skupina mijenja kroz vrijeme i provjeriti
postoje li slične skupine oko ostalih sumnjivih kupnji. Pravila su određena prije pokretanja analize:

| Korak | Pravilo |
|---|---|
| podmreža | svi zapisi (pozivi, e-mailovi, sastanci, kupnje) u kojima sudjeluje barem jedan od 20 članova |
| povezanost sa skupinom | broj različitih članova s kojima je osoba u kontaktu bilo kojim kanalom; kod izjednačenih više ukupnih kontakata sa skupinom; izjednačeni dijele rang |
| bliski suradnici | prvih 10 osoba izvan popisa po povezanosti (uz sve izjednačene s desetom) |
| tijek kroz vrijeme | broj kontakata unutar skupine po mjesecima i po vrsti |
| ostale sumnjive kupnje | za svakog kupca: broj kontakata, broj različitih osoba, kontakti sa skupinom |

Provjera izostavljanjem (`python main.py evaluiraj --baza vast2018`): svaki od 20 članova se redom
izostavi, ostale osobe se rangiraju po povezanosti s preostalih 19 članova i gleda se rang izostavljenog
člana. Ako je izostavljeni član visoko rangiran, metoda bi ga pronašla i bez insajderova popisa.
Za usporedbu se ispisuje očekivani rang kod nasumičnog rangiranja.

Napomena: kod kupnji je primatelj prodavač, pa među bliskim suradnicima može biti prodavač kod kojeg
je kupovalo više članova skupine.

## Provjera rezultata (`evaluiraj`)

Naredba `evaluiraj` pokreće sve metode analize i tek nakon toga uspoređuje njihove rezultate s
rješenjem. Metode rješenje ne vide.

Za svaku metodu ispisuje se:

| Stupac | Značenje |
|---|---|
| `oznaceno` | koliko je osoba metoda izdvojila (kod rangiranja prvih *k*, zadano 10) |
| `pogodaka` | koliko ih je u rješenju |
| `izvan_rjesenja` | koliko ih nije u rješenju |
| `nepoznato` | za koliko njih izvor ne navodi ishod (samo Montagna) |
| `preciznost` | pogodaka / (pogodaka + izvan rješenja) |
| `odziv` | pogodaka / broj svih osoba iz rješenja u mreži |
| `ocekivano_slucajno` | koliko bi pogodaka u prosjeku dao nasumičan odabir istog broja osoba |

Što se smatra rješenjem:

- **VAST 2008:** 10 brojeva iz službenog rješenja (5 osoba, stari i novi broj). Svi ostali brojevi
  su "izvan rješenja". Službeno rješenje ne tvrdi da su ostali brojevi nevini (npr. brojevi 97 i 137
  komuniciraju s brojem 200), pa "izvan rješenja" ne znači nužno "nedužan".
- **Montagna:** "u rješenju" su osobe kojima je sud odredio uhićenje, zatvor ili kućni pritvor te
  osobe u bijegu; "izvan rješenja" su osobe kojima je zahtjev za uhićenje odbijen, za koje nema dovoljno
  dokaza ili koje nisu umiješane; za ostale izvor ne navodi ishod ("nepoznato").
- **VAST 2018:** 20 osoba s insajderova popisa; provjera je opisana u sljedećem poglavlju.

Ispisuje se i rang svake osobe iz rješenja po posredništvu, što ne ovisi o odabranom *k*.

Za VAST 2008 uspoređuju se i zamjene brojeva sa službenim rješenjem: za svaki predloženi par ispisuje
se je li točan, je li novi broj povezan s pogrešnim starim brojem ili novi broj uopće nije u rješenju,
te koje zamjene iz rješenja nisu pronađene. Par se broji kao točan samo ako je točan stari broj jedini
s najvećom sličnošću; ako je izjednačen s drugim brojevima, ocjena je "neodređeno". Pravilo zamjena ne može pronaći broj 360 jer se on pojavljuje
i prije osmog dana, pa nije "nov", ni vođu (200 → 300) jer vođa nakon zamjene zove nove brojeve
svojih ljudi, pa stari i novi broj nemaju zajedničkih kontakata.

Za VAST 2008 provjerava se i jesu li parovi koji su najčešće na istom mjestu u isto vrijeme članovi
obitelji iz rješenja. Prozor od 60 minuta je pretpostavka, pa je provjeren i za 15, 30 i 120 minuta:
ni za jednu vrijednost među prvih 10 parova nema nijednog para u kojem su obje osobe iz rješenja.
Članovi obitelji su u cijelom razdoblju na istom mjestu u isto vrijeme najviše 2 dana, pa ova metoda
na ovim podacima ne izdvaja skupinu. Službeno rješenje ne navodi sastanke, pa se provjerava samo
susreću li se članovi obitelji češće od slučajnog.

Izjednačene vrijednosti: osobe s istom vrijednošću mjere (zaokruženom na 12 decimala) dijele isti rang
(npr. u Montagni 106 od 144 osobe ima posredništvo 0 i sve dijele rang 39). Kod odabira prvih *k*
uključuju se i sve osobe izjednačene s *k*-tom, pa metoda može označiti više od *k* osoba. Tako
rezultat ne ovisi o redoslijedu zapisa ni o verziji biblioteka.

## Pregled rezultata (`vizualiziraj`)

Naredba `python main.py vizualiziraj --baza vast2008` (ili `--baza montagna`) sprema u mapu `izlaz/`
preglednu stranicu `pregled_<skup>.html` i interaktivne prikaze u podmapi `izlaz/<skup>/`. Mapa nije
u gitu jer se uvijek može ponovno napraviti. Stranica se otvara u pregledniku.

Pregledna stranica ima po jedan okvir za svaku metodu. U okviru su naslov, stručni naziv metode,
kratko objašnjenje i rezultat: koliko je metoda označila, koliko je pogođeno, koliko je pogrešno
označeno, koliko članova skupine nije pronađeno i koliki se broj pogodaka očekuje pri nasumičnom
odabiru. Brojke su iste kao u `evaluiraj`.

Klikom na okvir otvara se interaktivna mreža samo s brojevima koje je ta metoda označila i
članovima skupine, s kontaktima među njima. Za sve metode vrijede ista pravila:

| Izgled točke | Značenje |
|---|---|
| zelena | pogodak: metoda je označila člana skupine |
| narančasta | pogrešno označen: metoda je označila nekoga tko ne pripada skupini |
| siva | ishod nepoznat: metoda je označila osobu čiji ishod izvor ne navodi (samo Montagna) |
| bijela s crnim rubom | promašaj: član skupine kojeg metoda nije označila |

Veća točka označava više različitih sugovornika, a deblja crta više međusobnih kontakata. Kad se
pokazivač miša postavi na točku, prikazuju se pojedinosti (npr. mjesto na ljestvici, dan naglog
porasta i broj poziva tog dana, vrijeme prvog pojavljivanja broja).

Posebni prikazi:
- članovi skupine i kontakti među njima (ono što program treba pronaći),
- zamjena brojeva: strelica vodi od starog prema novom broju; zelena je točna zamjena, narančasta
  pogrešna ili zamjena koje nema u rješenju, crna isprekidana zamjena iz rješenja koju metoda nije
  pronašla,
- istovremena prisutnost na istoj lokaciji: prvih 10 parova, broj na crti je broj dana,
- karta 30 baznih stanica (folium) bez podloge jer je otok izmišljen, a položaji su približni
  (vidi `data/vast2008_stanice.csv`),
- cijela mreža svih brojeva.

Veza osobe same sa sobom (u Montagni N47 – N47) ne crta se i ne broji među parovima u kontaktu ni
među sugovornicima.
Prikazi služe za pregled rezultata i ne mijenjaju nijednu metodu ni brojku iz `evaluiraj`.

## Model podataka

Svaki skup podataka sprema se u zasebnu SQLite bazu (`data/vast2008.db`, `data/vast2018.db`,
`data/montagna.db`) s istom shemom.

| Tablica | Opis |
|---|---|
| `osobe` | broj ili ID osobe i ime, ako je poznato |
| `bazne_stanice` | identifikator, naziv i koordinate stanice (samo VAST 2008) |
| `komunikacija` | pozivatelj, primatelj, vrijeme, tip (poziv/email/sastanak/kupnja), trajanje, bazna stanica, težina |
| `scenarij` | imena i uloge iz rješenja – koristi se samo za provjeru točnosti analize |
| `zamjene_brojeva` | zamjene brojeva iz službenog rješenja (samo VAST 2008) |
| `insajder_zapisi` | zapisi koje je insajder označio kao sumnjive (samo VAST 2018) |

Stupac `tezina` je broj kontakata između dvije osobe; u Montagni je to izvorna težina brida, a u VAST
skupovima je svaki zapis jedan kontakt.
