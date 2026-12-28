# Databricks notebook source
# MAGIC %md
# MAGIC # 1 - Land one batch of files
# MAGIC
# MAGIC Simulates a source system that exports files once a week.
# MAGIC
# MAGIC * One batch is **one full weekly snapshot**, never part of a week, so closing stock is always complete.
# MAGIC * Files go to `<volume>/<entity>/batch_NN/`.
# MAGIC * A landed batch is never written again. `ops.landing_log` records what was landed.

# COMMAND ----------

# DBTITLE 1,Read the parameters
dbutils.widgets.text("catalog", "")
dbutils.widgets.text("batch_number", "next")
dbutils.widgets.text("rows_per_batch", "")
dbutils.widgets.text("use_demo_states", "false")
dbutils.widgets.text("bundle_files_path", "")

catalog = dbutils.widgets.get("catalog")
rows_per_batch = int(dbutils.widgets.get("rows_per_batch"))
use_demo_states = dbutils.widgets.get("use_demo_states").lower() == "true"
files_path = dbutils.widgets.get("bundle_files_path")

landing_path = f"/Volumes/{catalog}/landing/raw_files"
log_table = f"{catalog}.ops.landing_log"

# COMMAND ----------

# DBTITLE 1,Load the project modules and settings
import sys

sys.path.append(f"{files_path}/src")

from common.config import load_config
from landing import simulator

settings = load_config(f"{files_path}/config", "landing")
entities = load_config(f"{files_path}/config", "entities")["entities"]
source_schema = settings["source_schema"]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Choose the batch
# MAGIC `next` continues after the last landed batch. A number lands that batch.

# COMMAND ----------

# DBTITLE 1,Work out which batch to land
from pyspark.sql import functions as F

spark.sql(f"""
    CREATE TABLE IF NOT EXISTS {log_table} (
      batch_number INT COMMENT 'Weekly batch, 1 is the first snapshot of the quarter',
      entity STRING COMMENT 'Landed entity',
      snapshot_date DATE COMMENT 'Snapshot date of the batch',
      rows_landed BIGINT COMMENT 'Rows in the file, bad rows included',
      bad_rows_added INT COMMENT 'Bad rows added on purpose',
      rows_per_batch INT COMMENT 'Batch size setting used',
      landed_at TIMESTAMP COMMENT 'When the file was written'
    ) COMMENT 'One row per entity and landed batch'
""")

last = spark.table(log_table).agg(F.max("batch_number"), F.max("rows_per_batch")).first()
last_batch = last[0] or 0
requested = dbutils.widgets.get("batch_number").strip().lower()
batch_number = last_batch + 1 if requested == "next" else int(requested)

snapshots = simulator.get_snapshots(spark, source_schema, settings["quarter"])

if batch_number <= last_batch:
    dbutils.notebook.exit(f"Batch {batch_number} was already landed. Nothing to do.")
if batch_number > len(snapshots):
    dbutils.notebook.exit(f"All {len(snapshots)} batches of {settings['quarter']} are landed.")
if batch_number != last_batch + 1:
    raise ValueError(f"Batch {batch_number} would skip a week. The next batch is {last_batch + 1}.")
if last[1] and last[1] != rows_per_batch:
    raise ValueError(f"rows_per_batch must stay {last[1]}. A new size changes the items and breaks closing stock.")

snapshot = snapshots[batch_number - 1]
print(f"Landing batch {batch_number} of {len(snapshots)}, snapshot {snapshot.d_date}")

# COMMAND ----------

# DBTITLE 1,Write the files
from datetime import datetime

defects = settings["defects_per_batch"]
items = simulator.pick_items(spark, source_schema, snapshots[0].d_date_sk, rows_per_batch)
log_rows = []

for entity in entities:
    name, bad_rows = entity["name"], 0

    if entity["load"] == "weekly":
        rows = simulator.weekly_rows(spark, source_schema, entity, snapshot.d_date_sk, items)
        rows = simulator.add_defects(rows, entity, defects, settings["invalid_quantity_value"])
        bad_rows = sum(defects.values())
    elif name == "item":
        rows = simulator.item_rows(spark, source_schema, settings, batch_number, snapshot.d_date, items)
    elif batch_number == 1:
        rows = simulator.dimension_rows(spark, source_schema, entity, settings, use_demo_states)
    else:
        rows = None

    if rows is not None:
        count = simulator.write_batch(rows, landing_path, name, batch_number)
        log_rows.append((batch_number, name, snapshot.d_date, count, bad_rows, rows_per_batch, datetime.now()))
        print(f"{name}: {count} rows")

# COMMAND ----------

# DBTITLE 1,Record the batch
# Written last: if a write above fails, the batch is not logged and can be landed again
spark.createDataFrame(log_rows, spark.table(log_table).schema).write.mode("append").saveAsTable(log_table)
display(spark.table(log_table).filter(F.col("batch_number") == batch_number))
