# Kvalitet podataka i EDA: synthetic

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Izvor: `data/synthetic/tours.csv`  
Broj redova: 9309  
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
| distance_km | -108.50 | 431.50 | 156 | 1.68% | 23 | 485 | 170.67 |
| n_stops | -1.00 | 7.00 | 0 | 0.00% | 1 | 5 | 3.02 |
| weight_kg | 434.49 | 18100.48 | 90 | 0.97% | 1690.69 | 23471.24 | 9418.60 |
| pallets | 2.50 | 30.50 | 34 | 0.37% | 4 | 33 | 16.51 |
| planned_departure_h | -1.57 | 17.68 | 9 | 0.10% | 2.00 | 22.77 | 8.12 |
| est_duration_h | -1.77 | 14.82 | 115 | 1.24% | 1.27 | 17.11 | 6.77 |
| arrival_wave | -2.00 | 6.00 | 0 | 0.00% | 1 | 3 | 1.99 |
| day_of_week | -3.50 | 8.50 | 0 | 0.00% | 0 | 5 | 2.50 |
| month | -6.00 | 18.00 | 0 | 0.00% | 1 | 12 | 6.03 |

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
| False | 7455 | 80.08% |
| True | 1854 | 19.92% |

## Glavni nalazi eksplorativne analize

Dana sa turama: 730. Tura po danu: prosek 12.8, najmanje 10, najviše 20.

### Po danu u nedelji (0 = ponedeljak)

| day_of_week | broj_tura | udeo_izmena |
|---|---|---|
| 0 | 1511 | 0.20 |
| 1 | 1536 | 0.22 |
| 2 | 1632 | 0.19 |
| 3 | 1551 | 0.20 |
| 4 | 1557 | 0.19 |
| 5 | 1522 | 0.19 |

### Po mesecu

| month | broj_tura | udeo_izmena |
|---|---|---|
| 1 | 975 | 0.18 |
| 2 | 870 | 0.18 |
| 3 | 930 | 0.20 |
| 4 | 888 | 0.16 |
| 5 | 659 | 0.15 |
| 6 | 773 | 0.29 |
| 7 | 859 | 0.27 |
| 8 | 841 | 0.24 |
| 9 | 616 | 0.15 |
| 10 | 645 | 0.18 |
| 11 | 631 | 0.19 |
| 12 | 622 | 0.18 |

### Top 12 odredišta

| dest_city | broj_tura | udeo_izmena |
|---|---|---|
| Pancevo | 558 | 0.19 |
| Smederevo | 556 | 0.18 |
| Beograd | 545 | 0.16 |
| Subotica | 545 | 0.22 |
| Krupanj | 526 | 0.21 |
| Cacak | 517 | 0.23 |
| Kragujevac | 517 | 0.19 |
| Leskovac | 516 | 0.18 |
| Valjevo | 515 | 0.18 |
| Kraljevo | 514 | 0.18 |
| Sombor | 514 | 0.20 |
| Sabac | 507 | 0.21 |

### Po kamionu

| kamion | broj_tura | zamenjen | usao_kao_zamena |
|---|---|---|---|
| T01 | 975 | 236 | 253 |
| T02 | 929 | 182 | 184 |
| T03 | 905 | 182 | 165 |
| T04 | 147 | 56 | 68 |
| T05 | 923 | 179 | 147 |
| T06 | 706 | 146 | 238 |
| T07 | 465 | 71 | 191 |
| T08 | 337 | 71 | 56 |
| T09 | 889 | 162 | 120 |
| T10 | 89 | 43 | 17 |
| T11 | 639 | 123 | 122 |
| T12 | 89 | 50 | 6 |
| T13 | 66 | 39 | 1 |
| T14 | 619 | 90 | 101 |
| T15 | 902 | 141 | 115 |
| T16 | 629 | 83 | 70 |

### Najjače korelacije

| kolona 1 | kolona 2 | r |
|---|---|---|
| distance_km | est_duration_h | 0.96 |
| weight_kg | pallets | 0.89 |
| n_stops | est_duration_h | 0.28 |
| n_stops | pallets | 0.28 |
| n_stops | weight_kg | 0.24 |
| pallets | est_duration_h | 0.08 |
| weight_kg | est_duration_h | 0.08 |
| weight_kg | month | 0.03 |
| pallets | month | 0.03 |
| arrival_wave | month | -0.02 |

## Grafikoni

![eda_synthetic_ture_po_danu.png](../../images/eda_synthetic_ture_po_danu.png)

![eda_synthetic_izmene_dan_mesec.png](../../images/eda_synthetic_izmene_dan_mesec.png)

![eda_synthetic_top_odredista.png](../../images/eda_synthetic_top_odredista.png)

![eda_synthetic_kamioni_tokovi.png](../../images/eda_synthetic_kamioni_tokovi.png)

![eda_synthetic_tezina_izmene.png](../../images/eda_synthetic_tezina_izmene.png)

![eda_synthetic_korelacije.png](../../images/eda_synthetic_korelacije.png)

## Ograničenja i oprez pri tumačenju

- Klase u `changed` su neuravnotežene (manja klasa: 19.9%); sama tačnost (accuracy) nije dovoljna metrika.
- Konstantne kolone ne nose informaciju: `synthetic`.
- EDA je rađena nad neočišćenim podacima, pa ekstremne i neispravne vrednosti utiču na korelacije (izuzetak je histogram težine, gde su ekstremi izostavljeni).
- Korelacije i razlike u udelima ne znače uzročnost.
- Skup je sintetički: obrasci potiču iz pravila generatora, a ne iz stvarnog rada.
