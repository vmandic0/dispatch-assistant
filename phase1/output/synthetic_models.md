# Modeli M1, M2, M2b i M3: synthetic

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Efekti koje modeli pronalaze (veza težine i izmene, uticaj opterećenja dana, paletna mesta, ravnomerna kilometraža) **ugrađeni su u generator podataka**. Zato metrike ne govore ništa o stvarnim turama. Njihova svrha je da pokažu da pipeline radi od učitavanja do evaluacije; prave brojke dolaze tek sa pravim podacima.

Izvor: `data/synthetic/tours.csv`; redova posle čišćenja: 9249.

## Podela podataka i izbor modela

Podela je **vremenska**: prvih 80% datuma je trening (584 dana, do 2025-11-12, 7519 tura), poslednjih 20% je test (146 dana, 1730 tura).

Razlog: model će se koristiti da predviđa buduće ture na osnovu prošlih. Nasumična podela bi mešala dane, pa bi model u treningu video ture iz istih dana (i iste nedelje i meseca) koje kasnije ocenjuje. Tako bi informacija iz budućnosti curila u trening i metrike bi bile preoptimistične.

**Izbor modela** (LogisticRegression ili RandomForest) radi se po **validaciji**: poslednjih 20% datuma treninga. Izabrani i ostali kandidati se zatim ponovo fituju na celom treningu, a test se računa tek posle izbora, pa nije korišćen za odlučivanje. Kriterijum: PR-AUC za M1, weighted F1 za M2 i M2b.

Udeo izmena: trening 21.1%, test 18.2%.

## Prediktori

**v1:** `dest_city`, `client_truck`, `client_driver`, `distance_km`, `n_stops`, `weight_kg`, `pallets`, `planned_departure_h`, `est_duration_h`, `day_of_week`, `month`, `day_tours`. `day_tours` je broj tura tog dana (posle uklanjanja duplikata, pre ostalog čišćenja).

**v2** = v1 + atributi iz pravila dodele: `pallet_ratio`, `pallet_overflow`, `weight_ratio`, `client_truck_tours_that_day`, `overlaps_other_client_tour`, `prev_end_hours`, `truck_km_month_to_date`, `truck_km_vs_fleet_mean`, `driver_km_month_to_date`, `prev_end_city`. Računaju se samo iz dodele naručioca i iz **konačnih dodela prethodnih dana**; ishod tekuće ili budućih tura nikad ne ulazi (to proverava poseban test).

Ishodi (`final_truck`, `final_driver`, `changed`) nisu prediktori. **Otvoreno pitanje za stvarne podatke:** kolona `is_double` nije korišćena, jer ne znamo da li je poznata u trenutku objave ture; ona zavisi od konačne dodele, pa bi mogla da otkrije ishod.

**Drugo otvoreno pitanje:** `day_tours`, `client_truck_tours_that_day` i `overlaps_other_client_tour` pretpostavljaju da su sve ture tog dana poznate pre podele. Ako ture stižu u talasima i deli se posle svakog, ovi atributi smeju da koriste samo dotad pristigle ture.

Sve transformacije (StringIndexer sa `handleInvalid="keep"`, OneHotEncoder, Imputer, VectorAssembler) su u jednom `ml.Pipeline`-u koji se fituje samo na treningu.

## v1 atributi naspram v2 atributa (test)

**Napomena:** v2 atributi prate pravila dodele koja su **ugrađena u generator** (paletna mesta, izbor zamene po kilometraži), pa je poboljšanje očekivano. Ono dokazuje da atributi hvataju pravila, a ne da bi isto važilo na stvarnim podacima.

- M1 (pr_auc): 0.300 → 0.547, sa v2 bolje.
- M2 (accuracy): 0.818 → 0.818, sa v2 praktično bez promene.
- M2b (accuracy): 0.165 → 0.089, sa v2 lošije.

Za M2, M2b očekivano poboljšanje **nije** dobijeno. Moguće objašnjenje (nije provereno): atributi v2 opisuju samo kamion naručioca, a za izbor zamene trebaju podaci o svakom kandidatu (da li je slobodan, koliko ima km); takav pristup je M3 (odeljak niže). Uz to je validacioni skup za M2b mali, pa je izbor modela nesiguran.

**M1** (klasa „izmenjeno“):

| model | atributi | izabrano po validaciji | pr_auc | recall | f1 |
|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | - | 0.000 | 0.000 |
| m1_rf_v1 | v1 | rf | 0.300 | 0.394 | 0.314 |
| m1_rf_v2 | v2 | rf | 0.547 | 0.476 | 0.521 |

**M2** (konačni kamion, sve ture):

| model | atributi | izabrano po validaciji | accuracy | top3_accuracy | accuracy_changed_only |
|---|---|---|---|---|---|
| m2_baseline_client_truck | - | - | 0.818 | - | 0.000 |
| m2_baseline_dest_mode | - | - | 0.064 | - | 0.051 |
| m2_logreg_v1 | v1 | logreg | 0.818 | 0.862 | 0.000 |
| m2_logreg_v2 | v2 | logreg | 0.818 | 0.860 | 0.000 |

**M2b** (konačni kamion, samo ture sa `changed = True`; verovatnoća kamiona naručioca je isključena, jer se konačni kamion tada sigurno razlikuje od njega):

| model | atributi | izabrano po validaciji | accuracy | top3_accuracy |
|---|---|---|---|---|
| m2b_baseline_client_truck | - | - | 0.000 | - |
| m2b_baseline_dest_mode | - | - | 0.083 | - |
| m2b_rf_v1 | v1 | rf | 0.165 | 0.467 |
| m2b_logreg_v2 | v2 | logreg | 0.089 | 0.330 |

## Izbor po validaciji

**M1:**

| model | atributi | pr_auc (validacija) | izabran |
|---|---|---|---|
| m1_logreg_v1 | v1 | 0.307 |  |
| m1_rf_v1 | v1 | 0.332 | da |
| m1_logreg_v2 | v2 | 0.565 |  |
| m1_rf_v2 | v2 | 0.569 | da |

**M2:**

| model | atributi | weighted_f1 (validacija) | izabran |
|---|---|---|---|
| m2_logreg_v1 | v1 | 0.767 | da |
| m2_rf_v1 | v1 | 0.767 |  |
| m2_logreg_v2 | v2 | 0.767 | da |
| m2_rf_v2 | v2 | 0.767 |  |

**M2b:**

| model | atributi | weighted_f1 (validacija) | izabran |
|---|---|---|---|
| m2b_logreg_v1 | v1 | 0.119 |  |
| m2b_rf_v1 | v1 | 0.142 | da |
| m2b_logreg_v2 | v2 | 0.131 | da |
| m2b_rf_v2 | v2 | 0.124 |  |

## M1: detalji (v2, test)

| model | roc_auc | pr_auc | precision | recall | f1 | accuracy |
|---|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | 0.000 | 0.000 | 0.000 | 0.818 |
| m1_logreg_v2 | 0.773 | 0.541 | 0.446 | 0.565 | 0.499 | 0.793 |
| m1_rf_v2 | 0.763 | 0.547 | 0.575 | 0.476 | 0.521 | 0.840 |

**Zašto accuracy zavara:** klase su neuravnotežene, pa baseline koji uvek kaže „nije izmenjeno“ ima accuracy 0.818, a recall 0.000: ne pronalazi nijednu izmenu. Zato su glavne metrike PR-AUC, recall i F1 za klasu „izmenjeno“. LogisticRegression i RandomForest koriste težine klasa.

### Matrica konfuzije na testu: m1_rf_v2

|  | predviđeno: ne | predviđeno: da |
|---|---|---|
| stvarno: ne | 1304 | 111 |
| stvarno: da | 165 | 150 |

### Propuštene izmene (false negative), model m1_rf_v2

Udeo stvarnih izmena koje model nije prepoznao, po grupama (test):

| feature | category | positives | false_negatives | miss_rate |
|---|---|---|---|---|
| day_of_week | 0 | 38 | 18 | 0.474 |
| day_of_week | 1 | 41 | 22 | 0.537 |
| day_of_week | 2 | 58 | 38 | 0.655 |
| day_of_week | 3 | 59 | 24 | 0.407 |
| day_of_week | 4 | 60 | 36 | 0.600 |
| day_of_week | 5 | 59 | 27 | 0.458 |
| day_tours | 1: do 11 | 107 | 59 | 0.551 |
| day_tours | 2: 12-14 | 134 | 71 | 0.530 |
| day_tours | 3: 15+ | 74 | 35 | 0.473 |
| distance_km | 1: <50 | 35 | 17 | 0.486 |
| distance_km | 2: 50-150 | 104 | 46 | 0.442 |
| distance_km | 3: 150-250 | 98 | 58 | 0.592 |
| distance_km | 4: >250 | 78 | 44 | 0.564 |
| weight_kg | 1: <= 4526 | 76 | 44 | 0.579 |
| weight_kg | 2: <= 5851 | 56 | 26 | 0.464 |
| weight_kg | 3: <= 7351 | 81 | 47 | 0.580 |
| weight_kg | 4: > 7351 | 102 | 48 | 0.471 |

## M2: detalji (v2, test)

| model | accuracy | weighted_f1 | top3_accuracy | accuracy_changed_only | top3_accuracy_changed_only |
|---|---|---|---|---|---|
| m2_baseline_client_truck | 0.818 | 0.816 | - | 0.000 | - |
| m2_baseline_dest_mode | 0.064 | 0.041 | - | 0.051 | - |
| m2_logreg_v2 | 0.818 | 0.816 | 0.860 | 0.000 | 0.229 |
| m2_rf_v2 | 0.818 | 0.816 | 0.859 | 0.000 | 0.225 |

Kolone `*_changed_only` su računate samo nad turama gde je konačni kamion različit od kamiona naručioca; tu se model zaista dokazuje, jer baseline „isti kamion“ tu nikad ne pogađa. Baseline-ovi daju samo jedan odgovor, pa nemaju top-3.

Najbolji model (m2_logreg_v2) ima tačnost 0.818, baseline „isti kamion“ 0.818 (razlika +0.000); po tačnosti model je praktično isti kao baseline (razlika manja od 0.01). Nad turama gde je dodela izmenjena tačnost modela je 0.000.

### 10 najčešćih grešaka (kamion naručioca → pogrešno predviđen kamion), model m2_logreg_v2

Parovi gde je predviđeni kamion isti kao kamion naručioca znače propuštenu zamenu: model je ostavio dodelu naručioca, a konačni kamion je bio drugi.

| client_truck | pred_truck | count |
|---|---|---|
| T11 | T11 | 27 |
| T06 | T06 | 26 |
| T03 | T03 | 22 |
| T16 | T16 | 22 |
| T08 | T08 | 21 |
| T02 | T02 | 20 |
| T07 | T07 | 20 |
| T15 | T15 | 20 |
| T05 | T05 | 19 |
| T01 | T01 | 18 |

### Tačnost po destinaciji (test), model m2_logreg_v2

| dest_city | n_tours | accuracy |
|---|---|---|
| Sombor | 113 | 0.796 |
| Smederevo | 112 | 0.804 |
| Krupanj | 108 | 0.833 |
| Subotica | 107 | 0.851 |
| Zrenjanin | 106 | 0.840 |
| Vranje | 105 | 0.809 |
| Nis | 103 | 0.767 |
| Beograd | 96 | 0.812 |
| Pozarevac | 95 | 0.832 |
| Kraljevo | 94 | 0.798 |
| Cacak | 93 | 0.892 |
| Valjevo | 92 | 0.870 |
| Novi Sad | 90 | 0.867 |
| Sabac | 90 | 0.811 |
| Pancevo | 88 | 0.795 |
| Leskovac | 85 | 0.659 |
| Uzice | 79 | 0.823 |
| Kragujevac | 74 | 0.865 |

## M2b: detalji (v2, test)

| model | accuracy | weighted_f1 | top3_accuracy |
|---|---|---|---|
| m2b_baseline_client_truck | 0.000 | 0.000 | - |
| m2b_baseline_dest_mode | 0.083 | 0.050 | - |
| m2b_logreg_v2 | 0.089 | 0.079 | 0.330 |
| m2b_rf_v2 | 0.184 | 0.167 | 0.457 |

### 10 najčešćih grešaka, model m2b_logreg_v2

| client_truck | pred_truck | count |
|---|---|---|
| T16 | T10 | 9 |
| T05 | T06 | 7 |
| T07 | T10 | 7 |
| T11 | T10 | 7 |
| T02 | T12 | 6 |
| T06 | T12 | 6 |
| T08 | T04 | 6 |
| T03 | T04 | 5 |
| T04 | T14 | 5 |
| T06 | T14 | 5 |

## Važnost atributa (random forest, v2, orijentaciono)

Zbir važnosti po izvornom atributu. Pokazuje šta je model koristio, a ne šta uzrokuje izmenu.

**M1:**

| atribut | važnost |
|---|---|
| overlaps_other_client_tour | 0.250 |
| client_truck_tours_that_day | 0.116 |
| planned_departure_h | 0.109 |
| pallet_overflow | 0.053 |
| pallet_ratio | 0.053 |
| truck_km_vs_fleet_mean | 0.041 |
| weight_ratio | 0.040 |
| prev_end_hours | 0.036 |
| day_tours | 0.035 |
| prev_end_city | 0.034 |

**M2:**

| atribut | važnost |
|---|---|
| client_driver | 0.457 |
| client_truck | 0.454 |
| overlaps_other_client_tour | 0.010 |
| dest_city | 0.009 |
| prev_end_city | 0.009 |
| planned_departure_h | 0.006 |
| weight_kg | 0.005 |
| pallets | 0.005 |
| truck_km_vs_fleet_mean | 0.004 |
| prev_end_hours | 0.004 |

## M3: rangiranje kandidata (tura x kamion)

Za svaku turu pravi se red po kamionu; oznaka je `kamion == final_truck`. **Tvrdo pravilo** (`pallets > pallet_spots`) izbacilo je 14272 od 147984 parova (9.6%); konačni kamion je izbačen kod 0 tura.

Atributi kandidata: `pallet_slack`, `candidate_weight_ratio`, `is_client_truck`, `candidate_client_tours_that_day`, `candidate_overlaps_client_tour`, `candidate_km_month_to_date`, `candidate_km_vs_fleet_mean`, `hours_since_candidate_prev_end`, `candidate_pallet_rank`, `candidate_prev_end_city`. Računaju se samo iz dodele naručioca tog dana i konačnih dodela prethodnih dana (poseban test).

Evaluacija je **po turi, samo nad izmenjenim turama i bez kamiona naručioca** (test: 315 tura, validacija: 364). Izjednačeni kandidati dele mesta (očekivana vrednost pri nasumičnom redosledu). Varijante `_all` treniraju nad parovima svih tura, a `_changed` samo nad izmenjenim bez kamiona naručioca.

### Test: pravila (baseline) i modeli

| model ili pravilo | top1 | top3 | mrr |
|---|---|---|---|
| m3_rule_random | 0.081 | 0.243 | 0.250 |
| m3_rule_fewest_spots | 0.149 | 0.446 | 0.361 |
| m3_rule_least_km | 0.227 | 0.541 | 0.436 |
| m3_rule_fewest_spots_then_km | 0.345 | 0.569 | 0.510 |
| m3_logreg_all | 0.327 | 0.632 | 0.513 |
| m3_logreg_changed | 0.324 | 0.616 | 0.517 |
| m3_rf_all | 0.349 | 0.597 | 0.520 |
| m3_rf_changed | 0.330 | 0.613 | 0.513 |

### Validacija (po MRR je izabran `m3_logreg_changed`)

| model ili pravilo | top1 | top3 | mrr |
|---|---|---|---|
| m3_rule_random | 0.078 | 0.234 | 0.244 |
| m3_rule_fewest_spots | 0.149 | 0.448 | 0.363 |
| m3_rule_least_km | 0.193 | 0.464 | 0.392 |
| m3_rule_fewest_spots_then_km | 0.320 | 0.537 | 0.490 |
| m3_logreg_all | 0.291 | 0.588 | 0.485 |
| m3_logreg_changed | 0.297 | 0.593 | 0.488 |
| m3_rf_all | 0.264 | 0.571 | 0.470 |
| m3_rf_changed | 0.261 | 0.585 | 0.468 |

Izabrani model ima MRR 0.517, a najbolje pravilo na testu (`m3_rule_fewest_spots_then_km`) 0.510 (razlika +0.007): model je praktično isti kao najbolje pravilo. Za poređenje, M2b (m2b_logreg_v2) na istom testu ima top-3 0.330, a M3 0.616 (M3 uz to ne razmatra kandidate koji ne primaju palete).

**Napomena:** pravila dodele u generatoru (paletna mesta, izbor zamene po mestima i kilometraži, slobodan kamion) prave ovakav rezultat očekivanim: atributi i pravila-baseline-ovi opisuju upravo ono po čemu generator bira. Na pravim podacima sve se mora ponovo proveriti.

### Važnost atributa (m3_rf_all, orijentaciono)

| atribut | važnost |
|---|---|
| is_client_truck | 0.656 |
| candidate_overlaps_client_tour | 0.170 |
| candidate_client_tours_that_day | 0.110 |
| candidate_pallet_rank | 0.018 |
| candidate_km_vs_fleet_mean | 0.015 |
| candidate_weight_ratio | 0.010 |
| pallet_slack | 0.008 |
| candidate_prev_end_city | 0.005 |
| hours_since_candidate_prev_end | 0.004 |
| candidate_km_month_to_date | 0.004 |

## Ograničenja i oprez

- **Podaci su sintetički**; pravila (paletna mesta, meka nosivost, preklapanje tura, izbor zamene po kilometraži, nasumične izmene) su ugrađena u generator, pa model „otkriva“ ono što je u njega uneto.
- Test je kratak vremenski period (poslednjih 20% dana), pa su procene nesigurne; nema ponavljanja podele ni intervala poverenja. Validacioni skup je još kraći (poslednjih 20% treninga).
- Važnost atributa je samo orijentacija; korelirani atributi (npr. težina i broj paleta, kamion i vozač, kilometraža kamiona i vozača) dele važnost.
- Model pokazuje povezanost, ne uzročnost.
- Hiperparametri su mali i fiksni (numTrees = 50, maxDepth = 8, local[2], 8 GB RAM) i nisu podešavani osim izbora između dva tipa modela.
- Kilometraža kamiona i vozača je u sintetičkim podacima ista (jedan vozač po kamionu); u stvarnim podacima se razlikuje.
- Prag odluke je podrazumevan (0.5); za M1 se može menjati zavisno od cene propuštene izmene.
