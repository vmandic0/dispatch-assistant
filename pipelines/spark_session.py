"""Zajednicka konfiguracija lokalne Spark sesije."""
import os
import sys

from pyspark.sql import SparkSession


def get_spark(app_name="tura-asistent", driver_memory="2g", cores=2):
    """Vraca lokalnu Spark sesiju podesenu za racunar sa 8 GB RAM-a.

    - local[cores]: sve radi u jednom procesu; 2 jezgra ostavljaju resurse sistemu i editoru.
    - driver_memory="2g": u lokalnom rezimu drajver je i izvrsilac; 2 GB je dovoljno za ove
      podatke, a ne tera sistem na swap.
    - spark.sql.shuffle.partitions=8: podrazumevanih 200 particija na malom skupu pravi
      vise rezijskog posla nego korisnog.
    - spark.ui.enabled=false: bez web interfejsa (manje memorije, nema otvorenog porta).
    - bindAddress i host 127.0.0.1: sesija je dostupna samo lokalno i ne zavisi od mreze.

    driver_memory vazi samo ako JVM jos nije pokrenut u ovom procesu.
    """
    # Python radnici (potrebni za RDD operacije) moraju biti isti interpreter kao drajver
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    spark = (SparkSession.builder
             .appName(app_name)
             .master(f"local[{cores}]")
             .config("spark.driver.memory", driver_memory)
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.ui.enabled", "false")
             .config("spark.ui.showConsoleProgress", "false")
             .config("spark.driver.bindAddress", "127.0.0.1")
             .config("spark.driver.host", "127.0.0.1")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark
