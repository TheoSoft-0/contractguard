"""Deterministic tests for ODCS v3.2.0 contract validation (FR-004)."""

from pathlib import Path

from contractguard.contracts import (
    load_odcs_validator,
    validate_contract_file,
    validate_contracts_directory,
)


def test_repository_contracts_are_valid() -> None:
    results = validate_contracts_directory(Path("contracts"))
    by_id = {result.contract_id: result for result in results}

    assert set(by_id.keys()) == {"contractguard-customers", "contractguard-orders"}

    customers = by_id["contractguard-customers"]
    assert customers.valid is True
    assert customers.name == "Customers"
    assert customers.version == "1.0.0"
    assert customers.api_version == "v3.2.0"
    assert customers.issues == ()

    orders = by_id["contractguard-orders"]
    assert orders.valid is True
    assert orders.name == "Orders"
    assert orders.version == "1.0.0"
    assert orders.api_version == "v3.2.0"
    assert orders.issues == ()


def test_missing_required_root_fields_fails_validation(tmp_path: Path) -> None:
    bad_contract = tmp_path / "missing_version.odcs.yaml"
    bad_contract.write_text(
        """
apiVersion: v3.2.0
kind: DataContract
id: bad-contract
name: Bad Contract
""".strip(),
        encoding="utf-8",
    )

    validator = load_odcs_validator()
    result = validate_contract_file(bad_contract, validator=validator)

    assert result.valid is False
    assert result.file_path == bad_contract
    assert result.contract_id == "bad-contract"
    assert result.version is None
    assert any("'version' is a required property" in issue.message for issue in result.issues)


def test_forbidden_property_level_relationship_from_fails_validation(tmp_path: Path) -> None:
    bad_rel = tmp_path / "bad_relationship.odcs.yaml"
    bad_rel.write_text(
        """
apiVersion: v3.2.0
kind: DataContract
id: bad-rel
name: Bad Relationship
version: 1.0.0
schema:
  - name: orders
    logicalType: object
    properties:
      - name: customer_id
        logicalType: string
        relationships:
          - type: foreignKey
            from: orders.customer_id
            to: customers.customer_id
""".strip(),
        encoding="utf-8",
    )

    validator = load_odcs_validator()
    result = validate_contract_file(bad_rel, validator=validator)

    assert result.valid is False
    assert result.version == "1.0.0"
    assert any("relationships" in issue.path for issue in result.issues)


def test_invalid_logical_type_fails_validation(tmp_path: Path) -> None:
    bad_type = tmp_path / "bad_type.odcs.yaml"
    bad_type.write_text(
        """
apiVersion: v3.2.0
kind: DataContract
id: bad-type
name: Bad Type
version: 1.0.0
schema:
  - name: orders
    logicalType: object
    properties:
      - name: amount_dkk
        logicalType: decimal
""".strip(),
        encoding="utf-8",
    )

    validator = load_odcs_validator()
    result = validate_contract_file(bad_type, validator=validator)

    assert result.valid is False
    assert any("logicalType" in issue.path for issue in result.issues)


def test_malformed_yaml_reports_document_and_syntax_error(tmp_path: Path) -> None:
    broken_yaml = tmp_path / "broken.odcs.yaml"
    broken_yaml.write_text("apiVersion: [unclosed\n", encoding="utf-8")

    validator = load_odcs_validator()
    result = validate_contract_file(broken_yaml, validator=validator)

    assert result.valid is False
    assert result.file_path == broken_yaml
    assert len(result.issues) == 1
    assert result.issues[0].path == "<yaml>"
    assert "Invalid YAML syntax" in result.issues[0].message


def test_missing_file_reports_readable_error(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.odcs.yaml"

    validator = load_odcs_validator()
    result = validate_contract_file(missing, validator=validator)

    assert result.valid is False
    assert result.file_path == missing
    assert len(result.issues) == 1
    assert result.issues[0].path == "<file>"
    assert "does not exist" in result.issues[0].message
