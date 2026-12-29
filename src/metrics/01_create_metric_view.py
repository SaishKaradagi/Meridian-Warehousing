# Databricks notebook source
# MAGIC %md
# MAGIC # 1 - Create the metric view
# MAGIC
# MAGIC Every KPI is defined once, in `mv_inventory_kpis.yml`. Dashboards, Genie and Power BI all read it.

# COMMAND ----------

# DBTITLE 1,Read the parameters
dbutils.widgets.text("catalog", "")
dbutils.widgets.text("bundle_files_path", "")

catalog = dbutils.widgets.get("catalog")
files_path = dbutils.widgets.get("bundle_files_path")

# COMMAND ----------

# DBTITLE 1,Create or replace the metric view
import sys
from string import Template

sys.path.append(f"{files_path}/src")

from common.config import load_config

cover_weeks = load_config(f"{files_path}/config", "business")["slow_mover"]["cover_weeks"]

with open(f"{files_path}/src/metrics/mv_inventory_kpis.yml", encoding="utf-8") as file:
    definition = Template(file.read()).substitute(catalog=catalog, cover_weeks=cover_weeks)

metric_view = f"{catalog}.gold.mv_inventory_kpis"
spark.sql(f"CREATE OR REPLACE VIEW {metric_view} WITH METRICS LANGUAGE YAML AS $$\n{definition}\n$$")

# COMMAND ----------

# DBTITLE 1,Check that every measure returns a value
display(spark.sql(f"""
    SELECT snapshot_month,
           MEASURE(units_on_hand)         AS units_on_hand,
           MEASURE(stock_value)           AS stock_value,
           MEASURE(stock_out_rate)        AS stock_out_rate,
           MEASURE(average_weekly_demand) AS average_weekly_demand,
           MEASURE(weeks_of_cover)        AS weeks_of_cover,
           MEASURE(slow_mover_share)      AS slow_mover_share
    FROM {metric_view}
    GROUP BY snapshot_month
    ORDER BY snapshot_month
"""))
