# Databricks notebook source
import sys
from pathlib import Path

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def standardize_customers(source: DataFrame, run_id: str, batch_id: str) -> DataFrame:
    """Apply contract types, deterministic deduplication, and safe identity handling."""
    typed = source.select(
        F.trim("customer_id").alias("customer_id"),
        F.lower(F.trim("email")).alias("normalized_email"),
        F.upper(F.trim("country_code")).alias("country_code"),
        F.lower(F.trim("status")).alias("status"),
        F.col("consent_marketing").cast("boolean").alias("consent_marketing"),
        F.to_utc_timestamp("created_at", "UTC").alias("created_at_utc"),
        F.to_utc_timestamp("updated_at", "UTC").alias("updated_at_utc"),
    )

    ordering = Window.partitionBy("customer_id").orderBy(
        F.col("updated_at_utc").desc_nulls_last(), F.col("normalized_email").desc_nulls_last()
    )
    return (
        typed.withColumn("_rank", F.row_number().over(ordering))
        .where(F.col("_rank") == 1)
        .drop("_rank")
        .withColumn("email_hash", F.sha2(F.col("normalized_email"), 256))
        .drop("normalized_email")
        .withColumn("_meta_run_id", F.lit(run_id))
        .withColumn("_meta_batch_id", F.lit(batch_id))
        .withColumn("_meta_processed_at_utc", F.current_timestamp())
    )


def prepare_contract_input(source: DataFrame) -> DataFrame:
    """Normalize source fields that are contractually case-insensitive before validation."""
    return source.select(
        F.trim("customer_id").alias("customer_id"),
        F.lower(F.trim("email")).alias("email"),
        F.upper(F.trim("country_code")).alias("country_code"),
        F.lower(F.trim("status")).alias("status"),
        F.col("consent_marketing").alias("consent_marketing"),
        F.col("created_at").alias("created_at"),
        F.col("updated_at").alias("updated_at"),
    )


# COMMAND ----------
dbutils.widgets.text("domain", "crm")
dbutils.widgets.text("entity", "customer")
dbutils.widgets.text("run_id", "")
dbutils.widgets.text("batch_id", "")
dbutils.widgets.text("raw_path", "")
dbutils.widgets.text("contract_path", "/Workspace/Shared/customer-analytics/contracts/customer.yaml")
dbutils.widgets.text("library_path", "/Workspace/Shared/customer-analytics/databricks/libs")

domain = dbutils.widgets.get("domain")
entity = dbutils.widgets.get("entity")
run_id = dbutils.widgets.get("run_id")
batch_id = dbutils.widgets.get("batch_id")
raw_path = dbutils.widgets.get("raw_path")
contract_path = dbutils.widgets.get("contract_path")
library_path = dbutils.widgets.get("library_path")

if library_path and library_path not in sys.path:
    sys.path.append(library_path)

for candidate in (Path.cwd() / "databricks" / "libs", Path.cwd().parent / "databricks" / "libs"):
    if candidate.exists() and str(candidate) not in sys.path:
        sys.path.append(str(candidate))

from data_contracts import load_contract, validate_contract

contract = load_contract(contract_path)
raw = spark.read.json(raw_path)
contract_ready = prepare_contract_input(raw)
accepted_raw, rejected, quality_results = validate_contract(contract_ready, contract, run_id, batch_id)
accepted = standardize_customers(accepted_raw, run_id, batch_id)

(
    quality_results.write.format("delta")
    .mode("append")
    .saveAsTable("platform_quality.contract_results")
)

(
    rejected.write.format("delta")
    .mode("append")
    .partitionBy("_meta_rejection_reason")
    .saveAsTable("platform_quarantine.crm_customer")
)

accepted.createOrReplaceTempView("customer_updates")
spark.sql(
    """
    MERGE INTO standardized_crm.customer AS target
    USING customer_updates AS source
      ON target.customer_id = source.customer_id
    WHEN MATCHED AND source.updated_at_utc >= target.updated_at_utc THEN UPDATE SET *
    WHEN NOT MATCHED THEN INSERT *
    """
)
