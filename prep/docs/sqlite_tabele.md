---
title: "SQLite tabele i na šta koja odgovara"
topic: podaci
source: "docs/sqlite_sema.md"
---

# SQLite tabele i na šta koja odgovara

Baza agenta sadrži samo agregate i šifarnik kamiona. Ovaj dokument pomaže da se za pitanje izabere prava tabela. Ako je skup sintetički, brojevi se ne odnose na stvarne ture.

## Tabele

| tabela | odgovara na pitanje |
|---|---|
| `tours_daily` | Koliko je tura bilo nekog dana i koliko ih je izmenjeno? |
| `change_by_period` | Kakav je udeo izmena po mesecu ili po danu u nedelji? |
| `truck_swaps` | Koji kamion se najčešće menja kojim? |
| `route_stability` | Koji kamion najčešće vozi do nekog grada i koliko često? |
| `truck_load` | Koliko je tura i kilometara imao kamion u nekom mesecu? |
| `truck_km_month` | Koji je kamion ispod ili iznad proseka flote po kilometrima? |
| `trucks` | Koji tip, koliko paletnih mesta i koju nosivost ima kamion? |
| `model_metrics` | Koliko su dobri modeli i pravila za poređenje? |
| `statistical_tests` | Kakvi su rezultati hipoteza? |

## Važne napomene

- U `change_by_period` uvek treba filtrirati kolonu `period_type` (mesec ili dan u nedelji). Dan 0 je ponedeljak.
- Udeli su brojevi od 0 do 1.
- U `model_metrics` za ocenu modela gleda se deo za test, a model se bira po validaciji.
- Kolona `client_pallet_overflow_share` govori koliko je dodela naručioca tom kamionu bilo preveliko po paletama.

## Šta se iz baze ne može saznati

Nema pojedinačnih tura, vozača, adresa, mesta stanovanja, razloga izmena, cena ni vremenskih uslova. Za takva pitanja odgovor je da podatak nije pronađen.
