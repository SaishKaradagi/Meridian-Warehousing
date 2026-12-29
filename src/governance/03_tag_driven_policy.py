# Databricks notebook source
# MAGIC %md
# MAGIC # 3 - Tag-driven masking (stretch goal)
# MAGIC
# MAGIC One policy on a schema masks **every column that carries the tag**. No table names a mask.
# MAGIC
# MAGIC This is a demonstration on its own table and is not part of the job. Gold keeps its explicit masks:
# MAGIC Databricks blocks a query when two different masks apply to the same column.

# COMMAND ----------

# DBTITLE 1,Read the parameters
dbutils.widgets.text("catalog", "")
dbutils.widgets.text("bundle_files_path", "")

catalog = dbutils.widgets.get("catalog")
files_path = dbutils.widgets.get("bundle_files_path")

# COMMAND ----------

# DBTITLE 1,Load the project modules and settings
import sys

sys.path.append(f"{files_path}/src")

from common.config import load_config
from governance import tags

settings = load_config(f"{files_path}/config", "governance")
cost_band = settings["masking"]["cost_band"]
sensitive_group = settings["groups"]["sensitive_columns"]
demo_table = f"{catalog}.gov.abac_demo_item_costs"

# COMMAND ----------

# DBTITLE 1,A mask that knows nothing about groups
spark.sql(f"""
    CREATE OR REPLACE FUNCTION {catalog}.gov.round_unit_cost(cost DECIMAL(7,2))
    RETURNS DECIMAL(7,2)
    COMMENT 'Used by the tag-driven policy, which decides who is masked'
    RETURN CAST(round(cost / {cost_band}) * {cost_band} AS DECIMAL(7,2))
""")

# COMMAND ----------

# DBTITLE 1,One policy for the whole schema
spark.sql(f"""
    CREATE OR REPLACE POLICY mask_purchase_cost ON SCHEMA {catalog}.gov
    COMMENT 'Round every column tagged purchase_cost, except for {sensitive_group}'
    COLUMN MASK {catalog}.gov.round_unit_cost
    TO `account users` EXCEPT `{sensitive_group}`
    FOR TABLES
    MATCH COLUMNS has_tag_value('t08_data_class', 'purchase_cost') AS cost
    ON COLUMN cost
""")

# COMMAND ----------

# DBTITLE 1,A new table: only the tag protects it
spark.sql(f"""
    CREATE TABLE IF NOT EXISTS {demo_table}
    COMMENT 'Demonstration of the tag-driven policy'
    AS SELECT item_key, wholesale_cost FROM {catalog}.silver.items WHERE __END_AT IS NULL AND item_key < 200
""")
current = tags.assigned_column_tags(spark, catalog)
column = "gov.abac_demo_item_costs.wholesale_cost"
for key, value in {"t08_sensitivity": "confidential", "t08_data_class": "purchase_cost"}.items():
    tags.assign_tag(spark, "COLUMN", f"{catalog}.{column}", key, value, current.get((column, key)))

# COMMAND ----------

# DBTITLE 1,The cost is masked. A new tag can take a few minutes to apply
display(spark.table(demo_table).orderBy("item_key").limit(5))
