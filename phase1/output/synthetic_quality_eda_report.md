# Kvalitet podataka i EDA: synthetic

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Izvor: `data/synthetic/tours.csv`  
Broj redova: 9249  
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
| dest_city | 0 | 0.00% |
| distance_km | 0 | 0.00% |
| n_stops | 0 | 0.00% |
| weight_kg | 0 | 0.00% |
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
| duplirani celi redovi (višak) | 0 |
| shipment_id koji se ponavlja | 0 |
| redovi viška po shipment_id | 0 |

### Ekstremne vrednosti (IQR, granice Q1-1.5·IQR i Q3+1.5·IQR)

| kolona | donja | gornja | van granica | udeo | min | max | mean |
|---|---|---|---|---|---|---|---|
| distance_km | -107.50 | 432.50 | 190 | 2.05% | 23 | 485 | 171.69 |
| n_stops | -1.00 | 7.00 | 0 | 0.00% | 1 | 5 | 3.00 |
| weight_kg | 240.87 | 11530.51 | 0 | 0.00% | 1264.70 | 11507.74 | 5949.66 |
| pallets | 0.50 | 20.50 | 0 | 0.00% | 3 | 16 | 10.45 |
| planned_departure_h | -1.34 | 17.30 | 0 | 0.00% | 2.00 | 17.00 | 8.04 |
| est_duration_h | -1.78 | 14.78 | 135 | 1.46% | 1.27 | 17.11 | 6.79 |
| arrival_wave | -2.00 | 6.00 | 0 | 0.00% | 1 | 3 | 2.01 |
| day_of_week | -3.50 | 8.50 | 0 | 0.00% | 0 | 5 | 2.51 |
| month | -6.00 | 18.00 | 0 | 0.00% | 1 | 12 | 6.02 |

### Provere domena

| pravilo (neispravno) | broj | udeo |
|---|---|---|
| distance_km <= 0 | 0 | 0.00% |
| weight_kg <= 0 | 0 | 0.00% |
| pallets <= 0 | 0 | 0.00% |
| est_duration_h <= 0 | 0 | 0.00% |
| planned_departure_h van [0, 24) | 0 | 0.00% |
| težina po paleti van [100, 1500] kg | 0 | 0.00% |

### Konstantne kolone

`synthetic`

### Uravnoteženost klase `changed`

| changed | broj | udeo |
|---|---|---|
| False | 7347 | 79.44% |
| True | 1902 | 20.56% |

## Glavni nalazi eksplorativne analize

Dana sa turama: 730. Tura po danu: prosek 12.7, najmanje 10, najviše 20.

### Po danu u nedelji (0 = ponedeljak)

| day_of_week | broj_tura | udeo_izmena |
|---|---|---|
| 0 | 1523 | 0.20 |
| 1 | 1529 | 0.18 |
| 2 | 1547 | 0.21 |
| 3 | 1574 | 0.21 |
| 4 | 1533 | 0.21 |
| 5 | 1543 | 0.22 |

### Po mesecu

| month | broj_tura | udeo_izmena |
|---|---|---|
| 1 | 939 | 0.19 |
| 2 | 868 | 0.20 |
| 3 | 942 | 0.18 |
| 4 | 927 | 0.20 |
| 5 | 631 | 0.17 |
| 6 | 796 | 0.27 |
| 7 | 854 | 0.24 |
| 8 | 802 | 0.26 |
| 9 | 607 | 0.19 |
| 10 | 651 | 0.19 |
| 11 | 615 | 0.20 |
| 12 | 617 | 0.17 |

### Top 12 odredišta

| dest_city | broj_tura | udeo_izmena |
|---|---|---|
| Sombor | 547 | 0.21 |
| Krupanj | 539 | 0.22 |
| Pancevo | 537 | 0.21 |
| Vranje | 536 | 0.20 |
| Smederevo | 528 | 0.23 |
| Subotica | 526 | 0.16 |
| Zrenjanin | 518 | 0.19 |
| Valjevo | 515 | 0.21 |
| Beograd | 514 | 0.23 |
| Novi Sad | 513 | 0.19 |
| Kraljevo | 508 | 0.19 |
| Pozarevac | 508 | 0.19 |

### Po kamionu

| kamion | broj_tura | zamenjen | usao_kao_zamena |
|---|---|---|---|
| T01 | 586 | 98 | 94 |
| T02 | 610 | 125 | 66 |
| T03 | 591 | 124 | 83 |
| T04 | 538 | 131 | 209 |
| T05 | 603 | 124 | 71 |
| T06 | 570 | 122 | 130 |
| T07 | 570 | 112 | 148 |
| T08 | 581 | 120 | 105 |
| T09 | 607 | 114 | 71 |
| T10 | 533 | 97 | 192 |
| T11 | 610 | 139 | 94 |
| T12 | 541 | 129 | 198 |
| T13 | 539 | 108 | 178 |
| T14 | 553 | 118 | 108 |
| T15 | 593 | 121 | 78 |
| T16 | 624 | 120 | 77 |

### Najjače korelacije

| kolona 1 | kolona 2 | r |
|---|---|---|
| distance_km | est_duration_h | 0.96 |
| weight_kg | pallets | 0.89 |
| n_stops | pallets | 0.43 |
| n_stops | weight_kg | 0.38 |
| n_stops | est_duration_h | 0.29 |
| pallets | est_duration_h | 0.13 |
| weight_kg | est_duration_h | 0.11 |
| pallets | arrival_wave | -0.02 |
| n_stops | month | 0.02 |
| weight_kg | arrival_wave | -0.02 |

## Grafikoni

![eda_synthetic_ture_po_danu.png](../../images/eda_synthetic_ture_po_danu.png)

![eda_synthetic_izmene_dan_mesec.png](../../images/eda_synthetic_izmene_dan_mesec.png)

![eda_synthetic_top_odredista.png](../../images/eda_synthetic_top_odredista.png)

![eda_synthetic_kamioni_tokovi.png](../../images/eda_synthetic_kamioni_tokovi.png)

![eda_synthetic_tezina_izmene.png](../../images/eda_synthetic_tezina_izmene.png)

![eda_synthetic_korelacije.png](../../images/eda_synthetic_korelacije.png)

## Ograničenja i oprez pri tumačenju

- Klase u `changed` su neuravnotežene (manja klasa: 20.6%); sama tačnost (accuracy) nije dovoljna metrika.
- Konstantne kolone ne nose informaciju: `synthetic`.
- EDA je rađena nad neočišćenim podacima, pa ekstremne i neispravne vrednosti utiču na korelacije (izuzetak je histogram težine, gde su ekstremi izostavljeni).
- Korelacije i razlike u udelima ne znače uzročnost.
- Skup je sintetički: obrasci potiču iz pravila generatora, a ne iz stvarnog rada.
