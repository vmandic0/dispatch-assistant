---
title: "Čišćenje i kontrola kvaliteta"
topic: podaci
source: "pipelines/cleaning.py; phase1/output/synthetic_quality_eda_report.md; phase1/output/synthetic_dirty_quality_eda_report.md"
---

# Čišćenje i kontrola kvaliteta

Pre analiza i modela ture prolaze kroz proveru kvaliteta i čišćenje. Pravila su definisana na jednom mestu i koriste ih i izveštaj o kvalitetu i ostali koraci.

## Šta se uklanja

- potpuno duplirani redovi,
- redovi bez težine ili bez grada odredišta,
- distanca, težina, broj paleta ili procenjeno trajanje koji nisu veći od nule,
- planirani polazak van opsega od 0 do 24 časa,
- težina po paleti manja od 100 kg ili veća od 1500 kg.

Pravila se primenjuju redom, pa se red koji krši više pravila broji samo kod prvog. Uklonjeni redovi se ne čuvaju, samo se broje. Ekstremne vrednosti po metodi interkvartilnog raspona ne brišu se, već su samo kandidati za proveru.

## Provera na čistom skupu

Na sintetičkim podacima osnovni skup ima 9249 redova i 19 kolona, bez nedostajućih vrednosti i bez duplikata. Konstantna je kolona koja označava da su podaci sintetički.

## Provera na namerno pokvarenom skupu

Da bi se proverilo da čišćenje hvata greške, generator ume da ih namerno ubaci. Na sintetičkim podacima pronađeno je tačno onoliko grešaka koliko je ubačeno:

- nedostaje grad odredišta: 92 reda (0.99%),
- nedostaje težina: 185 redova (1.99%),
- duplikati: 30,
- distanca koja nije veća od nule: 5,
- polazak van opsega: 5,
- težina po paleti van opsega: 10.

## Posledica za kilometre

Ture uklonjene čišćenjem ne ulaze ni u zbir kilometara po kamionu, pa mesečna kilometraža može biti manja od stvarno pređene.
