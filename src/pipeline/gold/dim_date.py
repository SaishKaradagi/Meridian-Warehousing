"""Gold date dimension."""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config
from common.star_schema import select_columns, table_options

catalog = spark.conf.get("meridian.catalog")
contract = load_config(spark.conf.get("meridian.config_path"), "gold_contract")


@dp.materialized_view(**table_options(catalog, "dim_date", contract))
def dim_date():
    days = spark.read.table(f"{catalog}.silver.calendar")
    return select_columns(days.withColumn("month_start", F.trunc("calendar_date", "month")), "dim_date", contract)
