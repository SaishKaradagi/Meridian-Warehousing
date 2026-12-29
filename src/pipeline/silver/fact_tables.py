"""Silver facts: typed, valid, one row per business key."""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config
from common.contract import UNIQUE_KEY_RULE, apply_contract, check_rows, rules_for

catalog = spark.conf.get("meridian.catalog")
config_path = spark.conf.get("meridian.config_path")
quality_rules = load_config(config_path, "quality_rules")


def create_fact(fact):
    """Define the checked view and the Silver table of one fact."""
    rules = quality_rules[fact["name"]]
    drop_rules = rules_for(rules, "drop")
    checked_view = f"{fact['name']}_checked"

    # Every Bronze row with its test results. Silver and ops.quarantine both read this view,
    # so each row lands in exactly one of them.
    @dp.temporary_view(name=checked_view)
    def checked():
        calendar = spark.read.table(f"{catalog}.bronze.date_dim").select(
            F.col("d_date_sk").cast("int").alias("date_key"),
            F.col("d_date").cast("date").alias(fact["date_name"]),
        ).dropDuplicates(["date_key"])
        rows = apply_contract(spark.read.table(f"{catalog}.bronze.{fact['source']}"), fact["columns"])
        return check_rows(rows.join(F.broadcast(calendar), "date_key", "left"), fact["key"], drop_rules)

    @dp.materialized_view(
        name=f"{catalog}.silver.{fact['name']}",
        comment=f"{fact['comment']}. Rejected rows are in ops.quarantine.",
        table_properties={"quality": "silver"},
    )
    @dp.expect_all_or_drop({**drop_rules, **UNIQUE_KEY_RULE})
    @dp.expect_all(rules_for(rules, "warn"))
    @dp.expect_all_or_fail(rules_for(rules, "fail"))
    def silver_fact():
        return spark.read.table(checked_view).drop("_raw_row", "_failed_rules")


for fact in load_config(config_path, "silver_contract")["facts"]:
    create_fact(fact)
