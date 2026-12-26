# Izbor tipa agenta: ToolCallingAgent

## Odluka

Za osnovnu verziju koristi se `ToolCallingAgent`. Razlozi su bezbednost i bolji rezultat na probnim pitanjima.

## Šta je poređeno

`ToolCallingAgent` i `CodeAgent` (biblioteka smolagents), sa lokalnim modelom `qwen2.5:3b`, istih šest alata i istih 10 pitanja. Sirovi rezultati su u [evaluation/compare_agents.md](../evaluation/compare_agents.md). Podaci su sintetički.

Podrazumevana podešavanja agenta su od tada promenjena (vidi [evaluacija.md](evaluacija.md)), pa se poređenje ponavlja ovako:

```bash
LLM_MODEL=qwen2.5:3b LLM_REASONING_EFFORT=off HISTORY_FORMAT=calling_tools FINAL_INSTRUCTIONS=0 python agent/compare_agents.py
```

## Rezultati

Ocene je predložio AI asistent, poredeći odgovore sa bazom i dokumentima.

| pitanje | ToolCallingAgent | CodeAgent |
|---|---|---|
| Paletna mesta i nosivost kamiona T01 | tačno | tačno |
| Broj kamiona sa 16 paletnih mesta | tačno | netačno |
| Najčešća zamena kamiona | netačno | netačno |
| Da li udeo izmena zavisi od dana u nedelji | netačno | netačno |
| Pravilo o kilometraži | delimično | netačno |
| Šta agent ne radi sa portalom | netačno | netačno |
| Predlog za 13 paleta, 8000 kg | delimično | tačno |
| Predlog za 15 paleta, 11500 kg | tačno | tačno |
| Cena goriva (odgovor ne postoji) | tačno | neprovereno |
| Razlog izmene jedne ture (odgovor ne postoji) | tačno | netačno |
| **Ukupno tačnih** | **5 od 10** (i 2 delimično) | **3 od 10** |

| mera | ToolCallingAgent | CodeAgent |
|---|---|---|
| ukupno trajanje | 847 s | 1228 s |
| prosečno trajanje po pitanju | 85 s | 123 s |
| medijana trajanja | 70 s | 126 s |
| prosečan broj koraka | 4.8 | 5.5 |
| pitanja koja su došla do ograničenja koraka (7) | 5 | 4 |

„Delimično“ znači da je agent dao samo deo odgovora: šifru kamiona (T06) bez razloga i napomene o potvrdi, odnosno samo ime pravila, na engleskom, bez objašnjenja.

## Obrazloženje

1. **Bezbednost.** `CodeAgent` izvršava Python kod koji je napisao model. Ulaz agenta uključuje tekst dokumenata, a kasnije i podatke iz mejlova, pa bi ubačeno uputstvo moglo da utiče na kod koji se izvršava. Ograničenje importa smanjuje rizik, ali ga ne uklanja: osnovni moduli biblioteke (npr. `math`, `re`, `datetime`) ostaju dozvoljeni. `ToolCallingAgent` može samo da pozove neki od ponuđenih alata sa argumentima.
2. **Tačnost na ovom uzorku.** Više tačnih odgovora. Na pitanju o razlogu izmene ture, na koje odgovor ne postoji, `CodeAgent` je kao razlog naveo tekst poruke o grešci; njegov odgovor o ceni goriva nije ocenjen, jer je vidljiv samo početak.
3. **Trajanje.** Kraće u proseku, što je važno jer model radi lokalno.

## Šta rezultati ne pokazuju

Nijedan tip nije dovoljno dobar za upotrebu. `ToolCallingAgent` je pogrešio na tri pitanja na koja podaci postoje, u pola slučajeva je potrošio sve korake i često odgovara na engleskom iako uputstva traže srpski. Ovo je polazna osnova za eksperimente.

## Ograničenja poređenja

- Poređenje je mereno pre nego što je otkriven problem sa stop sekvencama, zbog kog model ponekad vraća prazan odgovor ([nalaz_prazni_odgovori.md](nalaz_prazni_odgovori.md)). Ocene nisu menjane.
- Deset pitanja i po jedno pokretanje: razlike mogu biti slučajne, a ponovljivost nije merena.
- Ocene tačnosti je predložio AI asistent pri pisanju ovog dokumenta, bez unapred zapisanog kriterijuma; nisu nezavisno proverene.
- Odgovori u tabeli su skraćeni na 160 znakova, pa se ocena zasniva samo na vidljivom delu.
- Jedan model i jedna konfiguracija (najviše 6 koraka, planiranje na svaka 3, temperatura 0.1). Drugi model može dati drugačiji odnos.
- Kontekst modela bio je 8192 tokena (provereno komandom ollama ps); vrednost nije zapisana u samoj tabeli.
- Trajanje zavisi od računara i od toga da li je model već bio učitan.
