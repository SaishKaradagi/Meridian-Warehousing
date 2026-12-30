"""Validates and deploys one bundle target. Used by the release workflow and from a laptop.

A Genie Agent cannot be created before its tables exist. In an empty catalog the script deploys
everything else, and the next deployment after the first job run adds the agent.

Usage: python scripts/deploy.py <dev|prod> [--dry-run]
"""
import json
import re
import subprocess
import sys

NEEDS_TABLES = "genie_agents"
TABLE = "gold.mv_inventory_kpis"


def run(*arguments):
    return subprocess.run(["databricks", *arguments], capture_output=True, encoding="utf-8")


def hide(text):
    """The log of a public repository is public, so it must not show the user or the workspace."""
    return re.sub(r"https?://\S+|[\w.+-]+@[\w.-]+", "***", text).strip()


def stop_on_error(result):
    if result.returncode != 0:
        sys.exit(hide(result.stderr or result.stdout))


def main(target, dry_run=False):
    validation = run("bundle", "validate", "-t", target, "-o", "json")
    stop_on_error(validation)
    bundle = json.loads(validation.stdout)
    print(f"Validated {target}")

    catalog = bundle["variables"]["catalog"]["value"]
    table = run("tables", "exists", f"{catalog}.{TABLE}", "-p", bundle["workspace"]["profile"], "-o", "json")
    stop_on_error(table)
    selection = []
    if not json.loads(table.stdout)["table_exists"]:
        kinds = [kind for kind in bundle["resources"] if kind != NEEDS_TABLES]
        selection = ["--select", ",".join(f"{kind}.*" for kind in kinds)]
        print(f"{catalog}.{TABLE} does not exist yet, so the Genie Agent is left out")

    result = run("bundle", "plan" if dry_run else "deploy", "-t", target, *selection)
    stop_on_error(result)
    print(hide(result.stderr + result.stdout))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], dry_run="--dry-run" in sys.argv[2:])
