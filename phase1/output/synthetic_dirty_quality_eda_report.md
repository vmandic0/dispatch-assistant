# Kvalitet podataka i EDA: synthetic_dirty

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Izvor: `data/synthetic/tours_dirty.csv`  
Broj redova: 9339  
Broj kolona: 19

## Šema

| kolona | tip |
|---|---|
| shipment_id | bigint |
| date | date |
| dest_city | string |
| distance_km | int |
| n_stops | int |
| weight_kg | double |
| pallets | int |
| planned_departure_h | double |
| est_duration_h | double |
| client_truck | string |
| arrival_wave | int |
| final_truck | string |
| changed | boolean |
| is_double | boolean |
| synthetic | boolean |
| day_of_week | int |
| month | int |
| client_driver | string |
| final_driver | string |

## Kvalitet podataka

### Nedostajuće vrednosti (null, NaN, prazan string)

| kolona | broj | udeo |
|---|---|---|
| shipment_id | 0 | 0.00% |
| date | 0 | 0.00% |
| dest_city | 93 | 1.00% |
| distance_km | 0 | 0.00% |
| n_stops | 0 | 0.00% |
| weight_kg | 186 | 1.99% |
| pallets | 0 | 0.00% |
| planned_departure_h | 0 | 0.00% |
| est_duration_h | 0 | 0.00% |
| client_truck | 0 | 0.00% |
| arrival_wave | 0 | 0.00% |
| final_truck | 0 | 0.00% |
| changed | 0 | 0.00% |
| is_double | 0 | 0.00% |
| synthetic | 0 | 0.00% |
| day_of_week | 0 | 0.00% |
| month | 0 | 0.00% |
| client_driver | 0 | 0.00% |
| final_driver | 0 | 0.00% |

### Duplikati

| provera | broj |
|---|---|
| duplirani celi redovi (višak) | 30 |
| shipment_id koji se ponavlja | 30 |
| redovi viška po shipment_id | 30 |

### Ekstremne vrednosti (IQR, granice Q1-1.5·IQR i Q3+1.5·IQR)

| kolona | donja | gornja | van granica | udeo | min | max | mean |
|---|---|---|---|---|---|---|---|
| distance_km | -108.50 | 431.50 | 161 | 1.72% | -216 | 485 | 170.66 |
| n_stops | -1.00 | 7.00 | 0 | 0.00% | 1 | 5 | 3.02 |
| weight_kg | 409.17 | 18123.19 | 98 | 1.05% | 1690.69 | 155445.34 | 9533.43 |
| pallets | 2.50 | 30.50 | 34 | 0.36% | 4 | 33 | 16.51 |
| planned_departure_h | -1.61 | 17.72 | 14 | 0.15% | 2.00 | 28.92 | 8.13 |
| est_duration_h | -1.81 | 14.86 | 117 | 1.25% | 1.27 | 17.11 | 6.78 |
| arrival_wave | -2.00 | 6.00 | 0 | 0.00% | 1 | 3 | 1.99 |
| day_of_week | -3.50 | 8.50 | 0 | 0.00% | 0 | 5 | 2.50 |
| month | -6.00 | 18.00 | 0 | 0.00% | 1 | 12 | 6.03 |

### Provere domena

| pravilo (neispravno) | broj | udeo |
|---|---|---|
| distance_km <= 0 | 5 | 0.05% |
| weight_kg <= 0 | 0 | 0.00% |
| pallets <= 0 | 0 | 0.00% |
| est_duration_h <= 0 | 0 | 0.00% |
| planned_departure_h van [0, 24) | 5 | 0.05% |
| težina po paleti van [100, 1500] kg | 10 | 0.11% |

### Konstantne kolone

`synthetic`

### Uravnoteženost klase `changed`

| changed | broj | udeo |
|---|---|---|
| False | 7483 | 80.13% |
| True | 1856 | 19.87% |

## Glavni nalazi eksplorativne analize

Dana sa turama: 730. Tura po danu: prosek 12.8, najmanje 10, najviše 20.

### Po danu u nedelji (0 = ponedeljak)

| day_of_week | broj_tura | udeo_izmena |
|---|---|---|
| 0 | 1514 | 0.20 |
| 1 | 1541 | 0.22 |
| 2 | 1635 | 0.19 |
| 3 | 1554 | 0.20 |
| 4 | 1561 | 0.19 |
| 5 | 1534 | 0.19 |

### Po mesecu

| month | broj_tura | udeo_izmena |
|---|---|---|
| 1 | 977 | 0.18 |
| 2 | 872 | 0.18 |
| 3 | 932 | 0.20 |
| 4 | 890 | 0.16 |
| 5 | 662 | 0.15 |
| 6 | 776 | 0.29 |
| 7 | 862 | 0.26 |
| 8 | 843 | 0.24 |
| 9 | 619 | 0.15 |
| 10 | 648 | 0.18 |
| 11 | 635 | 0.18 |
| 12 | 623 | 0.18 |

### Top 12 odredišta

| dest_city | broj_tura | udeo_izmena |
|---|---|---|
| Smederevo | 554 | 0.18 |
| Pancevo | 551 | 0.19 |
| Beograd | 540 | 0.16 |
| Subotica | 540 | 0.21 |
| Krupanj | 525 | 0.21 |
| Cacak | 512 | 0.23 |
| Kragujevac | 512 | 0.20 |
| Kraljevo | 511 | 0.18 |
| Sombor | 511 | 0.20 |
| Valjevo | 511 | 0.18 |
| Leskovac | 510 | 0.18 |
| Sabac | 505 | 0.21 |

### Po kamionu

| kamion | broj_tura | zamenjen | usao_kao_zamena |
|---|---|---|---|
| T01 | 978 | 236 | 253 |
| T02 | 931 | 182 | 185 |
| T03 | 907 | 182 | 165 |
| T04 | 148 | 56 | 68 |
| T05 | 926 | 179 | 147 |
| T06 | 708 | 147 | 238 |
| T07 | 466 | 71 | 191 |
| T08 | 337 | 71 | 56 |
| T09 | 894 | 162 | 121 |
| T10 | 91 | 43 | 17 |
| T11 | 641 | 123 | 122 |
| T12 | 89 | 50 | 6 |
| T13 | 66 | 39 | 1 |
| T14 | 622 | 90 | 101 |
| T15 | 905 | 142 | 115 |
| T16 | 630 | 83 | 70 |

### Najjače korelacije

| kolona 1 | kolona 2 | r |
|---|---|---|
| distance_km | est_duration_h | 0.96 |
| weight_kg | pallets | 0.61 |
| n_stops | est_duration_h | 0.28 |
| n_stops | pallets | 0.28 |
| n_stops | weight_kg | 0.17 |
| pallets | est_duration_h | 0.08 |
| weight_kg | est_duration_h | 0.06 |
| pallets | month | 0.03 |
| arrival_wave | month | -0.02 |
| pallets | planned_departure_h | 0.02 |

## Grafikoni

![eda_synthetic_dirty_ture_po_danu.png](../../images/eda_synthetic_dirty_ture_po_danu.png)

![eda_synthetic_dirty_izmene_dan_mesec.png](../../images/eda_synthetic_dirty_izmene_dan_mesec.png)

![eda_synthetic_dirty_top_odredista.png](../../images/eda_synthetic_dirty_top_odredista.png)

![eda_synthetic_dirty_kamioni_tokovi.png](../../images/eda_synthetic_dirty_kamioni_tokovi.png)

![eda_synthetic_dirty_tezina_izmene.png](../../images/eda_synthetic_dirty_tezina_izmene.png)

![eda_synthetic_dirty_korelacije.png](../../images/eda_synthetic_dirty_korelacije.png)

## Ograničenja i oprez pri tumačenju

- `dest_city`: nedostaje 1.00% vrednosti; analize koje koriste ovu kolonu rade sa manje redova.
- `weight_kg`: nedostaje 1.99% vrednosti; analize koje koriste ovu kolonu rade sa manje redova.
- Klase u `changed` su neuravnotežene (manja klasa: 19.9%); sama tačnost (accuracy) nije dovoljna metrika.
- Konstantne kolone ne nose informaciju: `synthetic`.
- Skup sadrži 30 duplih redova koji ulaze u sve zbirove.
- EDA je rađena nad neočišćenim podacima, pa ekstremne i neispravne vrednosti utiču na korelacije (izuzetak je histogram težine, gde su ekstremi izostavljeni).
- Korelacije i razlike u udelima ne znače uzročnost.
- Skup je sintetički: obrasci potiču iz pravila generatora, a ne iz stvarnog rada.

## Ubačeno vs. pronađeno

| greška | ubačeno | pronađeno | otkriveno od ubačenih | poklapanje |
|---|---|---|---|---|
| extreme_weight_kg | 10 | 98 | 10 | DA, uz 88 dodatnih |
| missing_weight_kg | 186 | 186 | 186 | DA |
| missing_dest_city | 93 | 93 | 93 | DA |
| negative_distance_km | 5 | 5 | 5 | DA |
| departure_over_24h | 5 | 5 | 5 | DA |
| duplicate_rows | 30 | 30 | 30 | DA |
