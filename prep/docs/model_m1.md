---
title: "Model M1: da li će tura biti izmenjena"
topic: modeli
source: "phase1/output/synthetic_models.md"
---

# Model M1: da li će tura biti izmenjena

Model M1 za svaku turu procenjuje da li će dispečer izmeniti dodelu naručioca. Svi brojevi u ovom dokumentu važe samo na sintetičkim podacima.

## Kako je ocenjen

Podela je vremenska: ranijih 80% datuma služi za trening, a poslednjih 20% za test. Tako informacija iz budućnosti ne ulazi u trening. Izbor između logističke regresije i slučajne šume radi se po validaciji, a test služi samo za ocenu izabranog modela.

## Rezultat

Na sintetičkim podacima izabrana je slučajna šuma sa proširenim skupom atributa (m1_rf_v2). Na testu ima:

- PR-AUC 0.547,
- ROC-AUC 0.763,
- preciznost 0.575,
- odziv 0.476,
- F1 0.521.

Od stvarnih izmena na testu model je pronašao 150, propustio 165, a lažno je upozorio 111 puta.

## Zašto tačnost zavarava

Izmene su ređe od neizmenjenih tura. Pravilo koje uvek kaže „nije izmenjeno“ ima na sintetičkim podacima tačnost 0.818, ali odziv 0.000, jer ne nalazi nijednu izmenu. Zato se gledaju PR-AUC, odziv i F1.

## Šta mu je pomoglo

Atributi iz pravila dodele podigli su PR-AUC sa 0.300 na 0.547 na sintetičkim podacima. Ta pravila su ugrađena u generator, pa je poboljšanje očekivano.

## Otvoreno pitanje

Neki atributi pretpostavljaju da su sve ture tog dana poznate pre podele. Ako se deli posle svakog talasa, smeju se koristiti samo dotad pristigle ture.
