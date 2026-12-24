---
title: "Ograničenja dataseta"
topic: ogranicenja
source: "docs/sema_i_pitanja.md; phase1/output/synthetic_models.md; phase1/output/synthetic_quality_eda_report.md"
---

# Ograničenja dataseta

Pre nego što se bilo koji rezultat protumači, treba znati šta podaci ne mogu da kažu.

## Podaci su sintetički

Trenutni skup je napravljen generatorom. Pravila dodele i veze koje modeli pronalaze ugrađeni su u njega. Zato nijedan broj ne opisuje stvarne ture. Na sintetičkim podacima skup ima 9249 tura kroz 730 dana, a izmenjeno je 20.56% tura.

## Jedan dispečer

Pravila i navike potiču od jednog dispečera jednog prevoznika. Zaključci se ne mogu prenositi na druge dispečere ili firme.

## Razlozi izmena nisu zabeleženi

Vidi se da je kamion promenjen, ali ne i zašto. Kvar, odsustvo vozača ili dogovor telefonom ne razlikuju se od izmene po pravilu. Svako objašnjenje pojedinačne izmene bilo bi nagađanje.

## Kilometri iz očišćenih tura

Mesečna kilometraža sabira samo ture koje su prošle čišćenje i računa se iz distance ture. Ture izbačene zbog grešaka nisu uračunate, pa zbir nije isto što i stanje na kilometar satu.

## Talasi tura

Ture stižu u više talasa, a neki atributi pretpostavljaju da su sve ture dana poznate pre podele. Ako se deli posle svakog talasa, rezultati mogu biti slabiji. Vreme pristizanja po talasima još nije provereno na stvarnim podacima.

## Ostalo

Test obuhvata kratak period i nema intervala poverenja. Portal čuva samo trenutno stanje, pa starija istorija zavisi od sveski i mejlova. Povezanost koju model nađe nije dokaz uzroka.
