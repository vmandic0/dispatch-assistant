---
title: "Kako stižu ture"
topic: tok_rada
source: "docs/arhitektura_sistema.md; docs/sema_i_pitanja.md"
---

# Kako stižu ture

Ovaj dokument opisuje odakle sistem saznaje za ture i kako se od prvog mejla dolazi do potvrđene dodele. Deo toka je planiran i još nije napravljen.

## Izvori

- Mejlovi naručioca o objavi ture nose originalnu dodelu kamiona i vozača i broj shipment-a.
- Portal naručioca daje konačnu dodelu, posle dispečerovih izmena, kroz izvoz u Excel kao dnevni snimak.
- Sveska dispečera služi za stariji period, za koji portal nema istoriju.

Portal čuva samo trenutno stanje, pa se istorija mora sastavljati iz mejlova, sveski i snimaka.

## Talasi

Ture stižu popodne, približno od 18 do 19 časova, u više talasa. Prema dosadašnjem razgovoru, dispečer prvo zapiše sve ture pa tek onda raspoređuje, ali to još treba proveriti.

## Planirani tok

1. Aplikacija prikuplja ture iz pristiglih mejlova i prikazuje koliko ih je stiglo.
2. Posle pauze od oko 20 minuta bez novih mejlova predlaže da je moguće podeliti ture.
3. Podelu pokreće dispečer dugmetom „sve ture su stigle“.
4. Sistem predlaže kamion i vozača za svaku turu.
5. Ako stigne novi talas, pravi se novi predlog koji poštuje već potvrđene dodele.
6. Dispečer pregleda i potvrđuje predlog. Bez potvrde se ništa ne upisuje.

## Obrada mejlova

Mejlove obrađuje deterministički parser sa pravilima i regularnim izrazima, a ne jezički model, jer su poruke strogo strukturisane. Polja koja parser ne prepozna prijavljuje umesto da ih pogađa.

Živa veza sa poštom je van obima projekta; koristi se izvezena istorija.
