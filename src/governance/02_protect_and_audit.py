# Databricks notebook source
# MAGIC %md
# MAGIC # 2 - Protect and audit
# MAGIC
# MAGIC Runs **after** the Gold tables exist.
# MAGIC
# MAGIC 1. Tag every sensitive column
# MAGIC 2. Filter the ordinary table that the Designer canvas writes
# MAGIC 3. Give consumers Gold only, object by object
# MAGIC 4. Audit: stop the job if a sensitive column is readable without a mask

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

# COMMAND ----------

# DBTITLE 1,Tag the sensitive columns
current = tags.assigned_column_tags(spark, catalog)
for column, data_class in settings["sensitive_columns"].items():
    for key, value in {"t08_sensitivity": "confidential", "t08_data_class": data_class}.items():
        tags.assign_tag(spark, "COLUMN", f"{catalog}.{column}", key, value, current.get((column, key)))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Row filter on an ordinary table
# MAGIC `ALTER TABLE` is right here. The pipeline's own tables declare the filter in their definition instead.

# COMMAND ----------

# DBTITLE 1,Filter the visual data prep output
for table, columns in settings["row_filtered_tables"].items():
    spark.sql(f"ALTER TABLE {catalog}.{table} SET ROW FILTER {catalog}.gov.can_see_warehouse ON ({', '.join(columns)})")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Grants
# MAGIC `SELECT` is given on each Gold object, not on the schema. The schema also holds the pipeline's hidden
# MAGIC storage tables, which carry no mask.

# COMMAND ----------

# DBTITLE 1,Give consumers read access to the Gold objects
for consumer in settings["consumers"]:
    spark.sql(f"GRANT USE CATALOG ON CATALOG {catalog} TO `{consumer}`")
    spark.sql(f"GRANT USE SCHEMA ON SCHEMA {catalog}.gold TO `{consumer}`")
    for name in settings["consumer_objects"]:
        spark.sql(f"GRANT SELECT ON TABLE {catalog}.gold.{name} TO `{consumer}`")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Audit
# MAGIC Every column tagged confidential must have a mask, or sit in a table nobody else can read.

# COMMAND ----------

# DBTITLE 1,Create the audit view
audit_view = f"{catalog}.gov.sensitive_column_audit"
spark.sql(f"""
    CREATE OR REPLACE VIEW {audit_view}
    COMMENT 'Every column tagged confidential, its mask, and whether anyone besides the owner can read the table'
    AS
    WITH readable AS (
        SELECT DISTINCT p.table_schema, p.table_name
        FROM {catalog}.information_schema.table_privileges p
        JOIN {catalog}.information_schema.tables t USING (table_schema, table_name)
        WHERE p.privilege_type IN ('SELECT', 'ALL_PRIVILEGES', 'ALL PRIVILEGES') AND p.grantee <> t.table_owner
    )
    SELECT s.schema_name, s.table_name, s.column_name,
           c.tag_value AS data_class,
           m.mask_name,
           r.table_name IS NOT NULL AS readable_by_others,
           CASE WHEN m.mask_name IS NOT NULL THEN 'MASKED'
                WHEN r.table_name IS NULL THEN 'NO ACCESS'
                ELSE 'UNPROTECTED' END AS status
    FROM {catalog}.information_schema.column_tags s
    LEFT JOIN {catalog}.information_schema.column_tags c
           ON c.schema_name = s.schema_name AND c.table_name = s.table_name AND c.column_name = s.column_name
          AND c.tag_name = 't08_data_class'
    LEFT JOIN {catalog}.information_schema.column_masks m
           ON m.table_schema = s.schema_name AND m.table_name = s.table_name AND m.column_name = s.column_name
    LEFT JOIN readable r
           ON r.table_schema = s.schema_name AND r.table_name = s.table_name
    WHERE s.tag_name = 't08_sensitivity' AND s.tag_value = 'confidential'
""")

# COMMAND ----------

# DBTITLE 1,Stop when a sensitive column is not protected
audit = spark.table(audit_view)
display(audit)

unprotected = audit.where("status = 'UNPROTECTED' OR (schema_name = 'gold' AND mask_name IS NULL)").count()
if unprotected:
    raise ValueError(f"{unprotected} sensitive columns are not protected. See {audit_view}")
if audit.count() < len(settings["sensitive_columns"]):
    raise ValueError("A configured sensitive column has no tag")
