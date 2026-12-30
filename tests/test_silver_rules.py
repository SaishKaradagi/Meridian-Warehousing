"""The Silver contract and quality rules, run on a few hand-made rows with the real configuration."""
import pytest
from pyspark.sql import functions as F

from common.config import load_config
from common.contract import apply_contract, check_rows, rules_for

BRONZE_ROWS = """
    SELECT *, TIMESTAMP '2026-01-01' AS _ingested_at FROM VALUES
        ('good.csv',      1, '2452550', '1', '1002', '40'),
        ('duplicate.csv', 2, '2452550', '1', '1002', '40'),
        ('no_item.csv',   1, '2452550', '1', NULL,   '40'),
        ('negative.csv',  1, '2452550', '1', '1003', '-5'),
        ('text.csv',      1, '2452550', '1', '1004', 'many')
    AS bronze(_source_file, _batch_number, inv_date_sk, inv_warehouse_sk, inv_item_sk, inv_quantity_on_hand)
"""


@pytest.fixture(scope="module")
def checked(spark, config_path):
    fact = load_config(config_path, "silver_contract")["facts"][0]
    drop_rules = rules_for(load_config(config_path, "quality_rules")[fact["name"]], "drop")
    rows = apply_contract(spark.sql(BRONZE_ROWS), fact["columns"]).withColumn(fact["date_name"], F.lit("2002-10-03").cast("date"))
    return {row["_source_file"]: row for row in check_rows(rows, fact["key"], drop_rules).collect()}


def test_no_row_is_lost(checked):
    assert len(checked) == 5


def test_good_row_breaks_no_rule(checked):
    assert checked["good.csv"]["_failed_rules"] == []


def test_first_batch_wins_over_a_duplicate(checked):
    assert checked["duplicate.csv"]["_failed_rules"] == ["unique_key"]


@pytest.mark.parametrize("file, rule", [("no_item.csv", "item_key_present"), ("negative.csv", "quantity_not_negative")])
def test_bad_row_names_its_rule(checked, file, rule):
    assert rule in checked[file]["_failed_rules"]


def test_text_in_a_number_column_is_reported(checked):
    assert checked["text.csv"]["quantity_on_hand"] is None
    assert checked["text.csv"]["_unreadable_columns"] == "quantity_on_hand"
