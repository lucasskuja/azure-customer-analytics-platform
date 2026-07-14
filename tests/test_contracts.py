import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "databricks" / "libs"))

from data_contracts.core import (  # noqa: E402
    ALLOWED_CLASSIFICATIONS,
    ALLOWED_RULE_TYPES,
    ALLOWED_TYPES,
    validate_contract_document,
)


def contract_files() -> list[Path]:
    return sorted((ROOT / "contracts").glob("*.yaml"))


def test_at_least_one_contract_exists() -> None:
    assert contract_files(), "Repository must publish at least one data contract"


def test_contracts_have_required_product_metadata() -> None:
    for path in contract_files():
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        validate_contract_document(contract, source=str(path))
        assert contract["apiVersion"] == "platform.acme.io/v1"
        assert contract["kind"] == "DataContract"
        assert contract["metadata"]["owner"]
        assert contract["metadata"]["version"]
        assert contract["spec"]["grain"]
        assert contract["spec"]["serviceLevel"]["freshnessHours"] > 0


def test_contract_columns_and_keys_are_valid() -> None:
    for path in contract_files():
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        fields = contract["spec"]["schema"]
        names = [field["name"] for field in fields]
        assert len(names) == len(set(names)), f"Duplicate fields in {path.name}"
        assert set(contract["spec"]["keys"]["primary"]).issubset(names)
        assert all(field["type"] in ALLOWED_TYPES for field in fields)
        assert all(field["classification"] in ALLOWED_CLASSIFICATIONS for field in fields)


def test_quality_rule_identifiers_are_unique() -> None:
    for path in contract_files():
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        rule_ids = [rule["id"] for rule in contract["spec"]["quality"]]
        assert len(rule_ids) == len(set(rule_ids)), f"Duplicate quality rule IDs in {path.name}"
        assert all(rule["type"] in ALLOWED_RULE_TYPES for rule in contract["spec"]["quality"])
