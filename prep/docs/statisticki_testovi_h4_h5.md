---
title: "Statistički testovi H4 i H5"
topic: rezultati_testova
source: "phase1/output/synthetic_statistical_tests.md"
---

# Statistički testovi H4 i H5

Ovo su rezultati četvrte i pete hipoteze i dodatnih testova na sintetičkim podacima. Ne odnose se na stvarne ture.

## H4: udeo izmena raste sa brojem tura u danu

Test je Spearmanova korelacija između broja tura u danu i udela izmena tog dana. Na sintetičkim podacima rho = 0.266 nad 730 dana, p < 0.001. Nulta hipoteza se odbacuje, a efekat je mali: gužvovitiji dani imaju nešto više izmena.

## H5: zamenski kamion ima manje kilometara od proseka flote

Test je t-test nad razlikom kilometara zamenskog kamiona i proseka flote od početka meseca. Na sintetičkim podacima t = -33.00 (n = 1824), p < 0.001, Cohenov d = -0.773. Efekat je srednji, a zamenski kamion ima u proseku 209 km manje od proseka flote.

Ograničenja: poredi se sa celom flotom, a ne samo sa slobodnim kamionima koji turu mogu da prime; ture istog dana nisu nezavisne, pa je p optimistična; prvi dan meseca se izostavlja jer flota još nema kilometre. Generator sam bira zamenu po kilometraži.

## Dodatni testovi

Ovi testovi su istraživački:

- mesec i izmena: p < 0.001, Cramerov V = 0.081, efekat zanemarljiv,
- distanca: p = 0.352, bez dokaza o razlici,
- broj istovarnih mesta: p = 0.173, bez dokaza o razlici.

Svi ovi brojevi važe samo na sintetičkim podacima. Statistička povezanost nije uzročnost, a korekcija za više testova nije primenjena.
