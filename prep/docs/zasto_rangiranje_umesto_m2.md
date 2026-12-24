---
title: "Zašto rangiranje umesto višeklasne klasifikacije (M2)"
topic: modeli
source: "phase1/output/synthetic_models.md"
---

# Zašto rangiranje umesto višeklasne klasifikacije (M2)

M2 je pokušaj da se konačni kamion predvidi kao jedna od klasa, po jedna klasa za svaki kamion. Ovaj dokument objašnjava zašto to nije dobar izbor. Brojevi važe samo na sintetičkim podacima.

## Rezultat M2

Na sintetičkim podacima M2 ima tačnost 0.818 na testu. Isto toliko ima pravilo koje uvek ponavlja kamion naručioca. Nad turama koje su zaista izmenjene tačnost modela je 0.000, dakle model ne pogađa nijednu zamenu. Visoka ukupna tačnost dolazi samo otuda što većina tura nije menjana.

## Zašto se to dešava

Verovatno objašnjenje (nije posebno provereno): klasifikacija uči koja oznaka kamiona se najčešće javlja, uglavnom prepisujući kamion naručioca. Ne poredi kandidate po njihovim osobinama: koliko imaju mesta, da li su slobodni i koliko su kilometara prešli. Takođe ne može sigurno da isključi kamion na koji palete ne staju.

Ni posebna varijanta samo nad izmenjenim turama (M2b) nije pomogla: na sintetičkim podacima izabrani model ima top3 0.330.

## Šta rangiranje radi drugačije

M3 opisuje svaki par tura i kamion, primenjuje tvrdo pravilo o paletama i rangira preostale. Na istom testu ima top3 0.616, na sintetičkim podacima. Deo te prednosti dolazi od toga što M3 ne razmatra kamione koji ne primaju palete.

## Zaključak

Za predlaganje zamene koristi se rangiranje kandidata. M1 i dalje služi za procenu da li će dodela uopšte biti menjana.
