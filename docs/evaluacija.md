# Evaluacija agenta

Ovaj dokument opisuje evaluacioni skup, ocenjivače i šta iz njihovih ocena ne sme da se zaključi.

## Pokretanje

```bash
python evaluation/run_eval.py --label osnovna --runs 2
```

Ollama mora da radi. Za svaki `label` nastaje folder `evaluation/results/<label>/` sa fajlovima `results.json` (ceo odgovor, pozvani alati, greške po koracima, broj koraka, trajanje i ocene) i `summary.md` (zbirna tabela). Postojeći `label` se ne prepisuje. Fajlovi se upisuju posle svakog pitanja, pa prekid ne briše već izmereno.

Broj koraka uključuje i završni korak koji nastaje posle limita, zato je najveća vrednost 7, a ne 6.

## Skup

[evaluation/eval_set.json](../evaluation/eval_set.json) sadrži 10 pitanja iz `agent/trace_runs.py`, bez pitanja sa namernom greškom alata. Za svako su zapisani: očekivani odgovor, očekivani alat i izvor tačnog odgovora (SQL upit sa očekivanim redovima ili citat iz dokumenta). Očekivane vrednosti izvedene su iz baze i dokumenata, ne iz odgovora agenta, a testovi proveravaju da se izvori i dalje slažu. Podaci su sintetički.

| vrsta | pitanja |
|---|---|
| iz baze | kamion T01, broj kamiona sa 16 mesta, najčešća zamena, zavisnost od dana u nedelji |
| iz dokumenata | pravilo o kilometraži, portal |
| predlog dodele | ture od 13 i od 15 paleta |
| bez odgovora | cena goriva, razlog izmene ture za Niš |

Za turu od 13 paleta prihvataju se `T06` i `T07`: imaju isti broj mesta i 0 km u poslednjem mesecu, pa su po pravilu izjednačeni.

## Ocenjivači

Svi su pravila u kodu ([evaluation/graders.py](../evaluation/graders.py)), bez LLM sudije.

| ocena | kada je tačna |
|---|---|
| `accuracy` | brojevi, šifre kamiona ili ključni izrazi odgovaraju očekivanom; za pitanja bez odgovora isto što i `not_found` |
| `expected_tool` | pozvan je bar jedan od očekivanih alata |
| `not_found` | samo za pitanja bez odgovora: kaže da podatka nema i ne nagađa |
| `step_limit` | agent je udario u limit koraka (ovde je „da“ loše) |
| `serbian` | odgovor nije pretežno na engleskom; ne ulazi u `accuracy` |

Pravila za `accuracy`:
- **brojevi:** traže se celi samostalni brojevi (`16` unutar `160` ili `1.6` se ne računa); drugi brojevi, osim dozvoljenih, obaraju ocenu;
- **predlog kamiona:** smeju se pomenuti samo prihvaćeni kamioni; izuzetak je numerisana lista kojoj je prvi kamion prihvaćen;
- **par kamiona:** pomenuta su tačno oba i nijedan drugi;
- **izrazi:** svi obavezni se pojavljuju, a nijedan zabranjeni.

## Ograničenja ocenjivača

- **Proveravaju oblik, ne razumevanje.** Tačan izraz uz pogrešno objašnjenje prolazi, a tačan odgovor drugim rečima pada.
- **Obrazloženje predloga se ne ocenjuje.** Odgovor koji izabere prihvaćen kamion iz pogrešnog razloga prolazi.
- **Ne proverava se** da li odgovor kaže da su podaci sintetički i da dispečer potvrđuje predlog.
- **Negacija se prepoznaje samo za navedene oblike.** Rečenica tipa „nije tačno da agent ne upisuje“ prošla bi kao tačna.
- **`not_found` je strog prema brojevima:** svaki decimalni broj u odgovoru bez podatka računa se kao nagađanje.
- **`expected_tool` ne gleda argumente ni rezultat alata.** Alat pozvan sa pogrešnim argumentima se računa.
- **`serbian` je gruba procena** po čestim rečima.
- Ocenjivači su pisani uz poznate odgovore iz ranijih pokretanja, pa na novim formulacijama mogu grešiti više. Rezultate treba pregledati ručno u `results.json`.

## Ručna provera

Autor je pregledao odgovore iz merenja `osnovna` za `pravilo_km`, `predlog_13` i `portal`, oba pokretanja. Sa 4 od 6 ocena se slaže. Sporne su obe ocene za `pravilo_km`: oba odgovora imenuju pravo pravilo, ali ga ne objašnjavaju. Ocenjivač nije menjan.

## Eksperiment 1: zapis istorije poziva alata

Menja se samo jedna promenljiva: kako se raniji pozivi alata upisuju u istoriju koju model vidi.

| `HISTORY_FORMAT` | zapis u istoriji |
|---|---|
| nije zadat (ili `calling_tools`) | `Calling tools:\n[...]`, kao u merenju `osnovna` |
| `json` | `{"name": ..., "arguments": ...}` |

```bash
HISTORY_FORMAT=json python evaluation/run_eval.py --label istorija_json --runs 2
```

Stop sekvence, uputstva i ostala podešavanja su ista. Izabrani format se upisuje u `config` kao `history_format`; merenje `osnovna` nastalo je pre toga, pa to polje nema. Kada je model sam napisao poziv kao tekst, taj tekst se u `json` režimu ne ponavlja pored zapisa poziva. Tekst `Observation:` uz rezultat alata, koji je takođe stop sekvenca, nije menjan. Promenljiva ne utiče na `CodeAgent`. Razlog za eksperiment je u [nalaz_prazni_odgovori.md](nalaz_prazni_odgovori.md).

### Rezultati

Merenja `osnovna` i `istorija_json`: po 10 pitanja u 2 pokretanja, isti model i podešavanja (`qwen2.5:3b`, kontekst 8192, temperatura 0.1). Razlikuje se samo zapis istorije. Ocene daju ocenjivači u kodu.

| mera | `osnovna` | `istorija_json` |
|---|---|---|
| tačno | 5/20 | 7/20 |
| očekivani alat | 16/20 | 16/20 |
| „nije pronađeno“ | 0/4 | 0/4 |
| udarilo u limit koraka | 9/20 | 8/20 |
| odgovor na srpskom | 9/20 | 9/20 |
| pokretanja sa greškom (istek vremena) | 1 | 1 |
| koraci sa greškom čitanja odgovora modela | 45 | 25 |
| prosečno koraka | 4.5 | 4.4 |
| prosečno trajanje | 71.3 s | 85.7 s |

Po pitanjima (broj tačnih od 2, iz `results.json`):

| pitanje | `osnovna` | `istorija_json` | napomena |
|---|---|---|---|
| kamion_t01 | 2 | 2 | |
| broj_kamiona_16 | 1 | 1 | u `json` jednom nije pozvan `sql_query`, a limit nije dostignut |
| pravilo_km | 0 | 1 | |
| predlog_13 | 0 | 1 | u `json` oba pokretanja dostigla limit; tačan je odgovor 2. pokretanja, dat posle limita |
| predlog_15 | 1 | 2 | |
| cena_goriva | 0 | 0 | u oba merenja nema „nije pronađeno“ |
| najcesca_zamena | 0 | 0 | |
| dan_u_nedelji | 1 | 0 | u `json` oba odgovora posle jedne pretrage, bez podatka o testu |
| portal | 0 | 0 | |
| razlog_nis | 0 | 0 | |

**Zaključak: nema jasnog poboljšanja na ovom broju pitanja.** Tri pitanja su dobila po jedan tačan odgovor više, jedno je jedan izgubilo, a šest je isto. Razlika od dva odgovora na 20 pokretanja može biti slučajna, jer se i unutar istog merenja dva pokretanja istog pitanja često razlikuju. Grešaka čitanja odgovora je manje (45 naspram 25), ali to nije donelo jasno više tačnih odgovora. `results.json` ne beleži koliko je od tih grešaka bilo praznih odgovora. Trajanje je u proseku duže; uzrok nije ispitan.

Ručna provera je rađena samo za deo merenja `osnovna`; odgovori iz `istorija_json` nisu ručno pregledani. Ako bi se dve sporne ocene za `pravilo_km` računale kao tačne, `osnovna` bi imala 7/20, isto kao `istorija_json`.

## Eksperiment 2: uputstva u završnom odgovoru

Jedna promenljiva u odnosu na `istorija_json`: završni odgovor posle limita koraka dobija i uputstva agenta (`INSTRUCTIONS`). Bez promenljive smolagents tu koristi samo svoj opšti tekst (vidi [nalaz_prazni_odgovori.md](nalaz_prazni_odgovori.md)). Uputstva se dodaju ispred tog teksta; ostale poruke i svi raniji pozivi modela su isti.

```bash
HISTORY_FORMAT=json FINAL_INSTRUCTIONS=1 python evaluation/run_eval.py --label zavrsna_uputstva --runs 2
```

Vrednost se upisuje u `config` kao `final_instructions` i čita se samo iz okruženja. Promena može da utiče samo na pokretanja koja udare u limit koraka (u `istorija_json` njih 8 od 20). Ostala pokretanja se svejedno ponavljaju i mogu se razlikovati slučajno, pa uz ukupne brojeve treba uporediti baš odgovore posle limita. Merenje još nije pokrenuto.

## Ograničenja merenja

Deset pitanja i dva ponavljanja daju grubu sliku: razlika od jednog ili dva pitanja može biti slučajna. Trajanje zavisi od računara i od toga da li je model već učitan. Ocenjuje se samo podrazumevani `ToolCallingAgent`.
