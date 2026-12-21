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
Kamion: truck_id, tip, nosivost (kg), broj paleta, vozač, aktivan.
Vozač: driver_id, grad stanovanja (samo grad), „može da prenoći kod kuće“ **(proveriti koliko vozača i koliko često)**.

### Izvedeni atributi
- opterećenost dana (broj tura prema 16 kamiona, broj duplih tura),
- prethodna tura istog kamiona (grad poslednjeg istovara) preko prozor funkcije `lag` po kamionu; pazi na curenje podataka iz budućnosti,
- iskorišćenost nosivosti (težina / nosivost).

## 4. Istraživačka pitanja

1. Koliki udeo dodela naručioca dispečer menja, i varira li to po mesecu i danu u nedelji?
2. Koje ture se najčešće menjaju (distanca, težina, odredište)?
3. Koji kamioni se najčešće zamenjuju, a koji najčešće ulaze kao zamena?
4. Povećava li gužva dana (mnogo tura i duplih tura u odnosu na 16 kamiona) verovatnoću izmene?
5. Da li je ruta stabilno vezana za isti kamion (koliko se ponavlja par ruta - kamion)?
6. Može li model da predvidi izmenu i novi kamion bolje od referentnog modela?
7. (ako podaci dozvole) Da li izmenjene ture češće kasne od neizmenjenih?

## 5. Hipoteze i testovi (nacrt)

| Hipoteza | Test |
|---|---|
| H1: izmena je češća kod težih tura | Mann-Whitney U (težina: izmenjene vs neizmenjene) |
| H2: udeo izmena zavisi od dana u nedelji | hi-kvadrat test nezavisnosti |
| H3: izmena je češća kad dodela naručioca premašuje nosivost kamiona | hi-kvadrat / Fisherov test |
| H4: udeo izmena raste sa brojem tura u danu | Spearmanova korelacija |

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
