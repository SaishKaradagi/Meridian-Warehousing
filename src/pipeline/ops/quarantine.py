"""Quarantine: every fact row that Silver rejected, with the reason."""
from functools import reduce

from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config
from common.contract import LINEAGE

catalog = spark.conf.get("meridian.catalog")
facts = load_config(spark.conf.get("meridian.config_path"), "silver_contract")["facts"]


@dp.materialized_view(
    name=f"{catalog}.ops.quarantine",
    comment="Fact rows rejected by Silver, one row per rejected Bronze row, with the rules it broke",
    table_properties={"quality": "ops"},
)
def quarantine():
    rejected = [
        spark.read.table(f"{fact['name']}_checked")
        .filter("size(_failed_rules) > 0")
        .select(
            F.lit(fact["name"]).alias("entity"),
            F.col("_failed_rules").alias("failed_rules"),
            F.col("_raw_row").alias("raw_row"),
            *LINEAGE,
        )
        for fact in facts
    ]
    return reduce(lambda a, b: a.unionByName(b), rejected)
