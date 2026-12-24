# Šema podataka, istraživačka pitanja i hipoteze (nacrt)

Nacrt je zasnovan na izgledu portala naručioca (kartica *Izvršenje*) i na razgovoru sa dispečerom.
Stavke označene sa **(proveriti)** čekaju potvrdu.

## 1. Kontekst

- Prevoznik ima 16 kamiona; jedan vozač po kamionu (uglavnom).
- Dnevno stiže 10-20 tura (po mesecu), pa se neki kamioni koriste za duple ture.
- Naručilac unapred popuni kamion i vozača, dispečer ih prepravlja i ručno beleži u svesku, pa unosi u portal.
- Ture stižu popodne (oko 18-19 h) u više talasa; dispečer prvo zapiše sve ture, pa tek onda raspoređuje **(proveriti)**.
- Utovar i razduženje su uvek u istom magacinu (Batajnica), pa su kolone o utovaru konstantne.
- Portal čuva samo trenutno stanje (kartica *Izvršenje* prikazuje samo status „On route“); istorija mora iz sveski, mejlova i dnevnih snimaka.

### Pravila dodele (od dispečera)

1. **Paletna mesta su glavno ograničenje.** Tip kamiona određuje broj mesta: FLAT1 = 12, FLAT2 = 14, FLAT3 = 16. Tura ne može na kamion sa manje paletnih mesta nego paleta. **Nosivost je meka granica:** tolerišu se manja prekoračenja (u generatoru do 10%), a veliko prekoračenje se menja.
2. **Ravnomerna kilometraža.** Na kraju meseca kilometraža vozača i kamiona treba da bude ujednačena, pa se pri zameni daje prednost kamionu (i vozaču) sa manje pređenih km od početka meseca.
3. **Ostanak kod kuće.** Samo određeni vozači smeju da ostanu kod kuće (polje `moze_kuci`; u podacima `can_stay_home`), uz mesto stanovanja (`home_city`). Generator ovo pravilo samo beleži u šifarniku; ne utiče na dodelu tura.

## 2. Jedinica posmatranja

Jedan red = jedna tura (shipment).

## 3. Atributi

### Prediktori (poznati u trenutku dodele)
shipment_id, datum utovara, dan u nedelji, mesec, grad odredišta, distanca (km), broj istovarnih mesta, težina (kg), broj paleta, Mixed PAL, tip utovara, tip transporta, tip prikolice, planirani polazak, procenjeno trajanje, talas prijema, dupla tura.

### Ciljne promenljive
- `client_truck`: kamion koji je dodelio naručilac.
- `final_truck`: konačni kamion (dispečer).
- `changed`: da li je dispečer izmenio dodelu (`client_truck != final_truck`).

### Ishodi (NE ulaze u model kao prediktori)
Prijava, polazak, kašnjenja, kompletirana isporuka, vremena prihvatanja i komuniciranja.
**Zašto:** pune se tek posle dodele; njihovo korišćenje bi bilo curenje podataka iz budućnosti.

### Šifrarnik kamiona i vozača (popunjava dispečer)
Kamion (`trucks.csv`): truck_id, truck_type (FLAT1/FLAT2/FLAT3), pallet_spots (12/14/16), capacity_kg, driver_id, active.
Vozač (`drivers.csv`): driver_id, home_city (samo grad), can_stay_home (u sintetičkim podacima 2 od 16 vozača) **(proveriti koliko vozača i koliko često)**.

### Izvedeni atributi
- opterećenost dana (broj tura prema 16 kamiona, broj duplih tura),
- prethodna tura istog kamiona (grad poslednjeg istovara) preko prozor funkcije `lag` po kamionu; pazi na curenje podataka iz budućnosti,
- iskorišćenost nosivosti (težina / nosivost) i paletnih mesta (`pallet_ratio`, `pallet_overflow`),
- opterećenje kamiona naručioca tog dana (`client_truck_tours_that_day`, `overlaps_other_client_tour`),
- kraj prethodne ture istog kamiona (`prev_end_city`, sati od kraja) i kilometraža od početka meseca (`truck_km_month_to_date`, `truck_km_vs_fleet_mean`, `driver_km_month_to_date`).

Izvedeni atributi smeju da koriste samo dodelu naručioca i **konačne dodele prethodnih dana**; nikad podatke tekuće ili buduće ture.

## 4. Istraživačka pitanja

1. Koliki udeo dodela naručioca dispečer menja, i varira li to po mesecu i danu u nedelji?
2. Koje ture se najčešće menjaju (distanca, težina, odredište)?
3. Koji kamioni se najčešće zamenjuju, a koji najčešće ulaze kao zamena?
4. Povećava li gužva dana (mnogo tura i duplih tura u odnosu na 16 kamiona) verovatnoću izmene?
5. Da li je ruta stabilno vezana za isti kamion (koliko se ponavlja par ruta - kamion)?
6. Može li model da predvidi izmenu i novi kamion bolje od referentnog modela?
7. (ako podaci dozvole) Da li izmenjene ture češće kasne od neizmenjenih?
8. Da li pri zameni kamion sa manje pređenih km od početka meseca ima veću verovatnoću da dobije turu?

## 5. Hipoteze i testovi (nacrt)

| Hipoteza | Test |
|---|---|
| H1: izmena je češća kod težih tura | Mann-Whitney U (težina: izmenjene vs neizmenjene) |
| H2: udeo izmena zavisi od dana u nedelji | hi-kvadrat test nezavisnosti |
| H3: izmena je češća kad dodela naručioca premašuje broj paletnih mesta ili jako premašuje nosivost kamiona | hi-kvadrat / Fisherov test |
| H4: udeo izmena raste sa brojem tura u danu | Spearmanova korelacija |
| H5: kamion sa manje pređenih km od početka meseca ima veću verovatnoću da dobije turu (pri zameni) | poređenje km zamenskog kamiona sa prosekom flote (t-test / Mann-Whitney) |

## 6. Modeli (nacrt)

| Model | Zadatak | Referentni model | Metrike |
|---|---|---|---|
| M1 | klasifikacija: `changed` (da/ne) | uvek „ne“ (ili većinska klasa) | precision, recall, F1, AUC (klase su verovatno neuravnotežene) |
| M2 | višeklasna klasifikacija: `final_truck` | kamion koji je dodelio naručilac; „najčešći kamion za rutu“ | accuracy, F1 (weighted) |

Najmanje dva modela po zadatku (npr. logistička regresija i random forest u SparkML-u).

## 7. Otvorena pitanja

1. Da li mejl sadrži kamion i vozača koje je dodelio naručilac, i broj shipment-a?
2. Gde dispečer beleži razloge izmene (sveska, portal)?
3. Šta znači kolona „Razduženje u DC-u“ i da li je uvek „Da“?
4. Koliko unazad postoje mejlovi i sveske?
5. Da li polje „Korisnik“ na portalu razlikuje izmenjene i neizmenjene ture (verovatno ne: beleži i prihvatanje)?
