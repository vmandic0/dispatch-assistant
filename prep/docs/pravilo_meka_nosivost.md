---
title: "Pravilo dodele: meka nosivost"
topic: pravila_dodele
source: "dispečer, razgovor; docs/sema_i_pitanja.md"
---

# Pravilo dodele: meka nosivost

Ovo je pravilo koje je dispečer naveo. Nosivost kamiona se uzima u obzir, ali kao meka granica, za razliku od paletnih mesta koja su tvrda granica.

## Pravilo

Manja prekoračenja nosivosti se tolerišu, a veliko prekoračenje je razlog da se tura prebaci na drugi kamion. Tačna granica između malog i velikog prekoračenja za stvarne ture nije zabeležena.

U generatoru sintetičkih podataka usvojeno je da se toleriše prekoračenje do 10%, a da se preko toga dodela menja. Ta brojka je pretpostavka generatora i ne treba je predstavljati kao potvrđeno pravilo prevoznika.

## Razlika u odnosu na paletna mesta

- Palete koje ne staju: kamion se isključuje iz predloga.
- Malo prekoračenje težine: kamion ostaje kandidat.
- Veliko prekoračenje težine: dodelu treba promeniti.

## Kako se koristi

Odnos težine ture i nosivosti kamiona je atribut koji modeli dobijaju (`weight_ratio` za kamion naručioca, `candidate_weight_ratio` za kandidata). Nosivost svakog kamiona zapisana je u šifarniku (tabela `trucks`, kolona `capacity_kg`).

Kada objašnjava predlog, agent treba da kaže da je nosivost meka granica i da navede ako predloženi kamion prelazi svoju nosivost, kako bi dispečer to mogao da proceni.

## Šta nije poznato

Nije potvrđeno da li tolerancija zavisi od tipa kamiona, rute ili vrste robe. Na pitanje o tome treba odgovoriti da podatak nije pronađen.
