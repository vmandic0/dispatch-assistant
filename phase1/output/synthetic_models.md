# Modeli M1 i M2: synthetic

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Efekti koje modeli pronalaze (npr. veza težine i izmene, uticaj opterećenja dana, zamena kamiona koji je preopterećen) **ugrađeni su u generator podataka**. Zato metrike ne govore ništa o stvarnim turama. Njihova svrha je da pokažu da pipeline radi od učitavanja do evaluacije; prave brojke dolaze tek sa pravim podacima.

Izvor: `data/synthetic/tours.csv`; redova posle čišćenja: 9309.

## Podela podataka

Podela je **vremenska**: prvih 80% datuma je trening (584 dana, do 2025-11-12, 7565 tura), poslednjih 20% je test (146 dana, 1744 tura).

Razlog: model će se koristiti da predviđa buduće ture na osnovu prošlih. Nasumična podela bi mešala dane, pa bi model u treningu video ture iz istih dana (i iste nedelje i meseca) koje kasnije ocenjuje. Tako bi informacija iz budućnosti curila u trening i metrike bi bile preoptimistične.

Udeo izmena: trening 20.2%, test 18.9%.

## Prediktori

Samo ono što je poznato kad naručilac pošalje turu: `dest_city`, `client_truck`, `client_driver`, `distance_km`, `n_stops`, `weight_kg`, `pallets`, `planned_departure_h`, `est_duration_h`, `day_of_week`, `month`, `day_tours`. Ishodi (`final_truck`, `final_driver`, `changed`) nisu prediktori. `day_tours` je broj tura tog dana (posle uklanjanja duplikata, pre ostalog čišćenja).

**Otvoreno pitanje za stvarne podatke:** kolona `is_double` (tura je druga tura istog kamiona u danu) nije korišćena kao prediktor, jer ne znamo da li je poznata u trenutku objave ture. Ona zavisi od konačne dodele, pa bi mogla da otkrije ishod.

Sve transformacije (StringIndexer sa `handleInvalid="keep"`, OneHotEncoder, Imputer, VectorAssembler) su u jednom `ml.Pipeline`-u koji se fituje samo na treningu.

## M1: da li će tura biti izmenjena

Metrike na testu; klasa „izmenjeno“ je pozitivna klasa.

| model | roc_auc | pr_auc | precision | recall | f1 | accuracy |
|---|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | 0.000 | 0.000 | 0.000 | 0.811 |
| m1_logreg | 0.688 | 0.349 | 0.323 | 0.559 | 0.409 | 0.696 |
| m1_rf | 0.707 | 0.389 | 0.344 | 0.486 | 0.403 | 0.728 |

**Zašto accuracy zavara:** klase su neuravnotežene, pa baseline koji uvek kaže „nije izmenjeno“ ima accuracy 0.811, a recall 0.000: ne pronalazi nijednu izmenu. Zato su glavne metrike PR-AUC, recall i F1 za klasu „izmenjeno“. ROC-AUC baseline-a je 0.5 po definiciji (konstantan rezultat). LogisticRegression i RandomForest koriste težine klasa (`weightCol`).

Metrike na treningu (za poređenje i proveru prenaučenosti):

| model | roc_auc | pr_auc | precision | recall | f1 | accuracy |
|---|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | 0.000 | 0.000 | 0.000 | 0.798 |
| m1_logreg | 0.712 | 0.412 | 0.332 | 0.645 | 0.439 | 0.667 |
| m1_rf | 0.816 | 0.578 | 0.440 | 0.671 | 0.531 | 0.761 |

### Matrica konfuzije na testu: m1_rf

|  | predviđeno: ne | predviđeno: da |
|---|---|---|
| stvarno: ne | 1110 | 305 |
| stvarno: da | 169 | 160 |

### Propuštene izmene (false negative), model m1_rf

Udeo stvarnih izmena koje model nije prepoznao, po grupama (test):

| feature | category | positives | false_negatives | miss_rate |
|---|---|---|---|---|
| day_of_week | 0 | 63 | 38 | 0.603 |
| day_of_week | 1 | 60 | 32 | 0.533 |
| day_of_week | 2 | 61 | 33 | 0.541 |
| day_of_week | 3 | 40 | 18 | 0.450 |
| day_of_week | 4 | 57 | 23 | 0.404 |
| day_of_week | 5 | 48 | 25 | 0.521 |
| day_tours | 1: do 11 | 115 | 80 | 0.696 |
| day_tours | 2: 12-14 | 163 | 74 | 0.454 |
| day_tours | 3: 15+ | 51 | 15 | 0.294 |
| distance_km | 1: <50 | 32 | 23 | 0.719 |
| distance_km | 2: 50-150 | 118 | 60 | 0.508 |
| distance_km | 3: 150-250 | 117 | 59 | 0.504 |
| distance_km | 4: >250 | 62 | 27 | 0.435 |
| weight_kg | 1: <= 7115 | 58 | 48 | 0.828 |
| weight_kg | 2: <= 9284 | 78 | 44 | 0.564 |
| weight_kg | 3: <= 11472 | 94 | 43 | 0.457 |
| weight_kg | 4: > 11472 | 99 | 34 | 0.343 |

## M2: koji će kamion biti konačno dodeljen

| model | accuracy | weighted_f1 | top3_accuracy | accuracy_changed_only | top3_accuracy_changed_only |
|---|---|---|---|---|---|
| m2_baseline_client_truck | 0.811 | 0.811 | - | 0.000 | - |
| m2_baseline_dest_mode | 0.095 | 0.068 | - | 0.106 | - |
| m2_logreg | 0.812 | 0.812 | 0.893 | 0.006 | 0.435 |
| m2_rf | 0.811 | 0.808 | 0.882 | 0.033 | 0.374 |

Kolone `*_changed_only` su računate samo nad turama gde je konačni kamion različit od kamiona naručioca (`changed = True`); tu se model zaista dokazuje, jer baseline „isti kamion“ tu nikad ne pogađa. Top-3 tačnost: da li je pravi kamion među tri najverovatnija (baseline-ovi daju samo jedan odgovor, pa nemaju top-3).

Najbolji model (m2_logreg) ima tačnost 0.812, baseline „isti kamion“ 0.811 (razlika +0.001); po tačnosti model je praktično isti kao baseline (razlika manja od 0.01). Nad turama gde je dodela izmenjena tačnost modela je 0.006.

Metrike na treningu:

| model | accuracy | weighted_f1 |
|---|---|---|
| m2_baseline_client_truck | 0.798 | 0.797 |
| m2_baseline_dest_mode | 0.117 | 0.085 |
| m2_logreg | 0.801 | 0.799 |
| m2_rf | 0.794 | 0.789 |

### 10 najčešćih grešaka (kamion naručioca → pogrešno predviđen kamion), model m2_logreg

Parovi gde je predviđeni kamion isti kao kamion naručioca znače propuštenu zamenu: model je ostavio dodelu naručioca, a konačni kamion je bio drugi.

| client_truck | pred_truck | count |
|---|---|---|
| T05 | T05 | 39 |
| T01 | T01 | 38 |
| T02 | T02 | 37 |
| T03 | T03 | 32 |
| T09 | T09 | 30 |
| T11 | T11 | 25 |
| T15 | T15 | 25 |
| T06 | T06 | 24 |
| T07 | T07 | 13 |
| T16 | T16 | 11 |

### Tačnost po destinaciji (test), model m2_logreg

| dest_city | n_tours | accuracy |
|---|---|---|
| Pancevo | 122 | 0.820 |
| Valjevo | 111 | 0.820 |
| Sombor | 108 | 0.824 |
| Kraljevo | 105 | 0.838 |
| Uzice | 103 | 0.757 |
| Novi Sad | 101 | 0.842 |
| Leskovac | 100 | 0.840 |
| Subotica | 98 | 0.837 |
| Pozarevac | 94 | 0.851 |
| Vranje | 94 | 0.830 |
| Zrenjanin | 94 | 0.808 |
| Sabac | 93 | 0.774 |
| Kragujevac | 90 | 0.822 |
| Krupanj | 90 | 0.756 |
| Smederevo | 90 | 0.778 |
| Cacak | 88 | 0.795 |
| Nis | 82 | 0.768 |
| Beograd | 81 | 0.852 |

## Važnost atributa (random forest, orijentaciono)

Zbir važnosti po izvornom atributu. Pokazuje šta je model koristio, a ne šta uzrokuje izmenu.

**M1:**

| atribut | važnost |
|---|---|
| planned_departure_h | 0.319 |
| day_tours | 0.114 |
| client_driver | 0.102 |
| client_truck | 0.088 |
| pallets | 0.087 |
| weight_kg | 0.078 |
| dest_city | 0.059 |
| month | 0.041 |
| est_duration_h | 0.039 |
| distance_km | 0.035 |

**M2:**

| atribut | važnost |
|---|---|
| client_driver | 0.505 |
| client_truck | 0.433 |
| pallets | 0.015 |
| weight_kg | 0.010 |
| dest_city | 0.008 |
| planned_departure_h | 0.008 |
| day_tours | 0.005 |
| est_duration_h | 0.004 |
| distance_km | 0.004 |
| month | 0.003 |

## Ograničenja i oprez

- **Podaci su sintetički**; pravila (težina, preklapanje tura, nasumične izmene) su ugrađena u generator, pa model „otkriva“ ono što je u njega uneto.
- Test je kratak vremenski period (poslednjih 20% dana), pa su procene nesigurne; nema ponavljanja podele ni intervala poverenja.
- Važnost atributa je samo orijentacija; korelirani atributi (npr. težina i broj paleta, kamion i vozač) dele važnost, a velike OneHot grupe se sabiraju.
- Model pokazuje povezanost, ne uzročnost.
- Hiperparametri su mali i fiksni (numTrees = 50, maxDepth = 8, local[2], 8 GB RAM) i nisu podešavani na posebnom validacionom skupu.
- Prag odluke je podrazumevan (0.5); za M1 se može menjati zavisno od cene propuštene izmene.
