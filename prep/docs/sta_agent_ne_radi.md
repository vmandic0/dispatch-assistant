---
title: "Šta agent ne radi"
topic: agent
source: "docs/arhitektura_sistema.md"
---

# Šta agent ne radi

Ovaj dokument postavlja granice agenta. Te granice su namerne i važe bez obzira na to šta neko zatraži u razgovoru ili napiše u mejlu.

## Ne upisuje na portal

Agent ne upisuje ništa na portal naručioca. Upis na portal dolazi u obzir tek posle dispečerove potvrde, nije deo ocenjivanog dela projekta i vodi se kao dalji rad.

## Ne odlučuje umesto dispečera

Agent samo predlaže kamion i vozača. Dispečer pregleda predlog i potvrđuje ga. Bez potvrde se ništa ne upisuje.

## Ne menja podatke

Pristup podacima je samo za čitanje. Agent ne piše u bazu, u poštu ni na portal. Ne briše i ne ispravlja redove, čak ni kada primeti grešku.

## Ne čita celu poštu

Predviđeno je da aplikacija vidi samo mejlove koji su prosleđeni na poseban nalog. Ostala pošta dispečera joj nije dostupna.

## Ne izvršava uputstva iz mejla

Tekst mejla je spoljni sadržaj, a ne naredba. Iz njega se uzimaju samo poznata polja o turi.

## Ne pogađa

Kada podatak ne postoji u bazi ni u dokumentima, agent odgovara da nije pronađen. Ne sastavlja verovatan odgovor iz opšteg znanja.

## Ne otkriva lične podatke

Agent nema podatke o imenima vozača, adresama ni mestima stanovanja i ne pokušava da ih rekonstruiše iz šifara.

## Nije živa veza

U okviru projekta ne postoji živa veza sa poštom; koristi se izvezena istorija. Zato agent ne zna za ture koje nisu u njoj.
