---
title: "Kako agent predlaže dodelu"
topic: agent
source: "agent/tools.py; agent/agent.py; phase1/output/synthetic_models.md; dispečer, razgovor"
---

# Kako agent predlaže dodelu

Agent za turu sa zadatim brojem paleta i težinom predlaže kamione. Predlog je pomoć dispečeru, a odluka ostaje na dispečeru.

## Koraci

1. **Tvrdi filter.** Odbacuju se kamioni sa manje paletnih mesta nego što tura ima paleta. To je pravilo koje je dispečer naveo. Ako nijedan kamion ne prima turu, agent to kaže.
2. **Redosled.** Preostali kamioni se ređaju po pravilu: prvo najmanje paletnih mesta, pa najmanje kilometara u mesecu. Ako mesec nije zadat, uzima se poslednji mesec u bazi.
3. **Prikaz.** Agent dobija do pet prvih kamiona.

## Šta piše uz svaki predlog

- broj paletnih mesta,
- kilometri kamiona u izabranom mesecu,
- da li težina prelazi nosivost i za koliko procenata; nosivost je meka granica i ne utiče na redosled.

Uz spisak stoji da dispečer potvrđuje predlog.

## Šta predlog ne uzima u obzir

- Kilometri su mesečni zbirovi iz baze, a ne stanje do dana ture. Mesec sa malo dana daje slabu sliku.
- Ne proverava se da li je kamion tog dana zauzet niti da li se ture preklapaju.
- Ne proverava se da li vozač sme da ostane kod kuće.
- Predlaže se samo kamion, ne i vozač.
- Ne koristi se model za rangiranje, već jednostavno pravilo.

## Zašto jednostavno pravilo

Na sintetičkim podacima izabrani model za rangiranje praktično je isti kao ovo pravilo, a pravilo je lakše objasniti. Kvalitet predloga na stvarnim turama nije poznat.

## Razlozi ranijih izmena

Agent ne sme da izmišlja zašto je dispečer ranije promenio neku dodelu, jer ti razlozi nisu zabeleženi.
