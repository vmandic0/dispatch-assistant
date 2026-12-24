---
title: "Pravilo dodele: ostanak kod kuće"
topic: pravila_dodele
source: "dispečer, razgovor; docs/sema_i_pitanja.md"
---

# Pravilo dodele: ostanak kod kuće

Ovo je pravilo koje je dispečer naveo. Odnosi se na to koji vozači smeju da ostanu kod kuće.

## Pravilo

Samo određeni vozači smeju da ostanu kod kuće. Ostali vozači to ne mogu. Ova mogućnost je osobina vozača, a ne kamiona ni ture.

## Kako je zapisano u podacima

U šifarniku vozača postoji oznaka da li vozač sme da ostane kod kuće (`can_stay_home`) i grad stanovanja (`home_city`). U sintetičkim podacima tu oznaku imaju 2 od 16 vozača. Koliko vozača to zaista sme i koliko često se to dešava još nije potvrđeno sa dispečerom.

## Šta trenutno ne radi

Generator sintetičkih podataka ovo pravilo samo beleži u šifarniku; ono ne utiče na dodelu tura. Zato ni modeli ne mogu da ga nauče iz tih podataka, a njegov uticaj na izmene nije ispitan nijednim testom.

Baza kojoj pristupa agent namerno ne sadrži vozače ni mesto stanovanja. Agent zato ne može da odgovori koji vozač sme da ostane kod kuće, niti da proveri ovo pravilo za predloženu dodelu.

## Kako postupati

Kada predlaže dodelu, agent treba da prepusti proveru ovog pravila dispečeru. Dispečer pregleda svaki predlog pre potvrde i može da ga promeni ako ostanak vozača kod kuće to zahteva. Na pitanje o mestu stanovanja ili navikama pojedinačnog vozača treba odgovoriti da podatak nije pronađen.
