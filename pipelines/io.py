"""Ucitavanje podataka o turama i sifarnika kamiona i vozaca."""
from pyspark.sql import functions as F
from pyspark.sql.types import (BooleanType, DateType, DoubleType, IntegerType, LongType,
                               StringType, StructField, StructType)

TOUR_TYPES = {
    "shipment_id": LongType(),
    "date": DateType(),
    "dest_city": StringType(),
    "distance_km": IntegerType(),
    "n_stops": IntegerType(),
    "weight_kg": DoubleType(),
    "pallets": IntegerType(),
    "planned_departure_h": DoubleType(),
    "est_duration_h": DoubleType(),
    "client_truck": StringType(),
    "arrival_wave": IntegerType(),
    "final_truck": StringType(),
    "changed": BooleanType(),
    "is_double": BooleanType(),
    "synthetic": BooleanType(),
    "day_of_week": IntegerType(),
    "month": IntegerType(),
    "client_driver": StringType(),
    "final_driver": StringType(),
}


TRUCK_TYPES = {
    "truck_id": StringType(),
    "truck_type": StringType(),
    "capacity_kg": DoubleType(),
    "pallet_spots": IntegerType(),
    "driver_id": StringType(),
    "active": BooleanType(),
}

DRIVER_TYPES = {
    "driver_id": StringType(),
    "home_city": StringType(),
    "can_stay_home": BooleanType(),
}


def load_tours(spark, path):
    """Cita CSV sa turama uz eksplicitnu semu.

    Ovo je jedino mesto gde se definisu tipovi tura (TOUR_TYPES); svi pipeline-ovi citaju
    ture preko ove funkcije.

    Sifarnici se citaju na isti nacin (load_trucks, load_drivers; tipovi TRUCK_TYPES i DRIVER_TYPES).

    - Sema se sklapa prema zaglavlju fajla: redosled kolona nije bitan, a kolona iz
      TOUR_TYPES koje nema u fajlu se preskace.
    - Kolone kojih nema u TOUR_TYPES ostaju string.
    - Prazni stringovi i "NaN" postaju null.
    - Vrednost koja ne odgovara tipu kolone (npr. "abc" u int koloni) takodje postaje null.
    """
    return _read(spark, path, TOUR_TYPES)


def load_trucks(spark, path):
    """Cita sifarnik kamiona (trucks.csv) uz eksplicitnu semu; pravila su ista kao u load_tours."""
    return _read(spark, path, TRUCK_TYPES)


def load_drivers(spark, path):
    """Cita sifarnik vozaca (drivers.csv) uz eksplicitnu semu; pravila su ista kao u load_tours."""
    return _read(spark, path, DRIVER_TYPES)


def _read(spark, path, types):
    # Citanje samo zaglavlja; bez inferSchema Spark ne pogadja tipove
    columns = spark.read.csv(path, header=True).columns
    schema = StructType([StructField(c, types.get(c, StringType())) for c in columns])
    df = spark.read.csv(path, header=True, schema=schema, nullValue="NaN", enforceSchema=False)

    # Polja od samih razmaka ili prazna pod navodnicima Spark ne pretvara sam u null
    return df.select([
        F.when(F.trim(F.col(f"`{f.name}`")) != "", F.col(f"`{f.name}`")).alias(f.name)
        if isinstance(f.dataType, StringType) else F.col(f"`{f.name}`")
        for f in schema.fields
    ])
