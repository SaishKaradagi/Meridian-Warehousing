"""Data quality gate checks. Each check is a query that returns one number and the highest number allowed."""


def check(name, table, problem, allowed, query):
    return {"check_name": name, "checked_table": table, "problem": problem, "allowed": float(allowed), "query": query}


def reader_checks(settings):
    """The gate reads Gold through its row filter, so it must be allowed to see every row."""
    group = settings["groups"]["all_rows"]
    return [check("gate_sees_all_rows", "gold", f"The job owner is not in {group}, so the row filter hides rows", 0,
                  f"SELECT CASE WHEN is_account_group_member('{group}') THEN 0 ELSE 1 END")]


def table_checks(gold, contract):
    """Every Gold table has rows and one row per key. Tables and keys come from the Gold contract."""
    checks = []
    for name, table in contract.items():
        key = ", ".join(table["key"])
        checks.append(check("table_not_empty", name, "The table is empty", 0,
                            f"SELECT CASE WHEN count(*) = 0 THEN 1 ELSE 0 END FROM {gold}.{name}"))
        checks.append(check("unique_key", name, f"Rows that repeat the key ({key})", 0,
                            f"SELECT count(*) - count(DISTINCT {key}) FROM {gold}.{name}"))
    return checks


def orphan_checks(gold, contract):
    """Every fact row finds its dimension row. The references come from the Gold contract."""
    checks = []
    for name, table in contract.items():
        for reference in table.get("references", []):
            target = reference["table"]
            match = " AND ".join(f"f.{c} = d.{k}" for c, k in zip(reference["columns"], contract[target]["key"]))
            checks.append(check("no_orphan_rows", name, f"Fact rows without a row in {target}", 0,
                                f"SELECT count(*) FROM {gold}.{name} f LEFT ANTI JOIN {gold}.{target} d ON {match}"))
    return checks


def reconciliation_checks(catalog):
    """Numbers agree from one layer to the next, and the newest landed week has reached Gold."""
    gold, silver = f"{catalog}.gold", f"{catalog}.silver"
    return [
        check("units_match_silver", "fct_inventory_snapshot", "Units that differ between Gold and Silver", 0,
              f"SELECT abs((SELECT coalesce(sum(units_on_hand), 0) FROM {gold}.fct_inventory_snapshot)"
              f" - (SELECT coalesce(sum(quantity_on_hand), 0) FROM {silver}.inventory_snapshots))"),
        check("units_match_silver", "fct_weekly_demand", "Units that differ between Gold and Silver", 0,
              f"SELECT abs((SELECT coalesce(sum(demand_units), 0) FROM {gold}.fct_weekly_demand)"
              f" - (SELECT coalesce(sum(quantity_sold), 0) FROM {silver}.sales_lines))"),
        check("closing_units_match_fact", "mv_inventory_kpis", "Closing units that differ from the last snapshot", 0,
              f"SELECT abs((SELECT MEASURE(units_on_hand) FROM {gold}.mv_inventory_kpis)"
              f" - (SELECT sum(units_on_hand) FROM {gold}.fct_inventory_snapshot"
              f" WHERE snapshot_date = (SELECT max(snapshot_date) FROM {gold}.fct_inventory_snapshot)))"),
        check("latest_week_loaded", "fct_inventory_snapshot", "Days between the last landed week and the last week in Gold", 0,
              f"SELECT datediff((SELECT max(snapshot_date) FROM {catalog}.ops.landing_log),"
              f" (SELECT max(snapshot_date) FROM {gold}.fct_inventory_snapshot))"),
    ]


def quarantine_checks(catalog, limits):
    """A few rejected rows are normal. A large share means that the source has a problem."""
    return [check("quarantine_share", "ops.quarantine", "Percent of landed fact rows that were rejected", limits["max_quarantine_percent"],
                  f"SELECT round(100 * (SELECT count(*) FROM {catalog}.ops.quarantine)"
                  f" / ((SELECT count(*) FROM {catalog}.bronze.inventory) + (SELECT count(*) FROM {catalog}.bronze.catalog_sales)), 2)")]


def all_checks(catalog, contract, governance, limits):
    gold = f"{catalog}.gold"
    return (reader_checks(governance) + table_checks(gold, contract) + orphan_checks(gold, contract)
            + reconciliation_checks(catalog) + quarantine_checks(catalog, limits))
