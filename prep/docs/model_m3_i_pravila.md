---
title: "Model M3 i poređenje sa pravilima"
topic: modeli
source: "phase1/output/synthetic_models.md"
---

# Model M3 i poređenje sa pravilima

Model M3 rangira kamione kao kandidate za turu koju treba prebaciti. Svi brojevi ovde važe samo na sintetičkim podacima.

## Kako radi

Za svaku turu pravi se po jedan red za svaki kamion. Tvrdo pravilo o paletnim mestima odmah izbacuje kamione koji turu ne mogu da prime. Preostalim kandidatima model daje ocenu na osnovu popunjenosti, nosivosti, zauzetosti tog dana, preklapanja i kilometraže. Ocena se radi po turi, samo za izmenjene ture i bez kamiona naručioca.

## Poređenje na testu

Na sintetičkim podacima, sa merama top1 (pravi kamion je prvi), top3 (među prva tri) i MRR:

| model ili pravilo | top1 | top3 | MRR |
|---|---|---|---|
| nasumično | 0.081 | 0.243 | 0.250 |
| najmanje paletnih mesta | 0.149 | 0.446 | 0.361 |
| najmanje kilometara | 0.227 | 0.541 | 0.436 |
| najmanje mesta, pa kilometara | 0.345 | 0.569 | 0.510 |
| logistička regresija (izabrani) | 0.324 | 0.616 | 0.517 |

Test obuhvata 315 tura, na sintetičkim podacima.

## Zaključak

Izabrani model je po MRR praktično isti kao najbolje jednostavno pravilo: razlika je 0.007 na sintetičkim podacima. Po top3 je model nešto bolji, a po top1 nešto slabiji. Zbog toga jednostavno pravilo ostaje ozbiljna alternativa, jer ga je lakše objasniti.

## Oprez

Generator bira zamenu upravo po mestima, kilometraži i slobodnom kamionu, pa je ovakav rezultat očekivan. Model je izabran po validaciji, ne po testu. Na stvarnim podacima sve se mora ponovo proveriti.
