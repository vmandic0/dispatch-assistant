---
title: "Anonimizacija podataka"
topic: privatnost
source: "scripts/anonymize_executions.py; docs/sqlite_sema.md"
---

# Anonimizacija podataka

Stvarni izvoz sa portala sadrži poslovne i lične podatke, pa se anonimizuje pre bilo kakve dalje obrade.

## Dozvoljene kolone

Skripta zadržava samo kolone sa unapred zadatog spiska dozvoljenih. Sve ostalo se briše, uključujući adrese, poštanske brojeve, korisničko ime i šifru, komentare i dokumenta. Ako portal doda novu kolonu, ona se takođe briše dok je neko izričito ne dozvoli.

## Zamena šiframa

Kamioni, prikolice, vozači i tip transporta zamenjuju se šiframa (na primer T01 za kamion, D01 za vozača, P01 za prikolicu, X01 za tip transporta). Iste vrednosti dobijaju iste šifre u svim snimcima, pa se istorija može pratiti.

## Gde se čuva mapiranje

Veza između šifara i stvarnih vrednosti čuva se u privatnom fajlu van repozitorijuma. Taj fajl i sirovi izvozi nikada se ne objavljuju na GitHub-u.

## Rezultat

Anonimizovani snimak upisuje se kao CSV sa vremenom snimka. Vreme se čita iz imena fajla ili se zadaje parametrom.

## Baza za agenta

Baza kojoj agent pristupa ide korak dalje: sadrži samo agregate i šifarnik kamiona. U njoj nema pojedinačnih tura, vozača, adresa ni mesta stanovanja.

## Šta agent ne sme

Agent ne treba da pokušava da poveže šifru sa stvarnom osobom ili vozilom. Na takvo pitanje treba da odgovori da podatak nije pronađen.
