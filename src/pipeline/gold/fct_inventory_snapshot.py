"""Gold stock fact: weekly closing stock with its value, stock-out and slow-mover flags."""
from pyspark import pipelines as dp
from pyspark.sql import Window
from pyspark.sql import functions as F

from common.config import load_config
from common.star_schema import join_item_version, select_columns, table_options

catalog = spark.conf.get("meridian.catalog")
config_path = spark.conf.get("meridian.config_path")
contract = load_config(config_path, "gold_contract")
slow_mover = load_config(config_path, "business")["slow_mover"]


def add_recent_demand(stock, demand):
    """Average weekly demand up to and including the snapshot week. A week without sales counts as zero."""
    recent = (
        Window.partitionBy("warehouse_key", "item_key")
        .orderBy("snapshot_date")
        .rowsBetween(1 - slow_mover["demand_window_weeks"], Window.currentRow)
    )
    return (
        stock.join(demand.drop("order_lines"), ["snapshot_date", "warehouse_key", "item_key"], "left")
        .withColumn("_units", F.coalesce("demand_units", F.lit(0)))
        .withColumn("recent_weekly_demand", F.avg("_units").over(recent))
        .withColumn("_weeks", F.count("*").over(recent))
    )


@dp.materialized_view(**table_options(catalog, "fct_inventory_snapshot", contract))
@dp.expect_all_or_fail({"item_version_found": "item_version_key IS NOT NULL", "warehouse_found": "warehouse_state IS NOT NULL"})
def fct_inventory_snapshot():
    states = spark.read.table(f"{catalog}.silver.warehouses").select("warehouse_key", F.col("state").alias("warehouse_state"))
    stock = spark.read.table(f"{catalog}.silver.inventory_snapshots").select(
        "snapshot_date", "warehouse_key", "item_key", F.col("quantity_on_hand").alias("units_on_hand")
    )
    stock = join_item_version(stock, spark.read.table(f"{catalog}.silver.items")).join(states, "warehouse_key", "left")
    month = Window.partitionBy(F.trunc("snapshot_date", "month"))
    can_judge = (F.col("units_on_hand") > 0) & (F.col("_weeks") >= slow_mover["minimum_weeks"])
    rows = (
        add_recent_demand(stock, spark.read.table("weekly_demand"))
        .withColumn("stock_value", F.col("units_on_hand") * F.col("wholesale_cost"))
        .withColumn("is_month_close", F.col("snapshot_date") == F.max("snapshot_date").over(month))
        .withColumn("is_stock_out", F.col("units_on_hand") == 0)
        .withColumn("is_slow_mover", F.when(can_judge, F.col("units_on_hand") > slow_mover["cover_weeks"] * F.col("recent_weekly_demand")))
    )
    return select_columns(rows, "fct_inventory_snapshot", contract)
