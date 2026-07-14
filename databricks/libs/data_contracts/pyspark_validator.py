from __future__ import annotations

from functools import reduce
from typing import Any

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

SPARK_TYPES = {
    "string": "string",
    "boolean": "boolean",
    "integer": "int",
    "long": "bigint",
    "decimal": "decimal(38,10)",
    "date": "date",
    "timestamp": "timestamp",
}


def validate_contract(
    df: DataFrame,
    contract: dict[str, Any],
    run_id: str,
    batch_id: str,
) -> tuple[DataFrame, DataFrame, DataFrame]:
    """Validate a DataFrame against a contract and return accepted rows, rejected rows, and metrics."""
    typed = apply_contract_schema(df, contract)
    row_rules = _row_level_rules(typed, contract)
    results = evaluate_contract_rules(typed, contract, row_rules, run_id, batch_id)

    error_rules = [rule for rule in row_rules if rule["severity"] == "error"]
    if error_rules:
        accepted_condition = reduce(lambda left, right: left & right, [rule["condition"] for rule in error_rules])
        rejection_reason = _first_failed_rule(error_rules)
    else:
        accepted_condition = F.lit(True)
        rejection_reason = F.lit(None).cast("string")

    contract_name = contract["metadata"]["name"]
    contract_version = contract["metadata"]["version"]
    accepted = (
        typed.where(accepted_condition)
        .withColumn("_meta_contract_name", F.lit(contract_name))
        .withColumn("_meta_contract_version", F.lit(contract_version))
    )
    rejected = (
        typed.where(~accepted_condition)
        .withColumn("_meta_rejection_reason", rejection_reason)
        .withColumn("_meta_contract_name", F.lit(contract_name))
        .withColumn("_meta_contract_version", F.lit(contract_version))
        .withColumn("_meta_run_id", F.lit(run_id))
        .withColumn("_meta_batch_id", F.lit(batch_id))
        .withColumn("_meta_rejected_at_utc", F.current_timestamp())
    )
    return accepted, rejected, results


def apply_contract_schema(df: DataFrame, contract: dict[str, Any]) -> DataFrame:
    available = set(df.columns)
    selected = []
    for field in contract["spec"]["schema"]:
        name = field["name"]
        spark_type = SPARK_TYPES[field["type"]]
        if name in available:
            selected.append(F.col(name).cast(spark_type).alias(name))
        else:
            selected.append(F.lit(None).cast(spark_type).alias(name))
    return df.select(*selected)


def evaluate_contract_rules(
    df: DataFrame,
    contract: dict[str, Any],
    row_rules: list[dict[str, Any]],
    run_id: str,
    batch_id: str,
) -> DataFrame:
    spark = SparkSession.getActiveSession() or df.sparkSession
    total_rows = df.count()
    contract_name = contract["metadata"]["name"]
    contract_version = contract["metadata"]["version"]

    result_rows = []
    for rule in row_rules:
        passed_rows = df.where(rule["condition"]).count()
        observed_value = 1.0 if total_rows == 0 else passed_rows / total_rows
        threshold = float(rule["threshold"])
        result_rows.append(
            {
                "run_id": run_id,
                "batch_id": batch_id,
                "contract_name": contract_name,
                "contract_version": contract_version,
                "rule_id": rule["id"],
                "severity": rule["severity"],
                "threshold": threshold,
                "observed_value": observed_value,
                "status": "passed" if observed_value >= threshold else "failed",
            }
        )

    schema = (
        "run_id string, batch_id string, contract_name string, contract_version string, "
        "rule_id string, severity string, threshold double, observed_value double, status string"
    )
    return spark.createDataFrame(result_rows, schema=schema).withColumn(
        "evaluated_at_utc", F.current_timestamp()
    )


def _row_level_rules(df: DataFrame, contract: dict[str, Any]) -> list[dict[str, Any]]:
    rules = []
    for field in contract["spec"]["schema"]:
        if not field["nullable"]:
            rules.append(
                {
                    "id": f"schema-{field['name']}-not-null",
                    "severity": "error",
                    "threshold": 1.0,
                    "condition": F.col(field["name"]).isNotNull(),
                }
            )

    for rule in contract["spec"]["quality"]:
        rules.append(
            {
                "id": rule["id"],
                "severity": rule["severity"],
                "threshold": rule["threshold"],
                "condition": _rule_condition(df, rule),
            }
        )
    return rules


def _rule_condition(df: DataFrame, rule: dict[str, Any]):
    rule_type = rule["type"]
    if rule_type == "not_null":
        return F.col(rule["column"]).isNotNull()
    if rule_type == "accepted_values":
        return F.col(rule["column"]).isin(*rule["values"])
    if rule_type == "regex":
        condition = F.col(rule["column"]).rlike(rule["pattern"])
        if rule.get("allowNull", False):
            return F.col(rule["column"]).isNull() | condition
        return condition
    if rule_type == "unique":
        window = Window.partitionBy(*rule["columns"])
        return F.count(F.lit(1)).over(window) == 1
    if rule_type == "sql_expression":
        return F.expr(rule["expression"])
    raise ValueError(f"Unsupported quality rule type: {rule_type}")


def _first_failed_rule(rules: list[dict[str, Any]]):
    expression = F.lit("UNKNOWN_CONTRACT_FAILURE")
    for rule in reversed(rules):
        expression = F.when(~rule["condition"], F.lit(rule["id"])).otherwise(expression)
    return expression
