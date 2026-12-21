"""Analiticki pipeline-ovi. Svaki prima ociscene ture i vraca mali agregirani DataFrame.

Izuzetak je load_vs_change, koji prima i deduplicirane ture pre ostalog ciscenja.
"""
from pyspark.sql import Window
from pyspark.sql import functions as F

MAX_ROWS = 100
PERIODS = ("day_of_week", "month")


def _change_stats():
    """Zajednicki agregati: broj tura i udeo izmena."""
    return [F.count("*").alias("n_tours"),
            F.round(F.avg(F.col("changed").cast("int")), 4).alias("change_rate")]


def change_rate_by_period(df, by):
    """Pitanje 1: koliki udeo dodela narucioca dispecer menja i da li to zavisi od
    dana u nedelji (0 = ponedeljak) i meseca?
    """
    if by not in PERIODS:
        raise ValueError(f"by mora biti jedno od {PERIODS}")
    return df.groupBy(by).agg(*_change_stats()).orderBy(by)


def change_profile_by_features(df):
    """Pitanje 2: koje ture se najcesce menjaju (tezina, udaljenost, broj istovarnih mesta)?"""
    q1, q2, q3 = df.approxQuantile("weight_kg", [0.25, 0.5, 0.75], 0.001)
    weight, distance = F.col("weight_kg"), F.col("distance_km")

    # (naziv obelezja, redosled kategorije, naziv kategorije)
    features = [
        ("weight_kg",
         F.when(weight <= q1, 1).when(weight <= q2, 2).when(weight <= q3, 3).when(weight > q3, 4),
         F.when(weight <= q1, f"Q1 (<= {q1:.0f})").when(weight <= q2, f"Q2 (<= {q2:.0f})")
         .when(weight <= q3, f"Q3 (<= {q3:.0f})").when(weight > q3, f"Q4 (> {q3:.0f})")),
        ("distance_km",
         F.when(distance < 50, 1).when(distance <= 150, 2).when(distance <= 250, 3).when(distance > 250, 4),
         F.when(distance < 50, "<50").when(distance <= 150, "50-150")
         .when(distance <= 250, "150-250").when(distance > 250, ">250")),
        ("n_stops", F.col("n_stops"), F.col("n_stops").cast("string")),
    ]
    parts = [df.groupBy(F.lit(name).alias("feature"), order.alias("position"), label.alias("category"))
             .agg(*_change_stats())
             for name, order, label in features]
    result = parts[0].unionByName(parts[1]).unionByName(parts[2])
    return result.orderBy("feature", "position").drop("position").limit(MAX_ROWS)


def truck_swap_flows(df):
    """Pitanje 3: koji kamioni se najcesce zamenjuju, a koji najcesce ulaze kao zamena?

    net_balance = entered - replaced (pozitivno: kamion cesce ulazi nego sto izlazi).
    """
    df.createOrReplaceTempView("tours_for_swaps")
    return df.sparkSession.sql(f"""
        WITH assigned AS (
            SELECT client_truck AS truck,
                   COUNT(*) AS client_tours,
                   SUM(CASE WHEN final_truck != client_truck THEN 1 ELSE 0 END) AS replaced
            FROM tours_for_swaps
            WHERE client_truck IS NOT NULL
            GROUP BY client_truck
        ),
        incoming AS (
            SELECT final_truck AS truck, COUNT(*) AS entered
            FROM tours_for_swaps
            WHERE final_truck != client_truck
            GROUP BY final_truck
        )
        SELECT truck,
               COALESCE(client_tours, 0) AS client_tours,
               COALESCE(replaced, 0) AS replaced,
               COALESCE(entered, 0) AS entered,
               COALESCE(entered, 0) - COALESCE(replaced, 0) AS net_balance
        FROM assigned FULL OUTER JOIN incoming USING (truck)
        ORDER BY truck
        LIMIT {MAX_ROWS}
    """)


def load_vs_change(dedup_df, clean_df):
    """Pitanje 4: da li guzva dana (broj tura i duplih tura) povecava verovatnocu izmene?

    Prima dva skupa jer mere traze razlicite redove:
    - dedup_df (posle uklanjanja duplikata, pre ostalih pravila) za broj tura i duplih tura:
      tura sa praznom tezinom ili neispravnom vrednoscu je stvarno vozena i opterecuje dan;
    - clean_df (posle svih pravila) za udeo izmena, da neispravni redovi ne uticu na njega.

    Vraca po jedan red za kategoriju opterecenja. avg_change_rate je prosek dnevnih udela,
    a corr_tours_change_rate je Pirsonova korelacija preko dana (ista u svim redovima).
    Dan bez ijednog ociscenog reda ulazi u broj dana i tura, ali ne i u udeo izmena.
    """
    load = dedup_df.groupBy("date").agg(
        F.count("*").alias("n_tours"),
        F.sum(F.col("is_double").cast("int")).alias("n_double"),
    )
    rates = clean_df.groupBy("date").agg(F.avg(F.col("changed").cast("int")).alias("change_rate"))
    daily = load.join(rates, "date", "left").cache()
    # stat.corr ne preskace null vrednosti, pa se dani bez udela izbacuju
    correlation = daily.dropna(subset=["change_rate"]).stat.corr("n_tours", "change_rate")

    tours = F.col("n_tours")
    category = F.when(tours <= 11, "do 11").when(tours <= 14, "12-14").otherwise("15+")
    return (daily.groupBy(category.alias("load_category"))
            .agg(F.count("*").alias("n_days"),
                 F.round(F.avg("n_tours"), 2).alias("avg_tours"),
                 F.round(F.avg("n_double"), 2).alias("avg_double"),
                 F.round(F.avg("change_rate"), 4).alias("avg_change_rate"))
            .withColumn("corr_tours_change_rate", F.round(F.lit(correlation), 4))
            .orderBy("avg_tours"))


def _top_truck(df, column, prefix):
    """Po gradu: najcesci kamion iz date kolone i njegov udeo u turama."""
    counts = df.groupBy("dest_city", column).count()
    city = Window.partitionBy("dest_city")
    # Kod istog broja tura bira se manja sifra, da rezultat bude ponovljiv
    ranked = city.orderBy(F.desc("count"), F.asc(column))
    return (counts.withColumn("total", F.sum("count").over(city))
            .withColumn("rank", F.row_number().over(ranked))
            .where("rank = 1")
            .select("dest_city",
                    F.col("total").alias("n_tours"),
                    F.col(column).alias(f"{prefix}_top_truck"),
                    (F.col("count") / F.col("total")).alias(f"{prefix}_share")))


def route_truck_stability(df):
    """Pitanje 5: da li je ruta stabilno vezana za isti kamion?

    share_diff = final_share - client_share (pozitivno: dispecer vezuje rutu jace za jedan kamion).
    """
    final = _top_truck(df, "final_truck", "final")
    client = _top_truck(df, "client_truck", "client").drop("n_tours")
    return (final.join(client, "dest_city")
            .select("dest_city", "n_tours",
                    "final_top_truck", F.round("final_share", 4).alias("final_share"),
                    "client_top_truck", F.round("client_share", 4).alias("client_share"),
                    F.round(F.col("final_share") - F.col("client_share"), 4).alias("share_diff"))
            .orderBy(F.desc("n_tours"), "dest_city")
            .limit(MAX_ROWS))
