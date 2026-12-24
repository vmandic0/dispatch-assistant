---
title: "Sigurnost"
topic: sigurnost
source: "docs/arhitektura_sistema.md; docs/sqlite_sema.md; prep/db_readonly.py"
---

# Sigurnost

Sistem prima tekst spolja i drži poslovne podatke, pa su postavljene dve glavne zaštite: mejl se tretira kao nepouzdan, a baza se može samo čitati.

## Mejl je spoljni tekst

Proverava se adresa pošiljaoca i autentičnost iz zaglavlja (SPF, DKIM i DMARC). Mejl koji ne prođe proveru ne obrađuje se.

Sadržaj mejla nikada se ne tretira kao uputstvo agentu. Parser iz njega izvlači samo poznata polja, a ostatak teksta agent ne dobija. Tako rečenica ubačena u mejl, na primer zahtev da se promeni dodela ili pošalju podaci, ne može da upravlja agentom.

## Ograničen pristup pošti

Aplikacija koristi poseban nalog na koji filter prosleđuje samo mejlove po pošiljaocu i naslovu. Nalog dispečera se ne povezuje ni sa čim.

## Samo čitanje baze

Veza sa bazom otvara se u režimu samo za čitanje, a dozvoljene su samo operacije čitanja. Upit mora biti jedan jedini upit za izbor podataka, sa ograničenim vremenom izvršavanja i ograničenim brojem vraćenih redova. Pokušaj izmene ili brisanja se odbija.

## Šta baza sadrži

Samo agregate i šifarnik kamiona. Čak i kada bi neko izvukao sve redove, ne bi dobio pojedinačne ture, imena vozača ni adrese.

## Potvrda čoveka

Nijedna dodela se ne upisuje bez potvrde dispečera.
