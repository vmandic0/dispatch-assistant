# Statistički testovi: synthetic

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Izvor: `data/synthetic/tours.csv`  
Redova posle čišćenja: 9249 (uklonjeno: 0 od 9249)

| test | hipoteza | statistika | p | veličina efekta | tumačenje |
|---|---|---|---|---|---|
| hi-kvadrat, changed x dan u nedelji | H2: udeo izmena zavisi od dana u nedelji | chi2(5) = 8.65 | 0.124 | Cramerov V = 0.031 | Ne odbacujemo H0 na nivou 0.05 (p = 0.124). |
| hi-kvadrat, changed x mesec | dodatno: udeo izmena zavisi od meseca | chi2(11) = 60.34 | < 0.001 | Cramerov V = 0.081 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je zanemarljiv. |
| Mann-Whitney U, weight_kg | H1: izmena je češća kod težih tura | U = 7190762 | 0.0496 | rank-biserial r = 0.029 | Odbacujemo H0 na nivou 0.05 (p = 0.0496); efekat je zanemarljiv, izmenjene ture imaju veće vrednosti. |
| hi-kvadrat, changed x pallet_overflow | H3: izmena je češća kad palete ne staju na kamion naručioca | chi2(1) = 489.46 | < 0.001 | phi = 0.230 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je mali, udeo izmena 100.0% kad palete ne staju (n = 125) naspram 19.5% kad staju (n = 9124). |
| Mann-Whitney U, distance_km | dodatno: izmenjene ture se razlikuju po distanci | U = 6890404 | 0.352 | rank-biserial r = -0.014 | Ne odbacujemo H0 na nivou 0.05 (p = 0.352). |
| Mann-Whitney U, n_stops | dodatno: izmenjene ture se razlikuju po broju istovara | U = 7125684 | 0.173 | rank-biserial r = 0.020 | Ne odbacujemo H0 na nivou 0.05 (p = 0.173). |
| Spearman, broj tura x udeo izmena po danu | H4: udeo izmena raste sa brojem tura u danu | rho = 0.266 (n = 730 dana) | < 0.001 | rho = 0.266 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je mali, udeo izmena raste sa brojem tura. |
| t-test (jedan uzorak), km zamenskog kamiona minus prosek flote | H5: zamenski kamion ima manje km od proseka flote | t = -33.00 (n = 1824) | < 0.001 | Cohenov d = -0.773 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je srednji, zamenski kamion ima u proseku 209 km manje od proseka flote. |

## Napomene

- **p-vrednost bez veličine efekta ne govori o praktičnom značaju.** Na velikom uzorku i vrlo mala razlika daje malo p, a na malom uzorku velika razlika može da ostane neprimećena. Zato se uz svaki test navodi i veličina efekta (Cramerov V, rank-biserial r, rho; granice 0.1 / 0.3 / 0.5, a za Cohenov d 0.2 / 0.5 / 0.8; sve su orijentacione).
- Nivo značajnosti je 0.05. Testova je više i ne primenjuje se korekcija za višestruka poređenja, pa su redovi označeni sa „dodatno“ istraživački.
- Smer efekta za Mann-Whitney i Spearman je naveden u tumačenju; p-vrednosti su dvostrane.
- Broj tura po danu (H4) računa se posle uklanjanja duplikata a pre ostalih pravila čišćenja, a udeo izmena nad očišćenim redovima.
- H3: veličina efekta phi ima znak (pozitivno: izmena češća kad palete ne staju). U sintetičkim podacima generator **uvek** menja turu koja ne staje po paletama, pa je rezultat posledica pravila, a ne nalaz.
- H5: poredi se sa prosekom cele flote, ne samo slobodnih kamiona koji turu mogu da prime; veliki kamioni voze velike ture i skupljaju više km, što može da zamagli ili okrene efekat. Ture istog dana nisu nezavisne, pa je p optimistična. Prvi dan meseca se izostavlja (flota još nema km).
- Statistička povezanost nije uzročnost.
