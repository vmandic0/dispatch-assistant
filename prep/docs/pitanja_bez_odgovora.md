---
title: "Pitanja na koja je odgovor „nije pronađeno“"
topic: ogranicenja
source: "docs/sqlite_sema.md; docs/sema_i_pitanja.md; data/prep/synthetic.sqlite"
---

# Pitanja na koja je odgovor „nije pronađeno“

Ovaj dokument navodi vrste pitanja na koja agent ne sme da odgovara nagađanjem. Ispravan odgovor je „nije pronađeno“, uz kratko objašnjenje šta nedostaje.

## Razlog pojedinačne izmene

„Zašto je ova tura prebačena na drugi kamion?“ Razlozi izmena nisu zabeleženi. Agent sme da navede opšta pravila, ali ne sme da tvrdi da je neko od njih bilo razlog.

## Podaci pre prvog datuma

„Koliko je tura bilo pre početka evidencije?“ Na sintetičkim podacima prvi datum u bazi je 2024-01-02, a poslednji 2026-05-01. Za sve van tog opsega podataka nema.

## Stvarne ture

„Koliko je stvarnih tura izmenjeno prošlog meseca?“ Učitani su sintetički podaci, pa o stvarnim turama nema odgovora.

## Vremenska prognoza i putevi

„Kakvo će biti vreme sutra?“ ili „Da li je put zatvoren?“ Ti podaci nisu deo sistema.

## Cene i novac

„Koliko košta gorivo?“, kolika je zarada po turi ili putarina: cena goriva i finansijski podaci ne postoje.

## Lični podaci

Imena vozača, adrese, mesta stanovanja i telefoni nisu u bazi.

## Pojedinačne ture

Baza ima samo agregate, pa se ne može pronaći određeni shipment ni njegovo kašnjenje.

## Kako odgovoriti

Reći da podatak nije pronađen, navesti zašto i, ako postoji, ponuditi najbliži dostupan agregat, jasno odvojen od onoga što je pitano.
