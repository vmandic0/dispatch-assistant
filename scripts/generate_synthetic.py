"""
Generator SINTETICKIH tura za razvoj i testiranje pipeline-ova, RAG-a i agenta.

VAZNO: podaci su izmisljeni i sluze iskljucivo za razvoj dok pravi podaci ne stignu.
Ne sme se zakljucivati nista o stvarnim turama iz rezultata dobijenih na ovim podacima.

Izlaz (u data/synthetic/):
  trucks.csv   - sifrarnik kamiona (16)
  drivers.csv  - sifrarnik vozaca (16, jedan vozac po kamionu)
  tours.csv    - ture sa dodelom narucioca (client_truck) i dispecerovom konacnom dodelom (final_truck)
  Samo uz --dirty:
  tours_dirty.csv      - kopija tours.csv sa namerno ubacenim greskama
  injected_errors.json - tacan spisak ubacenih gresaka

Pokretanje:
  python scripts/generate_synthetic.py --days 730 --seed 42 [--dirty]
"""
import argparse
import json
import os
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

# Pribliziti (izmisljeni) razmaci od skladista u Batajnici u km i prosecna tezina po gradu.
# Vrednosti nisu merene; sluze samo da podaci imaju realan oblik.
CITIES = {
    "Novi Sad": 90, "Subotica": 190, "Zrenjanin": 80, "Pancevo": 30, "Smederevo": 55,
    "Kragujevac": 135, "Nis": 245, "Cacak": 150, "Valjevo": 100, "Sabac": 80,
    "Krupanj": 140, "Kraljevo": 175, "Uzice": 200, "Leskovac": 280, "Pozarevac": 70,
    "Beograd": 15, "Sombor": 170, "Vranje": 340,
}
HOME_CITIES = ["Beograd", "Pancevo", "Smederevo", "Sabac", "Valjevo", "Novi Sad", "Pozarevac", "Kragujevac"]


def make_trucks(rng):
    """16 kamiona sa razlicitom nosivoscu i brojem paleta."""
    types = [("mali", 6000, 10), ("srednji", 9000, 14), ("veliki", 13000, 18), ("sleper", 24000, 33)]
    rows = []
    for i in range(1, 17):
        # prva 3 kamiona su uvek sleperi, da svaka tura ima bar jedan dovoljno velik kamion
        t, kg, pal = types[3] if i <= 3 else types[rng.integers(0, len(types))]
        rows.append({"truck_id": f"T{i:02d}", "truck_type": t, "capacity_kg": kg,
                     "capacity_pal": pal, "driver_id": f"D{i:02d}", "active": True})
    return pd.DataFrame(rows)


def make_drivers(rng, trucks):
    rows = []
    for _, t in trucks.iterrows():
        rows.append({"driver_id": t["driver_id"],
                     "home_city": str(rng.choice(HOME_CITIES)),
                     "can_overnight_home": bool(rng.random() < 0.15)})
    return pd.DataFrame(rows)


def intervals_overlap(a_start, a_end, b_start, b_end):
    return a_start < b_end and b_start < a_end


def generate(days, seed):
    rng = np.random.default_rng(seed)
    trucks = make_trucks(rng)
    drivers = make_drivers(rng, trucks)
    truck_ids = trucks["truck_id"].tolist()
    cap = trucks.set_index("truck_id")[["capacity_kg", "capacity_pal"]].to_dict("index")
    city_names = list(CITIES)
    max_cap_kg = float(trucks['capacity_kg'].max())

    rows = []
    start = date(2024, 1, 1)
    shipment_no = 5_000_000_000
    d = start
    produced_days = 0
    while produced_days < days:
        d += timedelta(days=1)
        if d.weekday() == 6:  # nedelja se preskace
            continue
        produced_days += 1
        # Mesecni uticaj: leti vise tura.
        base = 10 + (4 if d.month in (6, 7, 8) else 0)
        n = int(np.clip(rng.normal(base + 2, 2.5), 10, 20))
        day_tours = []
        for k in range(n):
            city = str(rng.choice(city_names))
            dist = int(CITIES[city] * rng.uniform(0.9, 1.4) + 10)
            stops = int(rng.integers(1, 6))
            pal = int(np.clip(rng.normal(14 + stops, 5), 4, 33))
            weight = float(round(min(pal * rng.uniform(420, 720), max_cap_kg), 3))
            depart = float(np.clip(rng.normal(8, 3.5), 2, 17))     # sat polaska
            duration = dist / 55 * 1.6 + stops * 0.6                # sati
            shipment_no += int(rng.integers(1, 9))
            day_tours.append({"shipment_id": shipment_no, "date": d, "dest_city": city,
                              "distance_km": dist, "n_stops": stops, "weight_kg": weight,
                              "pallets": pal, "planned_departure_h": round(depart, 2),
                              "est_duration_h": round(duration, 2)})
        day_tours.sort(key=lambda t: t["planned_departure_h"])
        arrival_wave = rng.integers(1, 4, size=len(day_tours))

        # 1) Narucilac dodeljuje gotovo nasumicno (ne gleda nosivost ni zauzetost)
        client_busy = {tid: [] for tid in truck_ids}
        for t, w in zip(day_tours, arrival_wave):
            s0, e0 = t["planned_departure_h"], t["planned_departure_h"] + t["est_duration_h"]
            fits = [x for x in truck_ids
                    if t["weight_kg"] <= cap[x]["capacity_kg"] and t["pallets"] <= cap[x]["capacity_pal"]]
            free = [x for x in fits if not any(intervals_overlap(s0, e0, bs, be) for bs, be in client_busy[x])]
            # Narucilac uglavnom vodi racuna o nosivosti i zauzetosti, ali ne uvek
            if free and rng.random() < 0.85:
                pool = free
            elif fits and rng.random() < 0.5:
                pool = fits
            else:
                pool = truck_ids
            pick = str(rng.choice(pool))
            client_busy[pick].append((s0, e0))
            t["client_truck"] = pick
            t["arrival_wave"] = int(w)

        # 2) Dispecer prepravlja: sprecava preopterecenje i preklapanje, uz nasumicne izmene
        busy = {tid: [] for tid in truck_ids}   # lista (pocetak, kraj) po kamionu
        for t in day_tours:
            s, e = t["planned_departure_h"], t["planned_departure_h"] + t["est_duration_h"]
            tid = t["client_truck"]
            too_heavy = t["weight_kg"] > cap[tid]["capacity_kg"] or t["pallets"] > cap[tid]["capacity_pal"]
            clash = any(intervals_overlap(s, e, bs, be) for bs, be in busy[tid])
            random_change = rng.random() < 0.05
            final = tid
            if too_heavy or clash or random_change:
                options = [x for x in truck_ids
                           if t["weight_kg"] <= cap[x]["capacity_kg"] and t["pallets"] <= cap[x]["capacity_pal"]
                           and not any(intervals_overlap(s, e, bs, be) for bs, be in busy[x])]
                if options:
                    # Preferira najmanji dovoljno veliki kamion (cuva velike za velike ture)
                    options.sort(key=lambda x: cap[x]["capacity_kg"])
                    final = options[0] if rng.random() < 0.7 else str(rng.choice(options))
                else:
                    # Nema slobodnog kamiona: uzima kamion koji staje i najranije zavrsava prethodnu turu,
                    # a polazak se pomera iza njegovog kraja (realno: tura kasni, ne preklapa se).
                    fit = [x for x in truck_ids
                           if t["weight_kg"] <= cap[x]["capacity_kg"] and t["pallets"] <= cap[x]["capacity_pal"]]
                    final = min(fit, key=lambda x: max([be for _, be in busy[x]] or [0]))
                    free_at = max([be for _, be in busy[final]] or [0])
                    t["planned_departure_h"] = round(max(s, free_at), 2)
                    s, e = t["planned_departure_h"], t["planned_departure_h"] + t["est_duration_h"]
            busy[final].append((s, e))
            t["final_truck"] = final
            t["changed"] = final != tid
            t["is_double"] = len(busy[final]) > 1
            t["synthetic"] = True
            rows.append(t)

    tours = pd.DataFrame(rows)
    tours["day_of_week"] = pd.to_datetime(tours["date"]).dt.dayofweek
    tours["month"] = pd.to_datetime(tours["date"]).dt.month
    # Vozac sledi kamion (jedan vozac po kamionu)
    drv = trucks.set_index("truck_id")["driver_id"]
    tours["client_driver"] = tours["client_truck"].map(drv)
    tours["final_driver"] = tours["final_truck"].map(drv)
    return trucks, drivers, tours


def inject_errors(tours, seed):
    """Vraca kopiju tabele sa poznatim greskama i spisak sta je gde ubaceno.

    Svaki red dobija najvise jednu vrstu greske, da bi brojevi mogli tacno da se provere.
    """
    rng = np.random.default_rng(seed)
    dirty = tours.copy().reset_index(drop=True)
    free = set(range(len(dirty)))

    def take(k, allowed=None):
        pool = sorted(free if allowed is None else free & allowed)
        idx = sorted(int(i) for i in rng.choice(pool, size=k, replace=False))
        free.difference_update(idx)
        return idx

    # x10 se primenjuje samo na teze ture, da rezultat sigurno bude ekstreman
    heavy = set(np.flatnonzero(dirty["weight_kg"] >= dirty["weight_kg"].median()).tolist())
    rows = {
        "extreme_weight_kg": take(10, heavy),
        "missing_weight_kg": take(round(0.02 * len(dirty))),
        "missing_dest_city": take(round(0.01 * len(dirty))),
        "negative_distance_km": take(5),
        "departure_over_24h": take(5),
        "duplicate_rows": take(30),
    }

    dirty.loc[rows["extreme_weight_kg"], "weight_kg"] *= 10
    dirty.loc[rows["missing_weight_kg"], "weight_kg"] = np.nan
    dirty.loc[rows["missing_dest_city"], "dest_city"] = None
    dirty.loc[rows["negative_distance_km"], "distance_km"] *= -1
    dirty.loc[rows["departure_over_24h"], "planned_departure_h"] = rng.uniform(24.5, 30, size=5).round(2)
    dirty = pd.concat([dirty, dirty.loc[rows["duplicate_rows"]]], ignore_index=True)

    errors = {
        "seed": seed,
        "rows_clean": len(tours),
        "rows_dirty": len(dirty),
        "errors": {name: {"count": len(idx),
                          "shipment_ids": [int(x) for x in tours["shipment_id"].iloc[idx]]}
                   for name, idx in rows.items()},
    }
    return dirty, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=730, help="broj radnih dana (default 730)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=os.path.join("data", "synthetic"))
    ap.add_argument("--dirty", action="store_true", help="dodatno upisi kopiju sa ubacenim greskama")
    args = ap.parse_args()

    trucks, drivers, tours = generate(args.days, args.seed)
    os.makedirs(args.out, exist_ok=True)
    trucks.to_csv(os.path.join(args.out, "trucks.csv"), index=False)
    drivers.to_csv(os.path.join(args.out, "drivers.csv"), index=False)
    tours.to_csv(os.path.join(args.out, "tours.csv"), index=False)
    print(f"Ture: {len(tours)}, udeo izmena: {tours['changed'].mean():.1%}, izlaz: {args.out}")

    if args.dirty:
        dirty, errors = inject_errors(tours, args.seed)
        dirty.to_csv(os.path.join(args.out, "tours_dirty.csv"), index=False)
        with open(os.path.join(args.out, "injected_errors.json"), "w", encoding="utf-8") as f:
            json.dump(errors, f, indent=2)
        counts = ", ".join(f"{name}={e['count']}" for name, e in errors["errors"].items())
        print(f"Ubacene greske: {counts}")


if __name__ == "__main__":
    main()
