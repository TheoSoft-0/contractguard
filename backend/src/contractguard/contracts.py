"""ODCS data contract loading and schema validation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jsonschema.protocols import Validator
from jsonschema.validators import validator_for

DEFAULT_SCHEMA_PATH = Path("contracts/schemas/odcs-json-schema-v3.2.0.json")


@dataclass(frozen=True)
class ContractValidationIssue:
    """Single validation problem found in a contract document."""

    path: str
    message: str


@dataclass(frozen=True)
class ContractValidationResult:
    """Structured outcome of validating an ODCS contract document."""

    file_path: Path
    valid: bool
    contract_id: str | None
    name: str | None
    version: str | None
    api_version: str | None
    issues: tuple[ContractValidationIssue, ...]
    document: dict[str, Any] | None = None


def load_odcs_validator(schema_path: Path = DEFAULT_SCHEMA_PATH) -> Validator:
    """Load the official ODCS JSON Schema and return a configured validator."""
    raw_schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator_cls = validator_for(raw_schema)
    validator_cls.check_schema(raw_schema)
    return validator_cls(raw_schema)


def _format_error_path(error_path: list[Any]) -> str:
    if not error_path:
        return "<root>"
    return ".".join(str(part) for part in error_path)


def _optional_str(mapping: dict[str, Any], key: str) -> str | None:
    value = mapping.get(key)
    return value if isinstance(value, str) else None


def get_contract_description(
    document: dict[str, Any] | None,
) -> dict[str, str] | None:
    """Return normalized descriptions from a validated contract."""

    if document is None:
        return None

    raw_description = document.get("description")

    if not isinstance(raw_description, dict):
        return None

    description: dict[str, str] = {}

    for field in ("purpose", "usage", "limitations"):
        value = raw_description.get(field)

        if isinstance(value, str):
            normalized_value = value.strip()

            if normalized_value:
                description[field] = normalized_value

    return description or None


def validate_contract_file(
    contract_path: Path,
    validator: Validator | None = None,
) -> ContractValidationResult:
    """Parse a YAML contract file and validate it against the ODCS schema."""
    active_validator = validator if validator is not None else load_odcs_validator()

    if not contract_path.exists():
        return ContractValidationResult(
            file_path=contract_path,
            valid=False,
            contract_id=None,
            name=None,
            version=None,
            api_version=None,
            issues=(
                ContractValidationIssue(
                    path="<file>",
                    message=f"Contract file does not exist: {contract_path}",
                ),
            ),
        )

    try:
        loaded = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return ContractValidationResult(
            file_path=contract_path,
            valid=False,
            contract_id=None,
            name=None,
            version=None,
            api_version=None,
            issues=(
                ContractValidationIssue(
                    path="<yaml>",
                    message=f"Invalid YAML syntax: {exc}",
                ),
            ),
        )

    if not isinstance(loaded, dict):
        return ContractValidationResult(
            file_path=contract_path,
            valid=False,
            contract_id=None,
            name=None,
            version=None,
            api_version=None,
            issues=(
                ContractValidationIssue(
                    path="<root>",
                    message="Contract document must be a YAML mapping at the root.",
                ),
            ),
        )

    contract_id = _optional_str(loaded, "id")
    name = _optional_str(loaded, "name")
    version = _optional_str(loaded, "version")
    api_version = _optional_str(loaded, "apiVersion")

    raw_errors = sorted(
        active_validator.iter_errors(loaded),
        key=lambda err: (list(err.path), err.message),
    )
    if raw_errors:
        issues = tuple(
            ContractValidationIssue(
                path=_format_error_path(list(err.path)),
                message=err.message,
            )
            for err in raw_errors
        )
        return ContractValidationResult(
            file_path=contract_path,
            valid=False,
            contract_id=contract_id,
            name=name,
            version=version,
            api_version=api_version,
            issues=issues,
        )

    return ContractValidationResult(
        file_path=contract_path,
        valid=True,
        contract_id=contract_id,
        name=name,
        version=version,
        api_version=api_version,
        issues=(),
        document=loaded,
    )


def validate_contracts_directory(
    contracts_dir: Path = Path("contracts"),
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> list[ContractValidationResult]:
    """Validate all '*.odcs.yaml' files in a directory sorted by filename."""
    validator = load_odcs_validator(schema_path)
    return [
        validate_contract_file(path, validator=validator)
        for path in sorted(contracts_dir.glob("*.odcs.yaml"))
    ]
