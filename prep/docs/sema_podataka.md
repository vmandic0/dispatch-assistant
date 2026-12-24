---
title: "Šema podataka o turama"
topic: podaci
source: "docs/sema_i_pitanja.md"
---

# Šema podataka o turama

Ovaj dokument objašnjava šta predstavlja jedan red podataka, koji atributi opisuju turu i koje se promenljive predviđaju.

## Jedinica posmatranja

Jedan red je jedna tura, to jest jedan shipment.

## Prediktori

Ovo su podaci poznati u trenutku dodele: broj shipment-a, datum utovara, dan u nedelji, mesec, grad odredišta, distanca u kilometrima, broj istovarnih mesta, težina u kilogramima, broj paleta, oznaka za mešane palete, tip utovara, tip transporta, tip prikolice, planirani polazak, procenjeno trajanje, talas prijema i oznaka duple ture.

## Ciljne promenljive

- `client_truck`: kamion koji je dodelio naručilac.
- `final_truck`: konačni kamion, posle dispečera.
- `changed`: tačno kada se ta dva kamiona razlikuju.

## Ishodi koji nisu prediktori

Prijava, polazak, kašnjenja, kompletirana isporuka i vremena prihvatanja i komuniciranja pune se tek posle dodele. Ako bi ušli u model, informacija iz budućnosti bi curila u predviđanje.

## Šifarnici

Kamion ima šifru, tip (FLAT1, FLAT2 ili FLAT3), broj paletnih mesta, nosivost, vozača i oznaku da li je aktivan. Vozač ima šifru, grad stanovanja i oznaku da li sme da ostane kod kuće.

## Izvedeni atributi

Iz osnovnih polja računaju se opterećenost dana, prethodna tura istog kamiona, iskorišćenost nosivosti i paletnih mesta, preklapanje sa drugim turama i kilometraža od početka meseca. Smeju da koriste samo dodelu naručioca i konačne dodele prethodnih dana.

## Otvoreno

Nije potvrđeno da li mejl sadrži kamion i broj shipment-a, niti šta tačno znače neka polja portala.
