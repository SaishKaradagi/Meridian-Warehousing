"""Gold demand fact: order lines summed to the same week, warehouse and item as the stock snapshot."""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config
from common.star_schema import join_item_version, select_columns, table_options

catalog = spark.conf.get("meridian.catalog")
contract = load_config(spark.conf.get("meridian.config_path"), "gold_contract")


# Both facts read this view. The stock fact must not read the Gold demand table,
# because a row filter on that table could hide demand while the pipeline runs.
@dp.temporary_view(name="weekly_demand")
def weekly_demand():
    snapshots = spark.read.table(f"{catalog}.silver.inventory_snapshots").select("snapshot_date").distinct()
    in_week = F.col("sold_date").between(F.date_sub("snapshot_date", 6), F.col("snapshot_date"))
    return (
        spark.read.table(f"{catalog}.silver.sales_lines")
        .join(F.broadcast(snapshots), in_week)
        .groupBy("snapshot_date", "warehouse_key", "item_key")
        .agg(F.coalesce(F.sum("quantity_sold"), F.lit(0)).alias("demand_units"), F.count("*").alias("order_lines"))
    )


@dp.materialized_view(**table_options(catalog, "fct_weekly_demand", contract))
@dp.expect_all_or_fail({"item_version_found": "item_version_key IS NOT NULL", "warehouse_found": "warehouse_state IS NOT NULL"})
def fct_weekly_demand():
    states = spark.read.table(f"{catalog}.silver.warehouses").select("warehouse_key", F.col("state").alias("warehouse_state"))
    demand = join_item_version(spark.read.table("weekly_demand"), spark.read.table(f"{catalog}.silver.items"))
    return select_columns(demand.join(states, "warehouse_key", "left"), "fct_weekly_demand", contract)
