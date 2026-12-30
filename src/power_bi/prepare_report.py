"""Copies the Power BI project to a folder outside the repository and fills in the connection details.

The files in Git hold placeholders, so the workspace address is never committed.
Usage: python src/power_bi/prepare_report.py <target folder> [catalog]
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = "meridian_warehousing"
SOURCE = Path(__file__).resolve().parent
REPOSITORY = SOURCE.parents[1]
WAREHOUSE_NAME = "Serverless Starter Warehouse"


def connection_details():
    """Server hostname and HTTP path of the SQL warehouse, read with the signed-in CLI profile."""
    command = ["databricks", "warehouses", "list", "-p", "meridian", "-o", "json"]
    warehouses = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
    odbc = next(w["odbc_params"] for w in warehouses if w["name"] == WAREHOUSE_NAME)
    return odbc["hostname"], odbc["path"]


def main(target, catalog="meridian_t08_dev"):
    target = Path(target).resolve()
    if target.is_relative_to(REPOSITORY):
        sys.exit("Choose a folder outside the repository. The copy holds the workspace address and, after a refresh, data.")
    if target.exists():
        sys.exit(f"{target} exists already. Rename or remove it first, it may hold your changes.")

    hostname, http_path = connection_details()
    shutil.copytree(SOURCE, target, ignore=shutil.ignore_patterns("*.py", ".pbi"))
    settings = target / f"{PROJECT}.SemanticModel" / "definition" / "expressions.tmdl"
    text = settings.read_text(encoding="utf-8")
    for placeholder, value in {
        "REPLACE_WITH_SERVER_HOSTNAME": hostname,
        "REPLACE_WITH_HTTP_PATH": http_path,
        "meridian_t08_dev": catalog,
    }.items():
        text = text.replace(placeholder, value)
    settings.write_text(text, encoding="utf-8", newline="\n")
    print(f"Ready. Open {target / (PROJECT + '.pbip')}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:])
