"""Governed tags: create the tag policies and assign tags. Safe to run again."""


def value_list(values):
    return ", ".join(f"'{value}'" for value in values)


def create_governed_tag(spark, key, description, values):
    """Create the tag with its allowed values, or bring an existing tag back to the configured list."""
    existing = {row[0] for row in spark.sql("SHOW GOVERNED TAGS").collect()}
    if key not in existing:
        spark.sql(f"CREATE GOVERNED TAG {key} DESCRIPTION '{description}' VALUES ({value_list(values)})")
    else:
        spark.sql(f"ALTER GOVERNED TAG {key} SET VALUES ({value_list(values)})")


def assign_tag(spark, kind, name, key, value, current):
    """Set one tag. SET TAG raises an error when the key is already assigned, so an old value goes first."""
    if current == value:
        return
    if current is not None:
        spark.sql(f"UNSET TAG ON {kind} {name} {key}")
    spark.sql(f"SET TAG ON {kind} {name} {key} = {value}")


def assigned_schema_tags(spark, catalog):
    """Current schema tags as {(schema, key): value}."""
    rows = spark.table(f"{catalog}.information_schema.schema_tags").collect()
    return {(r["schema_name"], r["tag_name"]): r["tag_value"] for r in rows}


def assigned_column_tags(spark, catalog):
    """Current column tags as {("schema.table.column", key): value}."""
    rows = spark.table(f"{catalog}.information_schema.column_tags").collect()
    return {
        (f"{r['schema_name']}.{r['table_name']}.{r['column_name']}", r["tag_name"]): r["tag_value"] for r in rows
    }
