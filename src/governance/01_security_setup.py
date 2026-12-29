# Databricks notebook source
# MAGIC %md
# MAGIC # 1 - Security setup
# MAGIC
# MAGIC Runs **before** the pipeline, because the Gold table definitions name these functions.
# MAGIC
# MAGIC 1. Governed tags, and a layer and sensitivity tag on every schema
# MAGIC 2. `gov.entitlements`: who may see which state or warehouse
# MAGIC 3. One row filter function and two mask functions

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
all_rows_group = settings["groups"]["all_rows"]
sensitive_group = settings["groups"]["sensitive_columns"]
cost_band = settings["masking"]["cost_band"]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Governed tags
# MAGIC A governed tag has a fixed list of allowed values. Any other value is refused.

# COMMAND ----------

# DBTITLE 1,Create the governed tags and tag the schemas
for key, tag in settings["tags"].items():
    tags.create_governed_tag(spark, key, tag["description"], tag["values"])

current = tags.assigned_schema_tags(spark, catalog)
for schema, schema_tags in settings["schema_tags"].items():
    for key, value in schema_tags.items():
        tags.assign_tag(spark, "SCHEMA", f"{catalog}.{schema}", key, value, current.get((schema, key)))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Entitlements
# MAGIC One row gives one user one state or one warehouse. A state includes all its warehouses.

# COMMAND ----------

# DBTITLE 1,Create the entitlement table once
entitlements = f"{catalog}.gov.entitlements"

if not spark.catalog.tableExists(entitlements):
    spark.sql(f"""
        CREATE TABLE {entitlements} (
            user_name    STRING NOT NULL COMMENT 'Login name of the user',
            access_level STRING NOT NULL COMMENT 'state or warehouse',
            access_value STRING NOT NULL COMMENT 'State code, or warehouse key as text',
            granted_at   TIMESTAMP       COMMENT 'When the entitlement was given'
        ) COMMENT 'Which rows of Gold each user may see. Read by the row filter function'
    """)
    spark.sql(f"ALTER TABLE {entitlements} ADD CONSTRAINT known_level CHECK (access_level IN ('state', 'warehouse'))")
    starter = settings["starter_entitlement"]
    spark.sql(f"""
        INSERT INTO {entitlements}
        VALUES (current_user(), '{starter["access_level"]}', '{starter["access_value"]}', current_timestamp())
    """)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Row filter and masks
# MAGIC The functions check the person running the query, so one definition serves every user.

# COMMAND ----------

# DBTITLE 1,Row filter: all rows for admins, entitled rows for everyone else
spark.sql(f"""
    CREATE OR REPLACE FUNCTION {catalog}.gov.can_see_warehouse(row_state STRING, row_warehouse INT)
    RETURNS BOOLEAN
    COMMENT 'Row filter. True for {all_rows_group}, or when the user is entitled to the state or the warehouse'
    RETURN is_account_group_member('{all_rows_group}')
        OR EXISTS (
            SELECT 1 FROM {entitlements} e
            WHERE e.user_name = current_user()
              AND (   (e.access_level = 'state'     AND e.access_value = row_state)
                   OR (e.access_level = 'warehouse' AND e.access_value = CAST(row_warehouse AS STRING)))
        )
""")

# COMMAND ----------

# DBTITLE 1,Partial mask: cost rounded to a band
spark.sql(f"""
    CREATE OR REPLACE FUNCTION {catalog}.gov.mask_unit_cost(cost DECIMAL(7,2))
    RETURNS DECIMAL(7,2)
    COMMENT 'Partial mask. Real cost for {sensitive_group}, otherwise rounded to the nearest {cost_band}'
    RETURN CASE WHEN is_account_group_member('{sensitive_group}') THEN cost
                ELSE CAST(round(cost / {cost_band}) * {cost_band} AS DECIMAL(7,2)) END
""")

# COMMAND ----------

# DBTITLE 1,Full mask: stock value removed
spark.sql(f"""
    CREATE OR REPLACE FUNCTION {catalog}.gov.mask_stock_value(stock_value DECIMAL(18,2))
    RETURNS DECIMAL(18,2)
    COMMENT 'Full mask. Real value for {sensitive_group}, otherwise NULL'
    RETURN CASE WHEN is_account_group_member('{sensitive_group}') THEN stock_value END
""")
