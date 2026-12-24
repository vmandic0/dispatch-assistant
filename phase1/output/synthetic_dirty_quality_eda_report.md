# Kvalitet podataka i EDA: synthetic_dirty

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Izvor: `data/synthetic/tours_dirty.csv`  
Broj redova: 9279  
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
| dest_city | 92 | 0.99% |
| distance_km | 0 | 0.00% |
| n_stops | 0 | 0.00% |
| weight_kg | 185 | 1.99% |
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
| distance_km | -107.50 | 432.50 | 195 | 2.10% | -458 | 485 | 171.39 |
| n_stops | -1.00 | 7.00 | 0 | 0.00% | 1 | 5 | 3.00 |
| weight_kg | 218.91 | 11556.43 | 10 | 0.11% | 1264.70 | 113146.83 | 6032.65 |
| pallets | 0.50 | 20.50 | 0 | 0.00% | 3 | 16 | 10.45 |
| planned_departure_h | -1.38 | 17.34 | 5 | 0.05% | 2.00 | 29.17 | 8.05 |
| est_duration_h | -1.80 | 14.80 | 134 | 1.44% | 1.27 | 17.11 | 6.79 |
| arrival_wave | -2.00 | 6.00 | 0 | 0.00% | 1 | 3 | 2.01 |
| day_of_week | -3.50 | 8.50 | 0 | 0.00% | 0 | 5 | 2.51 |
| month | -6.00 | 18.00 | 0 | 0.00% | 1 | 12 | 6.02 |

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
| False | 7372 | 79.45% |
| True | 1907 | 20.55% |

## Glavni nalazi eksplorativne analize

Dana sa turama: 730. Tura po danu: prosek 12.7, najmanje 10, najviše 21.

### Po danu u nedelji (0 = ponedeljak)

| day_of_week | broj_tura | udeo_izmena |
|---|---|---|
| 0 | 1527 | 0.20 |
| 1 | 1535 | 0.18 |
| 2 | 1548 | 0.21 |
| 3 | 1578 | 0.21 |
| 4 | 1539 | 0.21 |
| 5 | 1552 | 0.22 |

### Po mesecu

| month | broj_tura | udeo_izmena |
|---|---|---|
| 1 | 941 | 0.19 |
| 2 | 869 | 0.20 |
| 3 | 943 | 0.18 |
| 4 | 930 | 0.20 |
| 5 | 633 | 0.17 |
| 6 | 800 | 0.27 |
| 7 | 857 | 0.24 |
| 8 | 803 | 0.26 |
| 9 | 610 | 0.19 |
| 10 | 655 | 0.18 |
| 11 | 618 | 0.20 |
| 12 | 620 | 0.16 |

### Top 12 odredišta

| dest_city | broj_tura | udeo_izmena |
|---|---|---|
| Sombor | 544 | 0.21 |
| Vranje | 537 | 0.20 |
| Krupanj | 531 | 0.22 |
| Pancevo | 530 | 0.21 |
| Smederevo | 524 | 0.23 |
| Subotica | 523 | 0.16 |
| Valjevo | 516 | 0.21 |
| Zrenjanin | 514 | 0.18 |
| Novi Sad | 510 | 0.19 |
| Pozarevac | 508 | 0.19 |
| Beograd | 507 | 0.23 |
| Nis | 502 | 0.23 |

### Po kamionu

| kamion | broj_tura | zamenjen | usao_kao_zamena |
|---|---|---|---|
| T01 | 587 | 98 | 94 |
| T02 | 613 | 126 | 67 |
| T03 | 593 | 124 | 83 |
| T04 | 539 | 131 | 209 |
| T05 | 606 | 125 | 71 |
| T06 | 573 | 122 | 131 |
| T07 | 572 | 113 | 148 |
| T08 | 581 | 120 | 105 |
| T09 | 607 | 114 | 71 |
| T10 | 534 | 97 | 192 |
| T11 | 612 | 139 | 94 |
| T12 | 544 | 129 | 199 |
| T13 | 539 | 108 | 178 |
| T14 | 555 | 118 | 108 |
| T15 | 597 | 121 | 79 |
| T16 | 627 | 122 | 78 |

### Najjače korelacije

| kolona 1 | kolona 2 | r |
|---|---|---|
| distance_km | est_duration_h | 0.95 |
| weight_kg | pallets | 0.58 |
| n_stops | pallets | 0.43 |
| n_stops | est_duration_h | 0.29 |
| n_stops | weight_kg | 0.25 |
| pallets | est_duration_h | 0.13 |
| weight_kg | est_duration_h | 0.08 |
| weight_kg | day_of_week | 0.03 |
| pallets | arrival_wave | -0.02 |
| n_stops | month | 0.02 |

## Grafikoni

![eda_synthetic_dirty_ture_po_danu.png](../../images/eda_synthetic_dirty_ture_po_danu.png)

![eda_synthetic_dirty_izmene_dan_mesec.png](../../images/eda_synthetic_dirty_izmene_dan_mesec.png)

![eda_synthetic_dirty_top_odredista.png](../../images/eda_synthetic_dirty_top_odredista.png)

![eda_synthetic_dirty_kamioni_tokovi.png](../../images/eda_synthetic_dirty_kamioni_tokovi.png)

![eda_synthetic_dirty_tezina_izmene.png](../../images/eda_synthetic_dirty_tezina_izmene.png)

![eda_synthetic_dirty_korelacije.png](../../images/eda_synthetic_dirty_korelacije.png)

## Ograničenja i oprez pri tumačenju

- `dest_city`: nedostaje 0.99% vrednosti; analize koje koriste ovu kolonu rade sa manje redova.
- `weight_kg`: nedostaje 1.99% vrednosti; analize koje koriste ovu kolonu rade sa manje redova.
- Klase u `changed` su neuravnotežene (manja klasa: 20.6%); sama tačnost (accuracy) nije dovoljna metrika.
- Konstantne kolone ne nose informaciju: `synthetic`.
- Skup sadrži 30 duplih redova koji ulaze u sve zbirove.
- EDA je rađena nad neočišćenim podacima, pa ekstremne i neispravne vrednosti utiču na korelacije (izuzetak je histogram težine, gde su ekstremi izostavljeni).
- Korelacije i razlike u udelima ne znače uzročnost.
- Skup je sintetički: obrasci potiču iz pravila generatora, a ne iz stvarnog rada.

## Ubačeno vs. pronađeno

| greška | ubačeno | pronađeno | otkriveno od ubačenih | poklapanje |
|---|---|---|---|---|
| extreme_weight_kg | 10 | 10 | 10 | DA |
| missing_weight_kg | 185 | 185 | 185 | DA |
| missing_dest_city | 92 | 92 | 92 | DA |
| negative_distance_km | 5 | 5 | 5 | DA |
| departure_over_24h | 5 | 5 | 5 | DA |
| duplicate_rows | 30 | 30 | 30 | DA |
