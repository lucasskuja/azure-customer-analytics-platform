from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ALLOWED_TYPES = {"string", "boolean", "integer", "long", "decimal", "date", "timestamp"}
ALLOWED_CLASSIFICATIONS = {"public", "internal", "confidential", "restricted"}
ALLOWED_RULE_TYPES = {"not_null", "unique", "accepted_values", "regex", "sql_expression"}


class ContractError(ValueError):
    """Raised when a data contract is structurally invalid."""


def load_contract(path: str | Path) -> dict[str, Any]:
    contract_path = Path(path)
    contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    validate_contract_document(contract, source=str(contract_path))
    return contract


def contract_identity(contract: dict[str, Any]) -> tuple[str, str]:
    metadata = contract["metadata"]
    return metadata["name"], metadata["version"]


def contract_schema_fields(contract: dict[str, Any]) -> list[dict[str, Any]]:
    return list(contract["spec"]["schema"])


def validate_contract_document(contract: dict[str, Any], source: str = "<memory>") -> None:
    if contract.get("apiVersion") != "platform.acme.io/v1":
        raise ContractError(f"{source}: unsupported apiVersion")
    if contract.get("kind") != "DataContract":
        raise ContractError(f"{source}: kind must be DataContract")

    metadata = contract.get("metadata") or {}
    spec = contract.get("spec") or {}
    for key in ("name", "version", "owner"):
        if not metadata.get(key):
            raise ContractError(f"{source}: metadata.{key} is required")
    for key in ("domain", "entity", "grain", "schema", "keys", "quality", "serviceLevel"):
        if key not in spec:
            raise ContractError(f"{source}: spec.{key} is required")

    fields = spec["schema"]
    field_names = [field.get("name") for field in fields]
    if len(field_names) != len(set(field_names)):
        raise ContractError(f"{source}: duplicate schema field names")

    for field in fields:
        name = field.get("name")
        if not name:
            raise ContractError(f"{source}: every schema field needs a name")
        if field.get("type") not in ALLOWED_TYPES:
            raise ContractError(f"{source}: invalid type for field {name}")
        if field.get("classification") not in ALLOWED_CLASSIFICATIONS:
            raise ContractError(f"{source}: invalid classification for field {name}")
        if "nullable" not in field:
            raise ContractError(f"{source}: field {name} must declare nullable")

    primary_keys = set(spec["keys"].get("primary") or [])
    if not primary_keys:
        raise ContractError(f"{source}: at least one primary key is required")
    if not primary_keys.issubset(set(field_names)):
        raise ContractError(f"{source}: primary key must reference declared schema fields")

    rule_ids: list[str] = []
    for rule in spec["quality"]:
        rule_id = rule.get("id")
        if not rule_id:
            raise ContractError(f"{source}: every quality rule needs an id")
        if rule.get("type") not in ALLOWED_RULE_TYPES:
            raise ContractError(f"{source}: invalid type for quality rule {rule_id}")
        if rule.get("severity") not in {"error", "warning"}:
            raise ContractError(f"{source}: invalid severity for quality rule {rule_id}")
        threshold = rule.get("threshold")
        if not isinstance(threshold, int | float) or threshold < 0 or threshold > 1:
            raise ContractError(f"{source}: threshold for {rule_id} must be between 0 and 1")
        _validate_rule_shape(rule, set(field_names), source)
        rule_ids.append(rule_id)

    if len(rule_ids) != len(set(rule_ids)):
        raise ContractError(f"{source}: duplicate quality rule ids")

    if spec["serviceLevel"].get("freshnessHours", 0) <= 0:
        raise ContractError(f"{source}: serviceLevel.freshnessHours must be positive")


def _validate_rule_shape(rule: dict[str, Any], field_names: set[str], source: str) -> None:
    rule_id = rule["id"]
    rule_type = rule["type"]
    if rule_type in {"not_null", "accepted_values", "regex"}:
        column = rule.get("column")
        if column not in field_names:
            raise ContractError(f"{source}: rule {rule_id} references unknown column {column}")
    if rule_type == "unique":
        columns = rule.get("columns") or []
        if not columns or not set(columns).issubset(field_names):
            raise ContractError(f"{source}: rule {rule_id} references invalid unique columns")
    if rule_type == "accepted_values" and not rule.get("values"):
        raise ContractError(f"{source}: accepted_values rule {rule_id} requires values")
    if rule_type == "regex" and not rule.get("pattern"):
        raise ContractError(f"{source}: regex rule {rule_id} requires pattern")
    if rule_type == "sql_expression" and not rule.get("expression"):
        raise ContractError(f"{source}: sql_expression rule {rule_id} requires expression")
