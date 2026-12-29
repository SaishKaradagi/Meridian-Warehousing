# Databricks notebook source
# MAGIC %md
# MAGIC # 1 - Save the parameterised queries
# MAGIC
# MAGIC Bundles have no resource type for saved queries, so this notebook creates them in the SQL Editor.
# MAGIC The SQL is in `src/queries/<name>.sql`, the typed parameters are in `config/saved_queries.yml`.
# MAGIC Run it again after a change: existing queries are updated, not duplicated.

# COMMAND ----------

# DBTITLE 1,Read the parameters
dbutils.widgets.text("catalog", "")
dbutils.widgets.text("bundle_files_path", "")
dbutils.widgets.text("warehouse_id", "")

catalog = dbutils.widgets.get("catalog")
files_path = dbutils.widgets.get("bundle_files_path")
warehouse_id = dbutils.widgets.get("warehouse_id")

# COMMAND ----------

# DBTITLE 1,Load the settings
import sys

sys.path.append(f"{files_path}/src")

from common.config import load_config
from databricks.sdk import WorkspaceClient

workspace = WorkspaceClient()
queries = load_config(f"{files_path}/config", "saved_queries")

# One folder per catalog, so dev and prod queries stay apart
folder = f"/Workspace/Users/{workspace.current_user.me().user_name}/meridian_queries/{catalog}"
workspace.workspace.mkdirs(folder)

# COMMAND ----------

# DBTITLE 1,Translate a parameter to the format of the Queries API
def api_parameter(parameter):
    values = {
        "text": {"text_value": {"value": parameter["value"]}},
        "number": {"numeric_value": {"value": parameter["value"]}},
        "date": {"date_value": {"date_value": parameter["value"], "precision": "DAY_PRECISION"}},
    }
    return {"name": parameter["name"], "title": parameter["title"], **values[parameter["type"]]}

# COMMAND ----------

# DBTITLE 1,Create or update each query
def saved_in_folder():
    """Return title -> query id. The list has no folder, so each candidate is opened to check it."""
    titles = {settings["title"] for settings in queries.values()}
    candidates = [query for query in workspace.queries.list() if query.display_name in titles]
    return {query.display_name: query.id for query in candidates if workspace.queries.get(query.id).parent_path == folder}


existing = saved_in_folder()

for name, settings in queries.items():
    with open(f"{files_path}/src/queries/{name}.sql", encoding="utf-8") as file:
        sql = file.read()
    query = {
        "display_name": settings["title"],
        "description": settings["description"],
        "query_text": sql,
        "warehouse_id": warehouse_id,
        "catalog": catalog,
        "schema": "gold",
        "run_as_mode": "VIEWER",   # Row filters and masks apply to the person who runs the query
        "parameters": [api_parameter(parameter) for parameter in settings["parameters"]],
    }
    query_id = existing.get(settings["title"])
    if query_id:
        body = {"query": query, "update_mask": ",".join(query)}
        workspace.api_client.do("PATCH", f"/api/2.0/sql/queries/{query_id}", body=body)
    else:
        body = {"query": {**query, "parent_path": folder}}
        workspace.api_client.do("POST", "/api/2.0/sql/queries", body=body)
    print("updated" if query_id else "created", settings["title"])

# COMMAND ----------

# DBTITLE 1,Show the saved queries
saved = saved_in_folder()
assert len(saved) == len(queries), f"Expected {len(queries)} saved queries, found {len(saved)}"
print(folder.split("/")[-1], sorted(saved))
