"""The Gold contract keeps its promises: keys, references, filters and masks are all declared."""
import pytest

from common.config import load_config
from common.star_schema import table_options


@pytest.fixture(scope="module")
def contract(config_path):
    return load_config(config_path, "gold_contract")


def names(table):
    return {column["name"] for column in table["columns"]}


def test_every_key_and_reference_is_a_column(contract):
    for name, table in contract.items():
        used = set(table["key"]) | {c for r in table.get("references", []) for c in r["columns"]}
        assert used <= names(table), name


def test_every_column_has_a_comment(contract):
    assert all(column.get("comment") for table in contract.values() for column in table["columns"])


@pytest.mark.parametrize("table", ["fct_inventory_snapshot", "fct_weekly_demand", "dim_warehouse"])
def test_tables_with_a_warehouse_have_the_row_filter(contract, table):
    assert "ROW FILTER c.gov.can_see_warehouse ON" in table_options("c", table, contract)["row_filter"]


@pytest.mark.parametrize("table, column", [("dim_item", "wholesale_cost"), ("fct_inventory_snapshot", "stock_value")])
def test_sensitive_columns_are_masked(contract, table, column):
    definition = next(c for c in contract[table]["columns"] if c["name"] == column)
    assert f"MASK c.gov.{definition['mask']}" in table_options("c", table, contract)["schema"]
