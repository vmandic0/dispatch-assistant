# Evaluacija agenta

Ovaj dokument opisuje evaluacioni skup, ocenjivače i šta iz njihovih ocena ne sme da se zaključi.

## Pokretanje

```bash
python evaluation/run_eval.py --label <naziv> --runs 2
```

Ollama mora da radi. Za svaki `label` nastaje folder `evaluation/results/<label>/` sa fajlovima `results.json` (ceo odgovor, pozvani alati, greške po koracima, broj koraka, trajanje i ocene) i `summary.md` (zbirna tabela). Postojeći `label` se ne prepisuje. Fajlovi se upisuju posle svakog pitanja, pa prekid ne briše već izmereno.

Broj koraka uključuje i završni korak koji nastaje posle limita, zato je najveća vrednost 7, a ne 6.

## Podešavanja

| promenljiva | podrazumevano | ranija vrednost | odakle se čita |
|---|---|---|---|
| `LLM_MODEL` | `qwen3.5:4b` | `qwen2.5:3b` | okruženje, pa `.env` |
| `LLM_REASONING_EFFORT` | `none` | `off` (parametar se ne šalje) | okruženje, pa `.env` |
| `HISTORY_FORMAT` | `json` | `calling_tools` | okruženje, pa `.env` |
| `FINAL_INSTRUCTIONS` | `1` | `0` | okruženje, pa `.env` |

Podrazumevane vrednosti su konfiguracija merenja `model_qwen35` (eksperiment 3). Prazna vrednost znači podrazumevanu. Komande uz merenja ispod zadaju sve četiri promenljive, pa ne zavise od podrazumevanih vrednosti ni od `.env`. Sva merenja su rađena uz kontekst 8192, koji se zadaje Ollama serveru, ne agentu. Postojeći `label` se ne prepisuje, pa za ponavljanje treba zadati drugi naziv.

Merenje `osnovna`:

```bash
LLM_MODEL=qwen2.5:3b LLM_REASONING_EFFORT=off HISTORY_FORMAT=calling_tools FINAL_INSTRUCTIONS=0 python evaluation/run_eval.py --label osnovna --runs 2
```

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

Autor je pregledao i 10 odgovora datih posle limita koraka u merenju `zavrsna_uputstva`: sa 9 ocena se slaže. Sporna je `razlog_nis`, 1. pokretanje: ocenjena je kao tačna, a odgovor pominje 14. avgust umesto 14. marta. Ocenjivač za pitanja bez odgovora ne proverava datum: brojčane datume izbacuje pre provere, a datum sa imenom meseca ni sa čim ne poredi. Ako se ovaj odgovor računa kao netačan, merenje ima 10/20 tačnih i „nije pronađeno“ 2/4. Ocenjivač nije menjan.

U merenju `model_qwen35` sporna je `najcesca_zamena`, 2. pokretanje: ocenjena je kao netačna, a tačan par je naveden prvi, ali je dodat još jedan. Ako se ovaj odgovor računa kao tačan, merenje ima 15/20 tačnih. Ocenjivač nije menjan.

## Eksperiment 1: zapis istorije poziva alata

Menja se samo jedna promenljiva: kako se raniji pozivi alata upisuju u istoriju koju model vidi.

| `HISTORY_FORMAT` | zapis u istoriji |
|---|---|
| `calling_tools` | `Calling tools:\n[...]`, kao u merenju `osnovna` |
| `json` (sada podrazumevano) | `{"name": ..., "arguments": ...}` |

```bash
LLM_MODEL=qwen2.5:3b LLM_REASONING_EFFORT=off HISTORY_FORMAT=json FINAL_INSTRUCTIONS=0 python evaluation/run_eval.py --label istorija_json --runs 2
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
LLM_MODEL=qwen2.5:3b LLM_REASONING_EFFORT=off HISTORY_FORMAT=json FINAL_INSTRUCTIONS=1 python evaluation/run_eval.py --label zavrsna_uputstva --runs 2
```

Vrednost se upisuje u `config` kao `final_instructions` i čita se iz okruženja (u koje se učitava i `.env`). Promena može da utiče samo na pokretanja koja udare u limit koraka (u `istorija_json` njih 8 od 20). Ostala pokretanja se svejedno ponavljaju i mogu se razlikovati slučajno, pa uz ukupne brojeve treba uporediti baš odgovore posle limita. 
### Rezultati

Merenja `istorija_json` i `zavrsna_uputstva`: po 10 pitanja u 2 pokretanja, isti model i podešavanja. Razlikuju se samo uputstva u završnom odgovoru. Ocene daju ocenjivači u kodu.

| mera | `istorija_json` | `zavrsna_uputstva` |
|---|---|---|
| tačno | 7/20 | 11/20 |
| očekivani alat | 16/20 | 18/20 |
| „nije pronađeno“ | 0/4 | 3/4 |
| udarilo u limit koraka | 8/20 | 10/20 |
| tačno među odgovorima posle limita | 1/8 | 4/10 |
| tačno među ostalim odgovorima | 6/12 | 7/10 |
| odgovor na srpskom | 9/20 | 14/20 |
| na srpskom među odgovorima posle limita | 0/8 | 6/10 |
| pokretanja sa greškom (istek vremena) | 1 | 1 |
| koraci sa greškom čitanja odgovora modela | 25 | 34 |
| prosečno koraka | 4.4 | 5.0 |
| prosečno trajanje | 85.7 s | 94.5 s |

Po pitanjima (broj tačnih od 2, iz `results.json`):

| pitanje | `istorija_json` | `zavrsna_uputstva` | napomena |
|---|---|---|---|
| kamion_t01 | 2 | 2 | |
| broj_kamiona_16 | 1 | 2 | nijedno pokretanje nije udarilo u limit |
| pravilo_km | 1 | 2 | nijedno pokretanje nije udarilo u limit |
| predlog_13 | 1 | 1 | 2. pokretanje: „No feasible trucks found“, bez limita |
| predlog_15 | 2 | 1 | 2. pokretanje: „Nije pronađeno“ posle limita |
| cena_goriva | 0 | 2 | oba posle limita |
| najcesca_zamena | 0 | 0 | 1. pokretanje: „Nije pronađeno“ posle limita |
| dan_u_nedelji | 0 | 0 | |
| portal | 0 | 0 | u oba merenja po jedan istek vremena |
| razlog_nis | 0 | 1 | tačna ocena 1. pokretanja je sporna (vidi „Ručna provera“) |

**Zaključak**

- Efekat se vidi na odgovorima posle limita koraka: tačnih je 1 od 8 pre i 4 od 10 posle, a „nije pronađeno“ 0/4 pre i 3/4 posle. Na srpskom je među njima 0 od 8 pre i 6 od 10 posle.
- Ostale razlike mogu biti slučajne (2 pokretanja po pitanju).
- Loša strana: `predlog_15` (2. pokretanje) i `najcesca_zamena` (1. pokretanje) odgovorili su „Nije pronađeno“ iako podatak postoji.
- Agent i dalje često udara u limit koraka (10 od 20); popravljen je samo završni odgovor.

## Podešavanje `LLM_REASONING_EFFORT`

Promenljiva okruženja za modele koji „razmišljaju“. Agent je šalje kao `reasoning_effort` u svakom pozivu modela; podrazumevano je `none`. Sa `LLM_REASONING_EFFORT=off` parametar se ne šalje, kao u merenjima pre eksperimenta 3. Upisuje se u `config` kao `reasoning_effort` (`null` kad se ne šalje).

## Eksperiment 3: drugi model

U odnosu na `zavrsna_uputstva` menja se model: `qwen2.5:3b` u `qwen3.5:4b`. Uz to je zadato `LLM_REASONING_EFFORT=none`, jer novi model inače „razmišlja“.

```bash
LLM_MODEL=qwen3.5:4b LLM_REASONING_EFFORT=none HISTORY_FORMAT=json FINAL_INSTRUCTIONS=1 python evaluation/run_eval.py --label model_qwen35 --runs 2
```

### Rezultati

Merenja `zavrsna_uputstva` i `model_qwen35`: po 10 pitanja u 2 pokretanja, ista podešavanja (kontekst 8192, temperatura 0.1, `history_format` `json`, uputstva u završnom odgovoru). Razlikuju se model i `reasoning_effort`. Ocene daju ocenjivači u kodu.

| mera | `zavrsna_uputstva` | `model_qwen35` |
|---|---|---|
| tačno | 11/20 | 14/20 |
| očekivani alat | 18/20 | 20/20 |
| „nije pronađeno“ | 3/4 | 4/4 |
| udarilo u limit koraka | 10/20 | 4/20 |
| tačno među odgovorima posle limita | 4/10 | 2/4 |
| tačno među ostalim odgovorima | 7/10 | 12/16 |
| odgovor na srpskom | 14/20 | 20/20 |
| na srpskom među odgovorima posle limita | 6/10 | 4/4 |
| pokretanja sa greškom (istek vremena) | 1 | 0 |
| koraci sa greškom čitanja odgovora modela | 34 | 10 |
| prosečno koraka | 5.0 | 5.0 |
| prosečno trajanje | 94.5 s | 166.6 s |

Po pitanjima (broj tačnih od 2, iz `results.json`):

| pitanje | `zavrsna_uputstva` | `model_qwen35` | napomena |
|---|---|---|---|
| kamion_t01 | 2 | 2 | |
| broj_kamiona_16 | 2 | 2 | |
| pravilo_km | 2 | 2 | |
| predlog_13 | 1 | 2 | |
| predlog_15 | 1 | 1 | 2. pokretanje: ne predlaže kamion, posle limita |
| cena_goriva | 2 | 2 | |
| najcesca_zamena | 0 | 1 | netačna ocena 2. pokretanja je sporna (vidi „Ručna provera“) |
| dan_u_nedelji | 0 | 0 | oba odgovora u `model_qwen35` tvrde da zavisi |
| portal | 0 | 0 | oba pokretanja: „nije pronađeno“ |
| razlog_nis | 1 | 2 | |

**Zaključak**

- Tačnih je 14 od 20 umesto 11. Tri pitanja su dobila po jedan tačan odgovor više, a nijedno nije izgubilo; uz 2 pokretanja po pitanju deo te razlike može biti slučajan.
- Izraženije su razlike u ponašanju: u limit koraka udara 4 od 20 pokretanja umesto 10, grešaka čitanja odgovora ima 10 umesto 34, a svih 20 odgovora je na srpskom.
- Cena je trajanje, skoro dvostruko duže: 166.6 s umesto 94.5 s po pitanju u proseku.
- `dan_u_nedelji` i `portal` nisu tačni ni sa jednim modelom.

## Ograničenja merenja

Deset pitanja i dva ponavljanja daju grubu sliku: razlika od jednog ili dva pitanja može biti slučajna. Trajanje zavisi od računara i od toga da li je model već učitan. Ocenjuje se samo podrazumevani `ToolCallingAgent`.
