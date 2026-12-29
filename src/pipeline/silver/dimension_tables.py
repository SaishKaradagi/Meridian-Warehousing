"""Silver dimensions without history: latest row per key."""
from pyspark import pipelines as dp
from pyspark.sql import Window
from pyspark.sql import functions as F

from common.config import load_config
from common.contract import apply_contract

catalog = spark.conf.get("meridian.catalog")
config_path = spark.conf.get("meridian.config_path")


def create_dimension(dimension):
    """Define one Silver dimension."""

    @dp.materialized_view(
        name=f"{catalog}.silver.{dimension['name']}",
        comment=dimension["comment"],
        table_properties={"quality": "silver"},
    )
    @dp.expect_all_or_fail({"key_present": " AND ".join(f"{c} IS NOT NULL" for c in dimension["key"])})
    def silver_dimension():
        latest = Window.partitionBy(*dimension["key"]).orderBy(F.desc("_batch_number"), F.desc("_ingested_at"))
        rows = apply_contract(spark.read.table(f"{catalog}.bronze.{dimension['source']}"), dimension["columns"])
        return (
            rows.withColumn("_rank", F.row_number().over(latest))
            .filter("_rank = 1")
            .drop("_rank", "_raw_row", "_unreadable_columns")
        )


for dimension in load_config(config_path, "silver_contract")["dimensions"]:
    create_dimension(dimension)
