"""Silver items: price history kept as SCD Type 2 with AUTO CDC."""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config
from common.contract import LINEAGE, apply_contract, rules_for

catalog = spark.conf.get("meridian.catalog")
config_path = spark.conf.get("meridian.config_path")
history = load_config(config_path, "silver_contract")["history"]
rules = load_config(config_path, "quality_rules")[history["name"]]
target = f"{catalog}.silver.{history['name']}"


@dp.temporary_view(name="item_changes")
@dp.expect_all(rules_for(rules, "warn"))
@dp.expect_all_or_fail(rules_for(rules, "fail"))
def item_changes():
    bronze = spark.readStream.table(f"{catalog}.bronze.{history['source']}")
    return apply_contract(bronze, history["columns"]).drop("_raw_row", "_unreadable_columns")


dp.create_streaming_table(
    name=target,
    comment=f"{history['comment']}. __END_AT is null for the current version.",
    table_properties={"quality": "silver"},
)

# Ordered by the business effective date, so facts can join to the version valid on their date
dp.create_auto_cdc_flow(
    target=target,
    source="item_changes",
    keys=history["key"],
    sequence_by=F.col(history["sequence_by"]),
    except_column_list=[history["sequence_by"]],
    track_history_except_column_list=LINEAGE,
    stored_as_scd_type=2,
)
