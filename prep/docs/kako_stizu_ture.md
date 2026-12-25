---
title: "Kako stižu ture"
topic: tok_rada
source: "docs/arhitektura_sistema.md; docs/sema_i_pitanja.md; agent/tools.py"
---

# Kako stižu ture

Ovaj dokument opisuje odakle ture dolaze, šta od toka rada danas postoji i šta je još samo planirano.

## Izvori

- Mejlovi naručioca o objavi ture nose originalnu dodelu kamiona i vozača i broj shipment-a.
- Portal naručioca daje konačnu dodelu, posle dispečerovih izmena, kroz izvoz u Excel kao dnevni snimak.
- Sveska dispečera služi za stariji period, za koji portal nema istoriju.

Portal čuva samo trenutno stanje, pa se istorija mora sastavljati iz mejlova, sveski i snimaka.

## Talasi

Ture stižu popodne, približno od 18 do 19 časova, u više talasa. Prema dosadašnjem razgovoru, dispečer prvo zapiše sve ture pa tek onda raspoređuje, ali to još treba proveriti.

## Šta danas postoji

Agentu se za jednu turu zadaju broj paleta i težina, a on predlaže kamione. Može i da odgovara na pitanja iz baze agregata i dokumenata. Ne prima mejlove, ne zna koje su ture stigle danas i ne pamti ranije potvrđene dodele.

## Šta je planirano, a nije napravljeno

1. Prikupljanje tura iz mejlova i prikaz koliko ih je stiglo.
2. Posle pauze od oko 20 minuta bez novih mejlova, obaveštenje da je moguće podeliti ture.
3. Dugme „sve ture su stigle“, kojim dispečer pokreće podelu.
4. Predlog kamiona i vozača za sve ture odjednom.
5. Novi predlog posle novog talasa, koji poštuje već potvrđene dodele.
6. Potvrda dispečera u aplikaciji.

Za mejlove je predviđen deterministički parser, a ne jezički model, jer su poruke strogo strukturisane. Živa veza sa poštom je van obima projekta.
