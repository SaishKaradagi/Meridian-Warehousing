"""Bronze: one append-only streaming table per entity in config/entities.yml."""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from common.config import load_config

catalog = spark.conf.get("meridian.catalog")
landing_path = spark.conf.get("meridian.landing_path")
config_path = spark.conf.get("meridian.config_path")


def create_bronze_table(entity):
    """Define the streaming table that ingests new files of one entity."""

    @dp.table(
        name=f"{catalog}.bronze.{entity['name']}",
        comment=f"{entity['description']}. Raw rows as landed, all business columns as text.",
        table_properties={
            "quality": "bronze",
            # A full refresh would erase the append-only history
            "pipelines.reset.allowed": "false",
            # Keep 30 days of time travel instead of the default 7
            "delta.deletedFileRetentionDuration": "interval 30 days",
        },
    )
    def bronze_table():
        return (
            spark.readStream.format("cloudFiles")
            .option("cloudFiles.format", "csv")
            .option("header", "true")
            .option("escape", '"')
            .load(f"{landing_path}/{entity['name']}")
            .select(
                "*",
                F.col("_metadata.file_path").alias("_source_file"),
                F.current_timestamp().alias("_ingested_at"),
                F.regexp_extract("_metadata.file_path", r"batch_(\d+)", 1).cast("int").alias("_batch_number"),
            )
        )


# A function per entity, so each table keeps its own settings inside the loop
for entity in load_config(config_path, "entities")["entities"]:
    create_bronze_table(entity)
