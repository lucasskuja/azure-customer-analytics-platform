# Databricks Assets

Python notebook source is stored as reviewable `.py` files. Widgets carry orchestration context, Delta writes are idempotent, and business logic is separated by layer.

The `libs/data_contracts` package is a reusable runtime validation layer. Standardization notebooks load a YAML contract, cast source fields to the declared schema, evaluate controlled quality-rule types, quarantine rejected rows, and publish quality results with `contract_version` and `rule_id`.

The job definition demonstrates task dependencies and a bounded autoscaling cluster; a production implementation should deploy it through Databricks Asset Bundles or the workspace API.
