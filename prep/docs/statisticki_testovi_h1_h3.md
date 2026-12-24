---
title: "Statistički testovi H1, H2 i H3"
topic: rezultati_testova
source: "phase1/output/synthetic_statistical_tests.md; phase1/output/synthetic_dirty_statistical_tests.md"
---

# Statistički testovi H1, H2 i H3

Ovo su rezultati prve tri hipoteze na sintetičkim podacima. Ne odnose se na stvarne ture. Nivo značajnosti je 0.05.

## H1: izmena je češća kod težih tura

Test je Mann-Whitney U za težinu. Na sintetičkim podacima dobijeno je p = 0.0496, uz rank-biserial r = 0.029. Nulta hipoteza se odbacuje, ali je efekat zanemarljiv.

**H1 je granična.** Vrednost p je tik ispod nivoa značajnosti, a na pokvarenom pa očišćenom skupu iznosi p = 0.0501 i nulta hipoteza se ne odbacuje. Ne treba je predstavljati kao pouzdan nalaz.

## H2: udeo izmena zavisi od dana u nedelji

Na sintetičkim podacima hi-kvadrat test daje p = 0.124 i Cramerov V = 0.031. Nulta hipoteza se ne odbacuje: nema dokaza da dan u nedelji utiče na izmene.

## H3: izmena je češća kada palete ne staju

Na sintetičkim podacima dobijeno je p < 0.001 i phi = 0.230, što je mali efekat. Udeo izmena je 100.0% kada palete ne staju na kamion naručioca (n = 125), a 19.5% kada staju (n = 9124).

**H3 je posledica generatora.** Generator uvek menja turu koja ne staje po paletama, pa test samo potvrđuje ugrađeno pravilo. To nije nalaz o stvarnom radu dispečera.

## Kako čitati rezultate

Vrednost p sama ne govori o praktičnom značaju, zato se uz nju navodi veličina efekta. Korekcija za višestruka poređenja nije primenjena. Statistička povezanost nije uzročnost.
