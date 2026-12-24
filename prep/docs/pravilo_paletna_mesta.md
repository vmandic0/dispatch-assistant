---
title: "Pravilo dodele: paletna mesta"
topic: pravila_dodele
source: "dispečer, razgovor; docs/sema_i_pitanja.md; phase1/output/synthetic_models.md"
---

# Pravilo dodele: paletna mesta

Ovo je pravilo koje je dispečer naveo. Paletna mesta su glavno ograničenje pri dodeli ture kamionu i proveravaju se pre svega ostalog.

## Pravilo

Svaki kamion ima tip, a tip određuje broj paletnih mesta:

| tip kamiona | paletna mesta |
|---|---|
| FLAT1 | 12 |
| FLAT2 | 14 |
| FLAT3 | 16 |

Tura ne može na kamion koji ima manje paletnih mesta nego što tura ima paleta. Za ovo pravilo nema tolerancije: ako palete ne staju, kamion nije kandidat za tu turu.

## Šta to znači pri dodeli

Kada naručilac unapred dodeli turu kamionu na koji palete ne staju, dispečer tu dodelu menja. Pri predlaganju zamene prvo se odbacuju svi kamioni sa premalo mesta, a tek onda se preostali rangiraju po drugim kriterijumima.

Izvedeni atribut koji opisuje ovo pravilo je popunjenost paletnih mesta (`pallet_ratio`), a prekoračenje označava atribut `pallet_overflow`.

## Kako se vidi u rezultatima

Sledeći brojevi važe samo na sintetičkim podacima, u kojima generator uvek menja turu koja ne staje po paletama. Udeo izmena je 100.0% kada palete ne staju (n = 125), a 19.5% kada staju (n = 9124). To je posledica ugrađenog pravila, a ne nalaz o stvarnom radu.

U rangiranju kandidata tvrdo pravilo o paletama izbacilo je 14272 od 147984 parova tura i kamion (9.6%), a konačni kamion nije izbačen ni kod jedne ture, takođe na sintetičkim podacima.

## Napomena

Broj paletnih mesta po kamionu nalazi se u šifarniku kamiona (tabela `trucks`, kolona `pallet_spots`).
