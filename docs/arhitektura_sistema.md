# Arhitektura sistema: ulaz podataka i tok rada

Ovaj dokument beleži odluke o tome odakle podaci stižu, kako im se pristupa i kako izgleda rad dispečera sa sistemom.

## 1. Izvori podataka

| Izvor | Sadržaj | Obrada |
|---|---|---|
| Mejlovi naručioca o objavi ture | originalna dodela kamiona i vozača, broj shipment-a | deterministički parser (pravila i regularni izrazi), **ne jezički model** |
| Portal naručioca (izvoz u Excel, dnevni snimci) | konačna dodela posle dispečerovih izmena | `scripts/anonymize_executions.py` |
| Sveska dispečera | konačna dodela za stariji period, kad portal nije imao istoriju | ručna digitalizacija, zatim anonimizacija |

Parser je izabran umesto jezičkog modela jer su mejlovi strogo strukturisani. Njegov rezultat je ponovljiv i proverljiv testovima, a polja koja ne prepozna prijavljuje, umesto da ih pogađa.

## 2. Pristup pošti

- **Aplikacija:** poseban Gmail nalog koji prima kopije mejlova preko filtera za prosleđivanje (po pošiljaocu i naslovu). Aplikacija vidi samo prosleđene mejlove, ne i ostalu poštu dispečera.
- **Projekat (istorija):** izvoz preko Google Takeout-a samo za jednu nalepnicu. Nalog dispečera se ne povezuje ni sa čim.

## 3. Tok rada

1. Aplikacija prikuplja ture iz pristiglih mejlova i prikazuje broj stiglih tura.
2. Posle pauze od oko 20 minuta bez novih mejlova predlaže da je moguće podeliti ture.
3. Podelu pokreće dispečer dugmetom; sistem predlaže kamion i vozača za svaku turu.
4. Ako stigne novi talas, pravi se novi predlog koji poštuje već potvrđene dodele.
5. Dispečer pregleda predlog i potvrđuje ga. Bez potvrde se ništa ne upisuje.

## 4. Bezbednost

- **Provera pošiljaoca:** proverava se adresa i autentičnost iz zaglavlja (SPF, DKIM, DMARC). Mejl koji ne prođe proveru se ne obrađuje.
- **Mejl je spoljni tekst:** nikad se ne tretira kao uputstvo agentu. Parser iz njega izvlači samo poznata polja, a ostatak teksta agent ne dobija.
- **Pristup podacima je samo za čitanje.** Agent ne piše u bazu, u poštu ni na portal.
- **Upis na portal** dolazi u obzir tek posle dispečerove potvrde i nije deo ocenjivanog dela projekta.

## 5. Van obima projekta (dalji rad)

- Živa veza sa poštom (u projektu se koristi izvezena istorija).
- Automatski upis na portal.
