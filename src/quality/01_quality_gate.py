# Databricks notebook source
# MAGIC %md
# MAGIC # 1 - Data quality gate
# MAGIC
# MAGIC The last task of the job. It measures every check, writes the results to `ops.quality_gate_results`, and
# MAGIC **then** fails the run if a check failed. The results are kept in both cases.

# COMMAND ----------

# DBTITLE 1,Read the parameters
dbutils.widgets.text("catalog", "")
dbutils.widgets.text("bundle_files_path", "")
dbutils.widgets.text("job_run_id", "0")
dbutils.widgets.text("repair_count", "0")

catalog = dbutils.widgets.get("catalog")
files_path = dbutils.widgets.get("bundle_files_path")
job_run_id = int(dbutils.widgets.get("job_run_id"))
repair_count = int(dbutils.widgets.get("repair_count"))

# COMMAND ----------

# DBTITLE 1,Load the project modules and settings
import sys

sys.path.append(f"{files_path}/src")

from common.config import load_config
from quality.checks import all_checks

config_path = f"{files_path}/config"
checks = all_checks(
    catalog,
    load_config(config_path, "gold_contract"),
    load_config(config_path, "governance"),
    load_config(config_path, "quality_gate"),
)

# COMMAND ----------

# DBTITLE 1,Run every check
from datetime import datetime

checked_at = datetime.now()
results = []

for c in checks:
    value = spark.sql(c["query"]).first()[0]
    # No value means that there was nothing to measure, and that is not a pass
    passed = value is not None and float(value) <= c["allowed"]
    results.append((
        job_run_id, repair_count, checked_at, c["check_name"], c["checked_table"], c["problem"],
        None if value is None else float(value), c["allowed"], "PASS" if passed else "FAIL",
    ))

# COMMAND ----------

# DBTITLE 1,Record the results
results_table = f"{catalog}.ops.quality_gate_results"
spark.sql(f"""
    CREATE TABLE IF NOT EXISTS {results_table} (
        job_run_id     BIGINT    COMMENT 'Run of meridian_t08_job',
        repair_count   INT       COMMENT '0 for the first attempt, then the number of the repair',
        checked_at     TIMESTAMP COMMENT 'When the gate ran',
        check_name     STRING    COMMENT 'Name of the check',
        checked_table  STRING    COMMENT 'Table that was checked',
        problem        STRING    COMMENT 'What the measured number counts',
        measured_value DOUBLE    COMMENT 'Result of the check',
        allowed_value  DOUBLE    COMMENT 'Highest value that passes',
        status         STRING    COMMENT 'PASS or FAIL'
    ) COMMENT 'One row per check, job run and repair'
""")
spark.createDataFrame(results, spark.table(results_table).schema).write.mode("append").saveAsTable(results_table)

display(spark.createDataFrame(results, spark.table(results_table).schema).orderBy("status", "check_name"))

# COMMAND ----------

# DBTITLE 1,Fail the run when a check failed
failed = [r for r in results if r[-1] == "FAIL"]
if failed:
    details = "; ".join(f"{r[3]} on {r[4]}: {r[6]} (allowed {r[7]})" for r in failed)
    raise ValueError(f"{len(failed)} of {len(results)} quality checks failed. {details}")
print(f"All {len(results)} quality checks passed")
