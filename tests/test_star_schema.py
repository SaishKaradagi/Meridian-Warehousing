"""The point-in-time join: a fact meets the item version that was valid on its own date."""
import datetime as dt

import pytest

from common.star_schema import join_item_version

DAY = dt.date


@pytest.fixture(scope="module")
def versions_by_date(spark):
    items = spark.sql("""
        SELECT * FROM VALUES
            (1002, 1.0, DATE '2002-01-01', DATE '2002-10-10'),
            (1002, 1.0, DATE '2002-10-10', DATE '2002-10-17'),
            (1002, 1.0, DATE '2002-10-17', NULL)
        AS items(item_key, wholesale_cost, __START_AT, __END_AT)
    """)
    dates = [DAY(2001, 12, 31), DAY(2002, 10, 3), DAY(2002, 10, 10), DAY(2002, 10, 16), DAY(2002, 12, 26)]
    facts = spark.sql("SELECT * FROM VALUES " + ", ".join(f"(DATE '{date}', 1002)" for date in dates) + " AS facts(snapshot_date, item_key)")
    rows = join_item_version(facts, items).collect()
    assert len(rows) == len(dates), "the join must not add or lose fact rows"
    return {row["snapshot_date"]: row["item_version_key"] for row in rows}


@pytest.mark.parametrize("date, version", [
    (DAY(2002, 10, 3), "1002-20020101"),
    (DAY(2002, 10, 10), "1002-20021010"),    # The new version starts on its first day
    (DAY(2002, 10, 16), "1002-20021010"),
    (DAY(2002, 12, 26), "1002-20021017"),
])
def test_version_valid_on_the_date(versions_by_date, date, version):
    assert versions_by_date[date] == version


def test_no_version_before_the_first_one(versions_by_date):
    assert versions_by_date[DAY(2001, 12, 31)] is None
