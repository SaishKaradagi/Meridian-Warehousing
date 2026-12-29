"""Apply the Gold contract: table options, column types and the point-in-time item join."""
from pyspark.sql import functions as F


def column_definition(catalog, column, key):
    """One column of the schema text: name, type, NOT NULL for keys, comment and mask."""
    not_null = " NOT NULL" if column["name"] in key else ""
    mask = f" MASK {catalog}.gov.{column['mask']}" if "mask" in column else ""
    return f"{column['name']} {column['type']}{not_null} COMMENT '{column['comment']}'{mask}"


def table_options(catalog, name, contract):
    """Name, comment, columns, keys, masks and row filter for one Gold table."""
    table = contract[name]
    columns = [column_definition(catalog, c, table["key"]) for c in table["columns"]]
    keys = [f"CONSTRAINT {name}_pk PRIMARY KEY ({', '.join(table['key'])})"]
    for reference in table.get("references", []):
        target = reference["table"]
        keys.append(
            f"CONSTRAINT {name}_{target}_fk FOREIGN KEY ({', '.join(reference['columns'])})"
            f" REFERENCES {catalog}.gold.{target}"
        )
    options = {
        "name": f"{catalog}.gold.{name}",
        "comment": table["comment"],
        "schema": ", ".join(columns + keys),
        "table_properties": {"quality": "gold"},
    }
    if "row_filter" in table:
        row_filter = table["row_filter"]
        options["row_filter"] = f"ROW FILTER {catalog}.gov.{row_filter['function']} ON ({', '.join(row_filter['columns'])})"
    return options


def select_columns(rows, name, contract):
    """Keep the contract columns, in order and with their types."""
    return rows.select(*[F.col(c["name"]).cast(c["type"]).alias(c["name"]) for c in contract[name]["columns"]])


def item_version_key(item_key, valid_from):
    """Readable key of one item version, for example 1002-20021010."""
    return F.concat_ws("-", item_key, F.date_format(valid_from, "yyyyMMdd"))


def join_item_version(facts, items):
    """Point-in-time join: add the item version that was valid on the snapshot date."""
    versions = items.select(
        F.col("item_key").alias("_item_key"),
        F.col("wholesale_cost"),
        F.col("__START_AT").alias("_valid_from"),
        F.col("__END_AT").alias("_valid_to"),
        item_version_key(F.col("item_key"), F.col("__START_AT")).alias("item_version_key"),
    )
    valid_on_date = (
        (F.col("item_key") == F.col("_item_key"))
        & (F.col("snapshot_date") >= F.col("_valid_from"))
        & (F.col("_valid_to").isNull() | (F.col("snapshot_date") < F.col("_valid_to")))
    )
    return facts.join(versions, valid_on_date, "left").drop("_item_key", "_valid_from", "_valid_to")
