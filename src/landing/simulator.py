"""Landing simulator: turns sample tables into weekly file drops."""
from pyspark.sql import Window
from pyspark.sql import functions as F


def get_snapshots(spark, source_schema, quarter):
    """Weekly snapshot dates of the quarter, oldest first. Batch N is the Nth snapshot."""
    dates = spark.table(f"{source_schema}.date_dim").filter(F.col("d_quarter_name") == quarter)
    inventory = spark.table(f"{source_schema}.inventory").select("inv_date_sk").distinct()
    return (
        dates.join(inventory, dates.d_date_sk == inventory.inv_date_sk)
        .select("d_date_sk", "d_date")
        .orderBy("d_date")
        .collect()
    )


def pick_items(spark, source_schema, snapshot_sk, rows_per_batch):
    """Repeatable item subset sized so that items x warehouses fits rows_per_batch."""
    warehouses = spark.table(f"{source_schema}.warehouse").count()
    return (
        spark.table(f"{source_schema}.inventory")
        .filter(F.col("inv_date_sk") == snapshot_sk)
        .select(F.col("inv_item_sk").alias("item_sk"))
        .distinct()
        .orderBy(F.xxhash64("item_sk"), "item_sk")
        .limit(rows_per_batch // warehouses)
    )


def weekly_rows(spark, source_schema, entity, snapshot_sk, items):
    """Rows of one fact for one week, limited to the item subset."""
    # d_date_sk increases by one per day, so the week is a simple key range
    first_sk = snapshot_sk if entity["date_window"] == "snapshot_day" else snapshot_sk - 6
    return (
        spark.table(f"{source_schema}.{entity['name']}")
        .filter(F.col(entity["date_column"]).between(first_sk, snapshot_sk))
        .join(items, F.col(entity["item_column"]) == F.col("item_sk"), "left_semi")
        .select(*entity["columns"])
    )


def add_defects(rows, entity, defects, invalid_value):
    """Append bad copies of real rows: null keys, exact duplicates and invalid quantities."""
    order = Window.orderBy(F.xxhash64(*rows.columns), *rows.columns)
    ranked = rows.withColumn("_rank", F.row_number().over(order))
    null_end = defects["null_key"]
    duplicate_end = null_end + defects["duplicate"]
    invalid_end = duplicate_end + defects["invalid_quantity"]

    def pick(start, end):
        return ranked.filter(F.col("_rank").between(start + 1, end)).drop("_rank")

    item, quantity = entity["item_column"], entity["quantity_column"]
    null_keys = pick(0, null_end).withColumn(item, F.lit(None).cast("int"))
    duplicates = pick(null_end, duplicate_end)
    invalid = pick(duplicate_end, invalid_end).withColumn(quantity, F.lit(invalid_value))
    return rows.unionByName(null_keys).unionByName(duplicates).unionByName(invalid)


def item_rows(spark, source_schema, settings, batch_number, snapshot_date, items):
    """Full item master in batch 1, then only the items whose price changed."""
    item = spark.table(f"{source_schema}.item")
    if batch_number == 1:
        effective = F.lit(settings["item_initial_effective_date"]).cast("date")
        return item.withColumn("effective_date", effective)

    changes = settings["item_price_changes"]
    current = next((c for c in changes if c["batch"] == batch_number), None)
    if current is None:
        return None

    # Factors build on each other, so batch 3 starts from the batch 2 price
    factor = 1.0
    for change in changes:
        if change["batch"] <= batch_number:
            factor *= change["factor"]
    changed = items.orderBy(F.xxhash64("item_sk"), "item_sk").limit(current["items"])
    return (
        item.join(changed, item.i_item_sk == changed.item_sk, "left_semi")
        .withColumn("i_current_price", F.round(F.col("i_current_price") * factor, 2).cast("decimal(7,2)"))
        .withColumn("effective_date", F.lit(snapshot_date))
    )


def dimension_rows(spark, source_schema, entity, settings, use_demo_states):
    """A dimension that lands once."""
    rows = spark.table(f"{source_schema}.{entity['name']}")
    if entity.get("filter"):
        rows = rows.filter(entity["filter"])
    if entity["name"] == "warehouse" and use_demo_states:
        states = settings["demo_warehouse_states"]
        mapping = F.create_map(*[F.lit(value) for pair in states.items() for value in pair])
        rows = rows.withColumn("w_state", mapping[F.col("w_warehouse_sk")])
    return rows


def write_batch(rows, landing_path, entity_name, batch_number):
    """Write one CSV drop to <volume>/<entity>/batch_NN and return its row count."""
    path = f"{landing_path}/{entity_name}/batch_{batch_number:02d}"
    rows.coalesce(1).write.mode("overwrite").option("header", True).option("escape", '"').csv(path)
    return rows.sparkSession.read.option("header", True).option("escape", '"').csv(path).count()
