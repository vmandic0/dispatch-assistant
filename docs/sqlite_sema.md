# Šema SQLite baze za agenta

Baza se pravi sa `python prep/build_sqlite.py --tag <tag>` i čuva u `data/prep/<tag>.sqlite` (nije u repozitorijumu).
Sadrži **samo agregate i šifarnik kamiona**: nema pojedinačnih tura, vozača, adresa ni mesta stanovanja.
Kad je skup sintetički (tag `synthetic...`), **brojevi se ne odnose na stvarne ture**.

Pojmovi: *naručilac* šalje ture sa svojom dodelom kamiona (`client_truck`); *konačni kamion* (`final_truck`) je onaj posle izmena; tura je *izmenjena* kad se ta dva razlikuju. Udeli su brojevi od 0 do 1.

## tours_daily
Jedan red po danu, iz očišćenih tura.

| kolona | značenje |
|---|---|
| date | Datum utovara (YYYY-MM-DD). |
| n_tours | Broj tura tog dana. |
| n_changed | Broj izmenjenih tura tog dana. |
| change_rate | Udeo izmenjenih tura tog dana. |

## change_by_period
Udeo izmena po mesecu u godini i po danu u nedelji.

| kolona | značenje |
|---|---|
| period_type | `month` ili `day_of_week`; uvek filtrirati po ovoj koloni. |
| period | Mesec 1-12 (sve godine zajedno) ili dan u nedelji 0-6, gde je 0 ponedeljak. |
| n_tours | Broj tura u tom periodu. |
| change_rate | Udeo izmenjenih tura u tom periodu. |

## truck_swaps
Koji je kamion kojim zamenjen (samo izmenjene ture).

| kolona | značenje |
|---|---|
| client_truck | Kamion koji je dodelio naručilac. |
| final_truck | Kamion koji je turu konačno dobio. |
| n_swaps | Koliko puta se ta zamena desila. |

## route_stability
Koliko je odredišni grad vezan za jedan kamion.

| kolona | značenje |
|---|---|
| dest_city | Odredišni grad. |
| n_tours | Broj tura do tog grada. |
| top_truck | Kamion koji je najčešće vozio do tog grada (konačna dodela). |
| top_truck_share | Udeo tura do tog grada koje je vozio `top_truck`. |

## truck_load
Opterećenje po kamionu i mesecu; postoji red za svaki kamion u svakom mesecu.

| kolona | značenje |
|---|---|
| truck_id | Šifra kamiona. |
| month | Mesec (YYYY-MM). |
| n_tours | Broj tura koje je kamion konačno vozio. |
| total_km | Zbir distanci tih tura u km. |
| avg_weight_kg | Prosečna težina tih tura u kg (prazno ako kamion nije imao ture). |
| client_pallet_overflow_share | Udeo tura koje je naručilac dodelio ovom kamionu, a palete na njega ne staju (prazno ako mu ništa nije dodeljeno). |

## truck_km_month
Ravnomernost kilometraže (pravilo dodele).

| kolona | značenje |
|---|---|
| truck_id | Šifra kamiona. |
| month | Mesec (YYYY-MM). |
| total_km | Kilometri koje je kamion vozio u tom mesecu. |
| fleet_mean_km | Prosek kilometara po kamionu cele flote u tom mesecu. |
| km_vs_fleet_mean | `total_km - fleet_mean_km`; negativno znači da je kamion ispod proseka. |

Kilometri se računaju iz očišćenih tura, pa ture uklonjene čišćenjem (npr. bez težine) nisu uračunate.

## trucks
Šifarnik kamiona, bez vozača.

| kolona | značenje |
|---|---|
| truck_id | Šifra kamiona. |
| truck_type | Tip: FLAT1, FLAT2 ili FLAT3. |
| pallet_spots | Broj paletnih mesta (glavno ograničenje pri dodeli). |
| capacity_kg | Nosivost u kg (meka granica). |

## model_metrics
Metrike modela i pravila-baseline-ova.

| kolona | značenje |
|---|---|
| model | Naziv modela ili pravila, npr. `m1_rf_v2`, `m3_rule_least_km`; sufiks `_v1`/`_v2` je skup atributa. |
| task | M1 (da li će tura biti izmenjena), M2 (koji kamion), M2b (koji kamion za izmenjene ture), M3 (rangiranje kamiona za izmenjene ture). |
| metric | Naziv metrike, npr. `pr_auc`, `recall`, `top3_accuracy`, `mrr`. |
| value | Vrednost metrike (`tp`, `fp`, `fn`, `tn` su brojevi tura). |
| split | `train`, `validation` ili `test`; za ocenu modela gledati `test`. |

Model se **bira po `validation`**, a `test` služi samo za ocenu izabranog. Model sa najboljom vrednošću na testu ne mora biti izabrani.

## statistical_tests
Jedan red po statističkom testu.

| kolona | značenje |
|---|---|
| test | Naziv testa i promenljivih. |
| hypothesis | Hipoteza (H1-H5) ili „dodatno“ za istraživačke testove. |
| statistic | Vrednost test statistike, sa nazivom. |
| p_value | p-vrednost (dvostrana); sama ne govori o praktičnom značaju. |
| effect_size | Veličina efekta, sa nazivom mere. |
| interpretation | Zaključak u jednoj rečenici, na nivou 0.05. |
