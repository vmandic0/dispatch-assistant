---
title: "Kako agent predlaže dodelu"
topic: agent
source: "docs/arhitektura_sistema.md; phase1/output/synthetic_models.md; dispečer, razgovor"
---

# Kako agent predlaže dodelu

Ovo je planirano ponašanje agenta. Agent još nije napravljen. Predlog služi kao pomoć dispečeru, a odluka ostaje na dispečeru.

## Koraci

1. **Tvrdi filter.** Odbacuju se kamioni na koje palete ture ne staju. To je pravilo koje je dispečer naveo i od njega nema odstupanja.
2. **Rangiranje.** Preostali kamioni se redaju po tome koliko su pogodni: da li su već zauzeti tog dana, da li se ture preklapaju, koliko su kilometara prešli od početka meseca i koliko je kamion popunjen po paletama i težini.
3. **Objašnjenje.** Uz svaki predlog agent navodi zašto je kamion predložen.
4. **Potvrda.** Dispečer prihvata, menja ili odbacuje predlog.

## Šta objašnjenje treba da sadrži

- da palete staju i koliko mesta kamion ima,
- da li je prekoračena nosivost, uz napomenu da je to meka granica,
- kilometražu kamiona u odnosu na prosek flote,
- ako je kamion naručioca zamenjen, zbog čega.

Razlozi moraju biti izvedeni iz podataka i pravila. Agent ne sme da izmišlja razloge za ranije izmene dispečera, jer oni nisu zabeleženi.

## Novi talas

Kada stignu nove ture, pravi se novi predlog koji ne dira već potvrđene dodele.

## Koliko se može verovati

Na sintetičkim podacima izabrani model za rangiranje praktično je isti kao pravilo „najmanje mesta, pa najmanje kilometara“. Kvalitet na stvarnim turama nije poznat.

Ostanak vozača kod kuće agent ne može da proveri, pa to ostaje dispečeru.
