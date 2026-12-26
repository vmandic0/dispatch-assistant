# Asistent za raspodelu tura

Projektni rad za predmete *Big data infrastruktura i servisi* i *Analiza podataka u elektronskom poslovanju* (FON).

Sistem pomaže dispečeru prevoznika da dodeli kamione turama koje šalje naručilac. Naručilac unapred popuni kamion i vozača, dispečer ih prepravlja, a sistem treba da:
1. analizira istoriju (šta se menja i zašto),
2. predloži raspored kamiona za nove ture,
3. omogući razgovor sa agentom koji odgovara iz agregiranih tabela i dokumenata.

Dispečer uvek potvrđuje predlog pre nego što se išta unese u portal. Agent nikada ne piše u portal.

> Stanje projekta: **u izradi**. Pravi podaci su u prikupljanju; do tada se razvoj radi na sintetičkim podacima (`scripts/generate_synthetic.py`).

## Struktura repozitorijuma

| Folder | Sadržaj |
|---|---|
| `phase1/` | sveske i skripte: kvalitet podataka, EDA, Spark analiza, SparkML |
| `pipelines/` | Spark pipeline-ovi kao funkcije u Python modulima |
| `prep/` | mala SQLite baza, tekstualni dokumenti za RAG, skripta za indeksiranje i pretraga (agent radi nad njima) |
| `agent/` | alati i Gradio aplikacija |
| `evaluation/` | evaluacioni skup i skripte za eksperimente |
| `images/` | grafikoni i snimci ekrana za dokumentaciju |
| `scripts/` | pomoćne skripte (generator sintetičkih podataka, anonimizacija) |
| `docs/` | šema podataka, istraživačka pitanja, beleške |
| `data/` | lokalni podaci (**nije u repozitorijumu**, vidi ispod) |

## Podaci

Pravi podaci pripadaju privatnoj firmi i sadrže lične i poslovne podatke, pa se **ne postavljaju u repozitorijum**. Izvori:
- izvoz sa portala naručioca (Excel `Executions`), snima se više puta dnevno (pre i posle izmena),
- digitalizovane sveske dispečera (stariji period),
- mejlovi sa originalnom podelom.

Sve se pre obrade anonimizuje (`scripts/anonymize_executions.py`): imena vozača i tablice se menjaju šiframa, adrese i korisnička imena se brišu. Fajl `mapping_private.json` (veza šifra ↔ stvarna vrednost) ostaje u privatnom folderu van repozitorijuma.

Smeštanje:
- **Van repozitorijuma** (`PRIVATE_DATA_DIR` u `.env`, podrazumevano `~/tura-podaci/`): sirovi izvozi (`raw/`), fotografije svezaka, mejlovi i `mapping_private.json`.
- **U repozitorijumu, ali u `.gitignore`** (`data/`): anonimizovani snimci (`data/snapshots/`) i sintetički podaci (`data/synthetic/`).

Razlog: `.gitignore` štiti samo od slučajnog dodavanja, a kad osetljiv fajl jednom uđe u istoriju javnog repozitorijuma, brisanje ga ne uklanja iz prethodnih commit-ova.

## Instalacija (macOS, Apple Silicon)

Testirano sa ciljem: MacBook Air M1, 8 GB RAM-a. Zato su izbori skromni (vidi „Ograničenja hardvera“).

```bash
# 1) Java za Spark (Spark 4 traži Java 17 ili 21)
brew install openjdk@17

# 2) Python okruženje (preporučeno 3.11 ili 3.12)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3) Ollama i modeli (https://ollama.com)
ollama pull qwen3.5:4b          # lokalni model za agenta (oko 4,8 GB u memoriji)
ollama pull bge-m3              # embedding model za RAG

# 4) Lokalna podešavanja i privatni folder (van repozitorijuma)
cp .env.example .env
mkdir -p ~/tura-podaci/raw
```

## Redosled pokretanja

1. Sintetički podaci (dok nema pravih): `python scripts/generate_synthetic.py --days 730`
2. Anonimizacija pravog izvoza: `python scripts/anonymize_executions.py ~/tura-podaci/raw/executions_YYYY-MM-DD_HHMM.xlsx`
3. Faza 1 (Spark analiza i SparkML): sveske u `phase1/`
4. Priprema za agenta (SQLite baza i dokumenta): skripte u `prep/`
5. Indeksiranje RAG-a (jednom, unapred i posle izmene dokumenata): `python prep/build_index.py`
6. Phoenix telemetrija (opciono, u posebnom terminalu): `phoenix serve`, interfejs na http://localhost:6006
   - tragovi za više pitanja u dve sesije: `python agent/trace_runs.py`
7. Agent (Ollama mora da radi; Gradio aplikacija još ne postoji):
   - jedno pitanje: `python agent/agent.py "Koliko paletnih mesta ima kamion T01?"` (`--type code` za CodeAgent)
   - poređenje tipova agenta: `python agent/compare_agents.py`
   - preporučen kontekst modela je bar 8192 tokena: `OLLAMA_CONTEXT_LENGTH=8192 ollama serve`
   - podrazumevano: model `qwen3.5:4b`, `LLM_REASONING_EFFORT=none`, `HISTORY_FORMAT=json`, `FINAL_INSTRUCTIONS=1`; vrednosti iz okruženja i iz `.env` imaju prednost nad podrazumevanim (stare vrednosti su u [docs/evaluacija.md](docs/evaluacija.md))
8. Evaluacija: skripte u `evaluation/`

(Koraci 3-8 se popunjavaju kako se razvijaju.)

## Ograničenja hardvera (8 GB RAM)

- Spark se pokreće lokalno (`local[2]`) sa ograničenom memorijom drajvera (npr. 2 GB); ostale aplikacije zatvoriti.
- Za lokalni jezički model koriste se mali modeli (3-4B parametara); uz `qwen3.5:4b` zatvoriti ostale programe. Treba ih uporediti na zadatku pre izbora tipa agenta (`CodeAgent` ili `ToolCallingAgent`); izbor se obrazlaže u dokumentaciji.
- Vizuelni modeli za prepis rukopisa su preteški za lokalno pokretanje; za prepis sveski se koristi spoljni alat na zamaskiranim slikama.

## Upotreba generativne veštačke inteligencije

Generativna VI je korišćena tokom izrade (pomoć pri planiranju i kodu) i evaluirana kao predmet rada. Beleške se vode u `docs/` u skladu sa fakultetskim smernicama.
