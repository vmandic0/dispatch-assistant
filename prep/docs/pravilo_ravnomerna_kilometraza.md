---
title: "Pravilo dodele: ravnomerna kilometraža"
topic: pravila_dodele
source: "dispečer, razgovor; docs/sema_i_pitanja.md; phase1/output/synthetic_statistical_tests.md"
---

# Pravilo dodele: ravnomerna kilometraža

Ovo je pravilo koje je dispečer naveo. Cilj je da na kraju meseca kilometraža vozača i kamiona bude približno ujednačena.

## Pravilo

Kada se tura mora prebaciti na drugi kamion, prednost ima kamion, odnosno vozač, koji je od početka meseca prešao manje kilometara. Pravilo ne ukida ograničenja: kamion i dalje mora imati dovoljno paletnih mesta i biti slobodan za tu turu.

## Kako se meri

Za svaki kamion se sabiraju kilometri tura koje je konačno vozio od početka meseca i porede sa prosekom cele flote. Atributi za to su `truck_km_month_to_date`, `truck_km_vs_fleet_mean` i `driver_km_month_to_date`. Uzimaju se samo konačne dodele prethodnih dana, da podaci iz budućnosti ne bi ušli u predlog.

U bazi agenta mesečni pregled je u tabeli `truck_km_month`. Negativna vrednost kolone `km_vs_fleet_mean` znači da je kamion ispod proseka. Kilometri se računaju iz očišćenih tura.

## Kako se vidi u rezultatima

Hipoteza H5 je proverena na sintetičkim podacima: zamenski kamion ima u proseku 209 km manje od proseka flote (t = -33.00, p < 0.001, Cohenov d = -0.773). Generator sam bira zamenu po kilometraži, pa je ovaj rezultat očekivan i ne dokazuje kako dispečer zaista radi.

## Ograničenje

Poređenje je sa celom flotom, a ne samo sa slobodnim kamionima koji turu mogu da prime. U sintetičkim podacima jedan vozač vozi jedan kamion, pa su kilometraža vozača i kamiona iste; u stvarnosti se mogu razlikovati.
