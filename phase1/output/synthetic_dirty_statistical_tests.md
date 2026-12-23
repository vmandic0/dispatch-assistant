# Statistički testovi: synthetic_dirty

> **SINTETIČKI PODACI, nalazi se ne odnose na stvarne ture**

Izvor: `data/synthetic/tours_dirty.csv`  
Redova posle čišćenja: 9010 (uklonjeno: 329 od 9339)

| test | hipoteza | statistika | p | veličina efekta | tumačenje |
|---|---|---|---|---|---|
| hi-kvadrat, changed x dan u nedelji | H2: udeo izmena zavisi od dana u nedelji | chi2(5) = 5.67 | 0.339 | Cramerov V = 0.025 | Ne odbacujemo H0 na nivou 0.05 (p = 0.339). |
| hi-kvadrat, changed x mesec | dodatno: udeo izmena zavisi od meseca | chi2(11) = 95.86 | < 0.001 | Cramerov V = 0.103 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je mali. |
| Mann-Whitney U, weight_kg | H1: izmena je češća kod težih tura | U = 7282211 | < 0.001 | rank-biserial r = 0.126 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je mali, izmenjene ture imaju veće vrednosti. |
| Mann-Whitney U, distance_km | dodatno: izmenjene ture se razlikuju po distanci | U = 6733526 | 0.006 | rank-biserial r = 0.042 | Odbacujemo H0 na nivou 0.05 (p = 0.006); efekat je zanemarljiv, izmenjene ture imaju veće vrednosti. |
| Mann-Whitney U, n_stops | dodatno: izmenjene ture se razlikuju po broju istovara | U = 6712180 | 0.010 | rank-biserial r = 0.038 | Odbacujemo H0 na nivou 0.05 (p = 0.010); efekat je zanemarljiv, izmenjene ture imaju veće vrednosti. |
| Spearman, broj tura x udeo izmena po danu | H4: udeo izmena raste sa brojem tura u danu | rho = 0.305 (n = 730 dana) | < 0.001 | rho = 0.305 | Odbacujemo H0 na nivou 0.05 (p < 0.001); efekat je srednji, udeo izmena raste sa brojem tura. |

## Napomene

- **p-vrednost bez veličine efekta ne govori o praktičnom značaju.** Na velikom uzorku i vrlo mala razlika daje malo p, a na malom uzorku velika razlika može da ostane neprimećena. Zato se uz svaki test navodi i veličina efekta (Cramerov V, rank-biserial r, rho; granice 0.1 / 0.3 / 0.5 su orijentacione).
- Nivo značajnosti je 0.05. Testova je više i ne primenjuje se korekcija za višestruka poređenja, pa su redovi označeni sa „dodatno“ istraživački.
- Smer efekta za Mann-Whitney i Spearman je naveden u tumačenju; p-vrednosti su dvostrane.
- Broj tura po danu (H4) računa se posle uklanjanja duplikata a pre ostalih pravila čišćenja, a udeo izmena nad očišćenim redovima.
- H3 (dodela naručioca premašuje nosivost kamiona) nije obuhvaćena: tabela tura nema nosivost kamiona, pa treba spajanje sa šifarnikom kamiona.
- Statistička povezanost nije uzročnost.
