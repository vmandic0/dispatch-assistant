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

## Ograničenja merenja

Deset pitanja i dva ponavljanja daju grubu sliku: razlika od jednog ili dva pitanja može biti slučajna. Trajanje zavisi od računara i od toga da li je model već učitan. Ocenjuje se samo podrazumevani `ToolCallingAgent`.
