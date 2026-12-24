# Modeli M1, M2, M2b i M3: synthetic_dirty

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Efekti koje modeli pronalaze (veza težine i izmene, uticaj opterećenja dana, paletna mesta, ravnomerna kilometraža) **ugrađeni su u generator podataka**. Zato metrike ne govore ništa o stvarnim turama. Njihova svrha je da pokažu da pipeline radi od učitavanja do evaluacije; prave brojke dolaze tek sa pravim podacima.

Izvor: `data/synthetic/tours_dirty.csv`; redova posle čišćenja: 8952.

## Podela podataka i izbor modela

Podela je **vremenska**: prvih 80% datuma je trening (584 dana, do 2025-11-12, 7272 tura), poslednjih 20% je test (146 dana, 1680 tura).

Razlog: model će se koristiti da predviđa buduće ture na osnovu prošlih. Nasumična podela bi mešala dane, pa bi model u treningu video ture iz istih dana (i iste nedelje i meseca) koje kasnije ocenjuje. Tako bi informacija iz budućnosti curila u trening i metrike bi bile preoptimistične.

**Izbor modela** (LogisticRegression ili RandomForest) radi se po **validaciji**: poslednjih 20% datuma treninga. Izabrani i ostali kandidati se zatim ponovo fituju na celom treningu, a test se računa tek posle izbora, pa nije korišćen za odlučivanje. Kriterijum: PR-AUC za M1, weighted F1 za M2 i M2b.

Udeo izmena: trening 21.1%, test 18.3%.

## Prediktori

**v1:** `dest_city`, `client_truck`, `client_driver`, `distance_km`, `n_stops`, `weight_kg`, `pallets`, `planned_departure_h`, `est_duration_h`, `day_of_week`, `month`, `day_tours`. `day_tours` je broj tura tog dana (posle uklanjanja duplikata, pre ostalog čišćenja).

**v2** = v1 + atributi iz pravila dodele: `pallet_ratio`, `pallet_overflow`, `weight_ratio`, `client_truck_tours_that_day`, `overlaps_other_client_tour`, `prev_end_hours`, `truck_km_month_to_date`, `truck_km_vs_fleet_mean`, `driver_km_month_to_date`, `prev_end_city`. Računaju se samo iz dodele naručioca i iz **konačnih dodela prethodnih dana**; ishod tekuće ili budućih tura nikad ne ulazi (to proverava poseban test).

Ishodi (`final_truck`, `final_driver`, `changed`) nisu prediktori. **Otvoreno pitanje za stvarne podatke:** kolona `is_double` nije korišćena, jer ne znamo da li je poznata u trenutku objave ture; ona zavisi od konačne dodele, pa bi mogla da otkrije ishod.

**Drugo otvoreno pitanje:** `day_tours`, `client_truck_tours_that_day` i `overlaps_other_client_tour` pretpostavljaju da su sve ture tog dana poznate pre podele. Ako ture stižu u talasima i deli se posle svakog, ovi atributi smeju da koriste samo dotad pristigle ture.

Sve transformacije (StringIndexer sa `handleInvalid="keep"`, OneHotEncoder, Imputer, VectorAssembler) su u jednom `ml.Pipeline`-u koji se fituje samo na treningu.

## v1 atributi naspram v2 atributa (test)

**Napomena:** v2 atributi prate pravila dodele koja su **ugrađena u generator** (paletna mesta, izbor zamene po kilometraži), pa je poboljšanje očekivano. Ono dokazuje da atributi hvataju pravila, a ne da bi isto važilo na stvarnim podacima.

- M1 (pr_auc): 0.307 → 0.571, sa v2 bolje.
- M2 (accuracy): 0.817 → 0.817, sa v2 praktično bez promene.
- M2b (accuracy): 0.166 → 0.094, sa v2 lošije.

Za M2, M2b očekivano poboljšanje **nije** dobijeno. Moguće objašnjenje (nije provereno): atributi v2 opisuju samo kamion naručioca, a za izbor zamene trebaju podaci o svakom kandidatu (da li je slobodan, koliko ima km); takav pristup je M3 (odeljak niže). Uz to je validacioni skup za M2b mali, pa je izbor modela nesiguran.

**M1** (klasa „izmenjeno“):

| model | atributi | izabrano po validaciji | pr_auc | recall | f1 |
|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | - | 0.000 | 0.000 |
| m1_rf_v1 | v1 | rf | 0.307 | 0.354 | 0.313 |
| m1_rf_v2 | v2 | rf | 0.571 | 0.455 | 0.520 |

**M2** (konačni kamion, sve ture):

| model | atributi | izabrano po validaciji | accuracy | top3_accuracy | accuracy_changed_only |
|---|---|---|---|---|---|
| m2_baseline_client_truck | - | - | 0.817 | - | 0.000 |
| m2_baseline_dest_mode | - | - | 0.064 | - | 0.052 |
| m2_logreg_v1 | v1 | logreg | 0.817 | 0.862 | 0.000 |
| m2_logreg_v2 | v2 | logreg | 0.817 | 0.858 | 0.000 |

**M2b** (konačni kamion, samo ture sa `changed = True`; verovatnoća kamiona naručioca je isključena, jer se konačni kamion tada sigurno razlikuje od njega):

| model | atributi | izabrano po validaciji | accuracy | top3_accuracy |
|---|---|---|---|---|
| m2b_baseline_client_truck | - | - | 0.000 | - |
| m2b_baseline_dest_mode | - | - | 0.084 | - |
| m2b_rf_v1 | v1 | rf | 0.166 | 0.435 |
| m2b_logreg_v2 | v2 | logreg | 0.094 | 0.331 |

## Izbor po validaciji

**M1:**

| model | atributi | pr_auc (validacija) | izabran |
|---|---|---|---|
| m1_logreg_v1 | v1 | 0.299 |  |
| m1_rf_v1 | v1 | 0.318 | da |
| m1_logreg_v2 | v2 | 0.563 |  |
| m1_rf_v2 | v2 | 0.567 | da |

**M2:**

| model | atributi | weighted_f1 (validacija) | izabran |
|---|---|---|---|
| m2_logreg_v1 | v1 | 0.767 | da |
| m2_rf_v1 | v1 | 0.766 |  |
| m2_logreg_v2 | v2 | 0.767 | da |
| m2_rf_v2 | v2 | 0.767 |  |

**M2b:**

| model | atributi | weighted_f1 (validacija) | izabran |
|---|---|---|---|
| m2b_logreg_v1 | v1 | 0.127 |  |
| m2b_rf_v1 | v1 | 0.137 | da |
| m2b_logreg_v2 | v2 | 0.132 | da |
| m2b_rf_v2 | v2 | 0.124 |  |

## M1: detalji (v2, test)

| model | roc_auc | pr_auc | precision | recall | f1 | accuracy |
|---|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | 0.000 | 0.000 | 0.000 | 0.817 |
| m1_logreg_v2 | 0.771 | 0.540 | 0.447 | 0.558 | 0.496 | 0.792 |
| m1_rf_v2 | 0.776 | 0.571 | 0.609 | 0.455 | 0.520 | 0.846 |

**Zašto accuracy zavara:** klase su neuravnotežene, pa baseline koji uvek kaže „nije izmenjeno“ ima accuracy 0.817, a recall 0.000: ne pronalazi nijednu izmenu. Zato su glavne metrike PR-AUC, recall i F1 za klasu „izmenjeno“. LogisticRegression i RandomForest koriste težine klasa.

### Matrica konfuzije na testu: m1_rf_v2

|  | predviđeno: ne | predviđeno: da |
|---|---|---|
| stvarno: ne | 1282 | 90 |
| stvarno: da | 168 | 140 |

### Propuštene izmene (false negative), model m1_rf_v2

Udeo stvarnih izmena koje model nije prepoznao, po grupama (test):

| feature | category | positives | false_negatives | miss_rate |
|---|---|---|---|---|
| day_of_week | 0 | 37 | 20 | 0.540 |
| day_of_week | 1 | 41 | 22 | 0.537 |
| day_of_week | 2 | 56 | 36 | 0.643 |
| day_of_week | 3 | 59 | 29 | 0.491 |
| day_of_week | 4 | 58 | 36 | 0.621 |
| day_of_week | 5 | 57 | 25 | 0.439 |
| day_tours | 1: do 11 | 104 | 57 | 0.548 |
| day_tours | 2: 12-14 | 132 | 73 | 0.553 |
| day_tours | 3: 15+ | 72 | 38 | 0.528 |
| distance_km | 1: <50 | 31 | 17 | 0.548 |
| distance_km | 2: 50-150 | 101 | 49 | 0.485 |
| distance_km | 3: 150-250 | 98 | 58 | 0.592 |
| distance_km | 4: >250 | 78 | 44 | 0.564 |
| weight_kg | 1: <= 4532 | 74 | 44 | 0.595 |
| weight_kg | 2: <= 5877 | 56 | 29 | 0.518 |
| weight_kg | 3: <= 7364 | 78 | 47 | 0.603 |
| weight_kg | 4: > 7364 | 100 | 48 | 0.480 |

## M2: detalji (v2, test)

| model | accuracy | weighted_f1 | top3_accuracy | accuracy_changed_only | top3_accuracy_changed_only |
|---|---|---|---|---|---|
| m2_baseline_client_truck | 0.817 | 0.815 | - | 0.000 | - |
| m2_baseline_dest_mode | 0.064 | 0.050 | - | 0.052 | - |
| m2_logreg_v2 | 0.817 | 0.815 | 0.858 | 0.000 | 0.227 |
| m2_rf_v2 | 0.817 | 0.815 | 0.861 | 0.000 | 0.240 |

Kolone `*_changed_only` su računate samo nad turama gde je konačni kamion različit od kamiona naručioca; tu se model zaista dokazuje, jer baseline „isti kamion“ tu nikad ne pogađa. Baseline-ovi daju samo jedan odgovor, pa nemaju top-3.

Najbolji model (m2_logreg_v2) ima tačnost 0.817, baseline „isti kamion“ 0.817 (razlika +0.000); po tačnosti model je praktično isti kao baseline (razlika manja od 0.01). Nad turama gde je dodela izmenjena tačnost modela je 0.000.

### 10 najčešćih grešaka (kamion naručioca → pogrešno predviđen kamion), model m2_logreg_v2

Parovi gde je predviđeni kamion isti kao kamion naručioca znače propuštenu zamenu: model je ostavio dodelu naručioca, a konačni kamion je bio drugi.

| client_truck | pred_truck | count |
|---|---|---|
| T06 | T06 | 26 |
| T11 | T11 | 26 |
| T03 | T03 | 22 |
| T16 | T16 | 22 |
| T02 | T02 | 20 |
| T07 | T07 | 20 |
| T08 | T08 | 20 |
| T05 | T05 | 19 |
| T15 | T15 | 19 |
| T01 | T01 | 17 |

### Tačnost po destinaciji (test), model m2_logreg_v2

| dest_city | n_tours | accuracy |
|---|---|---|
| Sombor | 112 | 0.795 |
| Smederevo | 107 | 0.794 |
| Subotica | 105 | 0.848 |
| Vranje | 105 | 0.809 |
| Krupanj | 103 | 0.825 |
| Zrenjanin | 100 | 0.840 |
| Nis | 98 | 0.755 |
| Kraljevo | 94 | 0.798 |
| Cacak | 91 | 0.890 |
| Pozarevac | 91 | 0.835 |
| Valjevo | 91 | 0.868 |
| Beograd | 90 | 0.811 |
| Novi Sad | 90 | 0.867 |
| Sabac | 88 | 0.807 |
| Leskovac | 83 | 0.651 |
| Pancevo | 83 | 0.819 |
| Uzice | 78 | 0.821 |
| Kragujevac | 71 | 0.873 |

## M2b: detalji (v2, test)

| model | accuracy | weighted_f1 | top3_accuracy |
|---|---|---|---|
| m2b_baseline_client_truck | 0.000 | 0.000 | - |
| m2b_baseline_dest_mode | 0.084 | 0.048 | - |
| m2b_logreg_v2 | 0.094 | 0.087 | 0.331 |
| m2b_rf_v2 | 0.133 | 0.115 | 0.464 |

### 10 najčešćih grešaka, model m2b_logreg_v2

| client_truck | pred_truck | count |
|---|---|---|
| T16 | T10 | 9 |
| T05 | T06 | 8 |
| T06 | T12 | 7 |
| T11 | T10 | 7 |
| T13 | T10 | 6 |
| T03 | T04 | 5 |
| T04 | T14 | 5 |
| T06 | T07 | 5 |
| T07 | T10 | 5 |
| T08 | T04 | 5 |

## Važnost atributa (random forest, v2, orijentaciono)

Zbir važnosti po izvornom atributu. Pokazuje šta je model koristio, a ne šta uzrokuje izmenu.

**M1:**

| atribut | važnost |
|---|---|
| overlaps_other_client_tour | 0.314 |
| planned_departure_h | 0.106 |
| client_truck_tours_that_day | 0.081 |
| pallet_ratio | 0.053 |
| pallet_overflow | 0.050 |
| day_tours | 0.040 |
| weight_ratio | 0.036 |
| truck_km_vs_fleet_mean | 0.035 |
| dest_city | 0.031 |
| prev_end_hours | 0.031 |

**M2:**

| atribut | važnost |
|---|---|
| client_driver | 0.456 |
| client_truck | 0.455 |
| overlaps_other_client_tour | 0.010 |
| dest_city | 0.009 |
| prev_end_city | 0.009 |
| planned_departure_h | 0.005 |
| weight_kg | 0.005 |
| pallet_ratio | 0.005 |
| pallets | 0.005 |
| weight_ratio | 0.004 |

## M3: rangiranje kandidata (tura x kamion)

Za svaku turu pravi se red po kamionu; oznaka je `kamion == final_truck`. **Tvrdo pravilo** (`pallets > pallet_spots`) izbacilo je 13864 od 143232 parova (9.7%); konačni kamion je izbačen kod 0 tura.

Atributi kandidata: `pallet_slack`, `candidate_weight_ratio`, `is_client_truck`, `candidate_client_tours_that_day`, `candidate_overlaps_client_tour`, `candidate_km_month_to_date`, `candidate_km_vs_fleet_mean`, `hours_since_candidate_prev_end`, `candidate_pallet_rank`, `candidate_prev_end_city`. Računaju se samo iz dodele naručioca tog dana i konačnih dodela prethodnih dana (poseban test).

Evaluacija je **po turi, samo nad izmenjenim turama i bez kamiona naručioca** (test: 308 tura, validacija: 351). Izjednačeni kandidati dele mesta (očekivana vrednost pri nasumičnom redosledu). Varijante `_all` treniraju nad parovima svih tura, a `_changed` samo nad izmenjenim bez kamiona naručioca.

### Test: pravila (baseline) i modeli

| model ili pravilo | top1 | top3 | mrr |
|---|---|---|---|
| m3_rule_random | 0.081 | 0.243 | 0.251 |
| m3_rule_fewest_spots | 0.146 | 0.439 | 0.357 |
| m3_rule_least_km | 0.226 | 0.546 | 0.437 |
| m3_rule_fewest_spots_then_km | 0.346 | 0.560 | 0.507 |
| m3_logreg_all | 0.328 | 0.636 | 0.511 |
| m3_logreg_changed | 0.328 | 0.604 | 0.515 |
| m3_rf_all | 0.354 | 0.588 | 0.523 |
| m3_rf_changed | 0.312 | 0.591 | 0.498 |

### Validacija (po MRR je izabran `m3_logreg_changed`)

| model ili pravilo | top1 | top3 | mrr |
|---|---|---|---|
| m3_rule_random | 0.078 | 0.234 | 0.245 |
| m3_rule_fewest_spots | 0.148 | 0.445 | 0.360 |
| m3_rule_least_km | 0.189 | 0.460 | 0.388 |
| m3_rule_fewest_spots_then_km | 0.314 | 0.537 | 0.486 |
| m3_logreg_all | 0.288 | 0.575 | 0.479 |
| m3_logreg_changed | 0.288 | 0.581 | 0.480 |
| m3_rf_all | 0.276 | 0.544 | 0.468 |
| m3_rf_changed | 0.268 | 0.567 | 0.468 |

Izabrani model ima MRR 0.515, a najbolje pravilo na testu (`m3_rule_fewest_spots_then_km`) 0.507 (razlika +0.008): model je praktično isti kao najbolje pravilo. Za poređenje, M2b (m2b_logreg_v2) na istom testu ima top-3 0.331, a M3 0.604 (M3 uz to ne razmatra kandidate koji ne primaju palete).

**Napomena:** pravila dodele u generatoru (paletna mesta, izbor zamene po mestima i kilometraži, slobodan kamion) prave ovakav rezultat očekivanim: atributi i pravila-baseline-ovi opisuju upravo ono po čemu generator bira. Na pravim podacima sve se mora ponovo proveriti.

### Važnost atributa (m3_rf_changed, orijentaciono)

| atribut | važnost |
|---|---|
| candidate_pallet_rank | 0.284 |
| candidate_km_vs_fleet_mean | 0.265 |
| candidate_weight_ratio | 0.100 |
| candidate_overlaps_client_tour | 0.078 |
| candidate_prev_end_city | 0.068 |
| pallet_slack | 0.065 |
| hours_since_candidate_prev_end | 0.048 |
| candidate_client_tours_that_day | 0.048 |
| candidate_km_month_to_date | 0.044 |
| is_client_truck | 0.000 |

## Ograničenja i oprez

- **Podaci su sintetički**; pravila (paletna mesta, meka nosivost, preklapanje tura, izbor zamene po kilometraži, nasumične izmene) su ugrađena u generator, pa model „otkriva“ ono što je u njega uneto.
- Test je kratak vremenski period (poslednjih 20% dana), pa su procene nesigurne; nema ponavljanja podele ni intervala poverenja. Validacioni skup je još kraći (poslednjih 20% treninga).
- Važnost atributa je samo orijentacija; korelirani atributi (npr. težina i broj paleta, kamion i vozač, kilometraža kamiona i vozača) dele važnost.
- Model pokazuje povezanost, ne uzročnost.
- Hiperparametri su mali i fiksni (numTrees = 50, maxDepth = 8, local[2], 8 GB RAM) i nisu podešavani osim izbora između dva tipa modela.
- Kilometraža kamiona i vozača je u sintetičkim podacima ista (jedan vozač po kamionu); u stvarnim podacima se razlikuje.
- Prag odluke je podrazumevan (0.5); za M1 se može menjati zavisno od cene propuštene izmene.
