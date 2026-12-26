# Nalaz: prazni odgovori modela zbog stop sekvence „Calling tools:“

## Simptom

U koracima `ToolCallingAgent`-a model ponekad vrati `content=""`, bez poziva alata, sa 3 tokena i `finish_reason="stop"`. smolagents zatim prijavi „The model output does not contain any JSON blob“ i korak je izgubljen.

## Uzrok

U instaliranom paketu smolagents 1.26.1:
- svaki korak šalje stop sekvence `["Observation:", "Calling tools:"]` (`smolagents/agents.py`);
- raniji pozivi alata ulaze u istoriju kao asistentska poruka `Calling tools:\n[...]` (`smolagents/memory.py`).

Model prepiše format koji vidi u istoriji, počne odgovor sa `Calling tools:` i stop sekvenca ga preseče pre prvog vidljivog znaka.

## Merenje

Skripta [agent/diagnose_empty.py](../agent/diagnose_empty.py) uhvatila je prvi prazan odgovor na pitanje „Koliko košta litar goriva?“ i isti zahtev (2928 tokena na ulazu, 12 poruka) poslala ponovo po 3 puta. Model `qwen2.5:3b`, Ollama 0.40.13, kontekst 8192, temperatura 0.1.

Podrazumevana podešavanja agenta su od tada promenjena, pa se za ponavljanje zadaju stara:

```bash
LLM_MODEL=qwen2.5:3b LLM_REASONING_EFFORT=off HISTORY_FORMAT=calling_tools FINAL_INSTRUCTIONS=0 python agent/diagnose_empty.py
```

| zahtev | praznih | tokena u odgovoru | sadržaj |
|---|---|---|---|
| sa stop sekvencama | 3 od 3 | 3 | prazan |
| bez stop sekvenci | 0 od 3 | 48 | `Calling tools:` i poziv alata `search_docs` |

## Uklanjanje stop sekvence nije dovoljno

Tekst koji model daje bez stop sekvenci smolagents ne ume da pročita kao poziv alata: to je Python zapis sa jednostrukim navodnicima, a ne JSON, i ne stiže kao `tool_calls`. Popravka bi morala da promeni i način na koji se istorija prikazuje modelu. Nijedna popravka nije primenjena; merenja su polazna, sa ovom greškom.

## Šta nije provereno

- Uhvaćen je samo jedan prazan odgovor, na jedno pitanje; ponovljena slanja istog zahteva nisu nezavisni primeri.
- Koliki deo svih neuspelih koraka potiče od ovog uzroka.
- Drugi model, druga temperatura i `CodeAgent`.
- Da li bi promena formata istorije otklonila problem.
- U istom pokretanju dva koraka su vratila običan tekst bez poziva alata, što ovaj nalaz ne objašnjava. Zahtev šalje `tool_choice="required"`, ali poziv alata nije dobijen.
- U prvom pokretanju dijagnostike jedan poziv modela nije završio za 300 s. To se nije ponovilo i uzrok nije poznat.

## Povezan nalaz: završni odgovor posle limita koraka nema naša uputstva

Kada agent potroši sve korake, smolagents pravi završni odgovor metodom `provide_final_answer`. Ona izostavlja sistemski prompt agenta i stavlja opšti tekst biblioteke („An agent tried to answer a user query but it got stuck…“), pa istoriju i pitanje šalje modelu. Naša uputstva (samo iz alata, „nije pronađeno“, srpski jezik, sintetički podaci) tu ne postoje.

U [evaluation/trace_runs.txt](../evaluation/trace_runs.txt) limit je dostignut u 7 od 11 pitanja. Na pitanje o ceni goriva završni odgovor je tada naveo procenu cene u evrima. To se slaže sa opisanim uzrokom, ali nije posebno provereno da bi uz uputstva odgovor bio drugačiji.

Ovo je utvrđeno čitanjem koda paketa (`smolagents/agents.py` i `prompts/toolcalling_agent.yaml`). Ponašanje nije menjano.
