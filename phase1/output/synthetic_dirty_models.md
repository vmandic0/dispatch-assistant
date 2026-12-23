# Modeli M1 i M2: synthetic_dirty

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Efekti koje modeli pronalaze (npr. veza težine i izmene, uticaj opterećenja dana, zamena kamiona koji je preopterećen) **ugrađeni su u generator podataka**. Zato metrike ne govore ništa o stvarnim turama. Njihova svrha je da pokažu da pipeline radi od učitavanja do evaluacije; prave brojke dolaze tek sa pravim podacima.

Izvor: `data/synthetic/tours_dirty.csv`; redova posle čišćenja: 9010.

## Podela podataka

Podela je **vremenska**: prvih 80% datuma je trening (584 dana, do 2025-11-12, 7320 tura), poslednjih 20% je test (146 dana, 1690 tura).

Razlog: model će se koristiti da predviđa buduće ture na osnovu prošlih. Nasumična podela bi mešala dane, pa bi model u treningu video ture iz istih dana (i iste nedelje i meseca) koje kasnije ocenjuje. Tako bi informacija iz budućnosti curila u trening i metrike bi bile preoptimistične.

Udeo izmena: trening 20.2%, test 18.7%.

## Prediktori

Samo ono što je poznato kad naručilac pošalje turu: `dest_city`, `client_truck`, `client_driver`, `distance_km`, `n_stops`, `weight_kg`, `pallets`, `planned_departure_h`, `est_duration_h`, `day_of_week`, `month`, `day_tours`. Ishodi (`final_truck`, `final_driver`, `changed`) nisu prediktori. `day_tours` je broj tura tog dana (posle uklanjanja duplikata, pre ostalog čišćenja).

**Otvoreno pitanje za stvarne podatke:** kolona `is_double` (tura je druga tura istog kamiona u danu) nije korišćena kao prediktor, jer ne znamo da li je poznata u trenutku objave ture. Ona zavisi od konačne dodele, pa bi mogla da otkrije ishod.

Sve transformacije (StringIndexer sa `handleInvalid="keep"`, OneHotEncoder, Imputer, VectorAssembler) su u jednom `ml.Pipeline`-u koji se fituje samo na treningu.

## M1: da li će tura biti izmenjena

Metrike na testu; klasa „izmenjeno“ je pozitivna klasa.

| model | roc_auc | pr_auc | precision | recall | f1 | accuracy |
|---|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | 0.000 | 0.000 | 0.000 | 0.813 |
| m1_logreg | 0.686 | 0.346 | 0.313 | 0.554 | 0.400 | 0.689 |
| m1_rf | 0.703 | 0.383 | 0.355 | 0.468 | 0.404 | 0.741 |

**Zašto accuracy zavara:** klase su neuravnotežene, pa baseline koji uvek kaže „nije izmenjeno“ ima accuracy 0.813, a recall 0.000: ne pronalazi nijednu izmenu. Zato su glavne metrike PR-AUC, recall i F1 za klasu „izmenjeno“. ROC-AUC baseline-a je 0.5 po definiciji (konstantan rezultat). LogisticRegression i RandomForest koriste težine klasa (`weightCol`).

Metrike na treningu (za poređenje i proveru prenaučenosti):

| model | roc_auc | pr_auc | precision | recall | f1 | accuracy |
|---|---|---|---|---|---|---|
| m1_baseline_never_changed | - | - | 0.000 | 0.000 | 0.000 | 0.798 |
| m1_logreg | 0.711 | 0.412 | 0.330 | 0.637 | 0.434 | 0.666 |
| m1_rf | 0.816 | 0.574 | 0.450 | 0.673 | 0.539 | 0.768 |

### Matrica konfuzije na testu: m1_rf

|  | predviđeno: ne | predviđeno: da |
|---|---|---|
| stvarno: ne | 1105 | 269 |
| stvarno: da | 168 | 148 |

### Propuštene izmene (false negative), model m1_rf

Udeo stvarnih izmena koje model nije prepoznao, po grupama (test):

| feature | category | positives | false_negatives | miss_rate |
|---|---|---|---|---|
| day_of_week | 0 | 61 | 34 | 0.557 |
| day_of_week | 1 | 58 | 32 | 0.552 |
| day_of_week | 2 | 59 | 33 | 0.559 |
| day_of_week | 3 | 38 | 21 | 0.553 |
| day_of_week | 4 | 56 | 23 | 0.411 |
| day_of_week | 5 | 44 | 25 | 0.568 |
| day_tours | 1: do 11 | 108 | 76 | 0.704 |
| day_tours | 2: 12-14 | 158 | 77 | 0.487 |
| day_tours | 3: 15+ | 50 | 15 | 0.300 |
| distance_km | 1: <50 | 31 | 23 | 0.742 |
| distance_km | 2: 50-150 | 115 | 62 | 0.539 |
| distance_km | 3: 150-250 | 109 | 60 | 0.550 |
| distance_km | 4: >250 | 61 | 23 | 0.377 |
| weight_kg | 1: <= 7152 | 57 | 48 | 0.842 |
| weight_kg | 2: <= 9297 | 75 | 45 | 0.600 |
| weight_kg | 3: <= 11514 | 90 | 41 | 0.456 |
| weight_kg | 4: > 11514 | 94 | 34 | 0.362 |

## M2: koji će kamion biti konačno dodeljen

| model | accuracy | weighted_f1 | top3_accuracy | accuracy_changed_only | top3_accuracy_changed_only |
|---|---|---|---|---|---|
| m2_baseline_client_truck | 0.813 | 0.813 | - | 0.000 | - |
| m2_baseline_dest_mode | 0.099 | 0.067 | - | 0.117 | - |
| m2_logreg | 0.814 | 0.813 | 0.891 | 0.003 | 0.418 |
| m2_rf | 0.800 | 0.794 | 0.870 | 0.016 | 0.380 |

Kolone `*_changed_only` su računate samo nad turama gde je konačni kamion različit od kamiona naručioca (`changed = True`); tu se model zaista dokazuje, jer baseline „isti kamion“ tu nikad ne pogađa. Top-3 tačnost: da li je pravi kamion među tri najverovatnija (baseline-ovi daju samo jedan odgovor, pa nemaju top-3).

Najbolji model (m2_logreg) ima tačnost 0.814, baseline „isti kamion“ 0.813 (razlika +0.001); po tačnosti model je praktično isti kao baseline (razlika manja od 0.01). Nad turama gde je dodela izmenjena tačnost modela je 0.003.

Metrike na treningu:

| model | accuracy | weighted_f1 |
|---|---|---|
| m2_baseline_client_truck | 0.798 | 0.797 |
| m2_baseline_dest_mode | 0.118 | 0.080 |
| m2_logreg | 0.802 | 0.800 |
| m2_rf | 0.786 | 0.780 |

### 10 najčešćih grešaka (kamion naručioca → pogrešno predviđen kamion), model m2_logreg

Parovi gde je predviđeni kamion isti kao kamion naručioca znače propuštenu zamenu: model je ostavio dodelu naručioca, a konačni kamion je bio drugi.

| client_truck | pred_truck | count |
|---|---|---|
| T05 | T05 | 38 |
| T01 | T01 | 36 |
| T02 | T02 | 36 |
| T03 | T03 | 31 |
| T09 | T09 | 29 |
| T11 | T11 | 23 |
| T15 | T15 | 23 |
| T06 | T06 | 22 |
| T07 | T07 | 13 |
| T16 | T16 | 11 |

### Tačnost po destinaciji (test), model m2_logreg

| dest_city | n_tours | accuracy |
|---|---|---|
| Pancevo | 118 | 0.814 |
| Sombor | 106 | 0.821 |
| Valjevo | 106 | 0.811 |
| Kraljevo | 102 | 0.843 |
| Leskovac | 99 | 0.838 |
| Uzice | 98 | 0.755 |
| Novi Sad | 97 | 0.845 |
| Subotica | 93 | 0.860 |
| Sabac | 92 | 0.772 |
| Zrenjanin | 92 | 0.804 |
| Pozarevac | 90 | 0.867 |
| Vranje | 90 | 0.833 |
| Krupanj | 89 | 0.764 |
| Smederevo | 89 | 0.775 |
| Kragujevac | 86 | 0.814 |
| Cacak | 85 | 0.788 |
| Nis | 81 | 0.778 |
| Beograd | 77 | 0.857 |

## Važnost atributa (random forest, orijentaciono)

Zbir važnosti po izvornom atributu. Pokazuje šta je model koristio, a ne šta uzrokuje izmenu.

**M1:**

| atribut | važnost |
|---|---|
| planned_departure_h | 0.296 |
| day_tours | 0.126 |
| client_driver | 0.107 |
| client_truck | 0.093 |
| weight_kg | 0.086 |
| pallets | 0.081 |
| dest_city | 0.064 |
| month | 0.042 |
| est_duration_h | 0.034 |
| distance_km | 0.030 |

**M2:**

| atribut | važnost |
|---|---|
| client_driver | 0.534 |
| client_truck | 0.405 |
| pallets | 0.017 |
| dest_city | 0.008 |
| weight_kg | 0.008 |
| planned_departure_h | 0.008 |
| day_tours | 0.006 |
| est_duration_h | 0.003 |
| month | 0.003 |
| distance_km | 0.003 |

## Ograničenja i oprez

- **Podaci su sintetički**; pravila (težina, preklapanje tura, nasumične izmene) su ugrađena u generator, pa model „otkriva“ ono što je u njega uneto.
- Test je kratak vremenski period (poslednjih 20% dana), pa su procene nesigurne; nema ponavljanja podele ni intervala poverenja.
- Važnost atributa je samo orijentacija; korelirani atributi (npr. težina i broj paleta, kamion i vozač) dele važnost, a velike OneHot grupe se sabiraju.
- Model pokazuje povezanost, ne uzročnost.
- Hiperparametri su mali i fiksni (numTrees = 50, maxDepth = 8, local[2], 8 GB RAM) i nisu podešavani na posebnom validacionom skupu.
- Prag odluke je podrazumevan (0.5); za M1 se može menjati zavisno od cene propuštene izmene.
