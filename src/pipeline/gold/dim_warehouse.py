"""Gold warehouse dimension."""
from pyspark import pipelines as dp

from common.config import load_config
from common.star_schema import select_columns, table_options

catalog = spark.conf.get("meridian.catalog")
contract = load_config(spark.conf.get("meridian.config_path"), "gold_contract")


@dp.materialized_view(**table_options(catalog, "dim_warehouse", contract))
def dim_warehouse():
    return select_columns(spark.read.table(f"{catalog}.silver.warehouses"), "dim_warehouse", contract)
