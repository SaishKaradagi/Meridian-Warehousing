"""Apply the Silver contract and quality rules to a Bronze table."""
from functools import reduce

from pyspark.sql import Window
from pyspark.sql import functions as F

LINEAGE = ["_source_file", "_ingested_at", "_batch_number"]
UNIQUE_KEY_RULE = {"unique_key": "_duplicate_rank = 1"}


def apply_contract(bronze, columns):
    """Rename and cast. Text that does not fit its type becomes null and is named in _unreadable_columns."""
    typed = [F.expr(f"try_cast({c['source']} AS {c['type']})").alias(c["name"]) for c in columns]
    unreadable = F.concat_ws(",", *[
        F.expr(f"CASE WHEN {c['source']} IS NOT NULL AND try_cast({c['source']} AS {c['type']}) IS NULL THEN '{c['name']}' END")
        for c in columns
    ])
    raw_row = F.to_json(F.struct(*[c["source"] for c in columns]))
    return bronze.select(*typed, unreadable.alias("_unreadable_columns"), raw_row.alias("_raw_row"), *LINEAGE)


def rules_for(rules, action):
    """Rules with one action, as the name-to-check dictionary that expectations use."""
    return {rule["name"]: rule["check"] for rule in rules if rule["action"] == action}


def check_rows(rows, key, drop_rules):
    """Rank duplicates among usable rows and list every rule a row breaks."""
    usable = reduce(lambda a, b: a & b, [F.expr(check) for check in drop_rules.values()])
    order = Window.partitionBy("_usable", *key).orderBy("_batch_number", "_ingested_at")
    ranked = rows.withColumn("_usable", usable).withColumn(
        "_duplicate_rank", F.when(F.col("_usable"), F.row_number().over(order)).otherwise(F.lit(1))
    )
    broken = [
        F.when(~F.expr(check), F.lit(name)) for name, check in {**drop_rules, **UNIQUE_KEY_RULE}.items()
    ]
    return ranked.withColumn("_failed_rules", F.array_compact(F.array(*broken))).drop("_usable")
