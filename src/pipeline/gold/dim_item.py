"""Gold item dimension: every price version from Silver, with a key that facts can join to."""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config
from common.star_schema import item_version_key, select_columns, table_options

catalog = spark.conf.get("meridian.catalog")
contract = load_config(spark.conf.get("meridian.config_path"), "gold_contract")


@dp.materialized_view(**table_options(catalog, "dim_item", contract))
def dim_item():
    versions = (
        spark.read.table(f"{catalog}.silver.items")
        .withColumn("item_version_key", item_version_key(F.col("item_key"), F.col("__START_AT")))
        .withColumn("valid_from", F.col("__START_AT"))
        .withColumn("valid_to", F.col("__END_AT"))
        .withColumn("is_current", F.col("__END_AT").isNull())
    )
    return select_columns(versions, "dim_item", contract)
