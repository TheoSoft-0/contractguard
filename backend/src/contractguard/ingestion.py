"""Contract-driven record validation, Parquet ingestion, and synthetic data generation."""

from __future__ import annotations

import json
import math
import random
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import duckdb

from contractguard.contracts import (
    DEFAULT_SCHEMA_PATH,
    ContractValidationResult,
    load_odcs_validator,
    validate_contract_file,
)

DEFAULT_CONTRACTS_DIR = Path("contracts")
DEFAULT_GENERATED_DIR = Path("data/generated")


@dataclass(frozen=True)
class RejectedRecord:
    """Single rejected record with identifiable failure reasons (FR-005, FR-006)."""

    row_index: int
    record_id: str | None
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class IngestionReport:
    """Structured data-quality and ingestion report for a dataset (FR-006)."""

    dataset: str
    contract_id: str
    contract_version: str
    records_examined: int
    records_accepted: int
    records_rejected: int
    rejections: tuple[RejectedRecord, ...]
    parquet_path: Path


def save_quality_reports(
    reports: dict[str, IngestionReport],
    report_path: Path,
) -> None:
    """Save aggregated ingestion quality reports without individual record details."""

    datasets: dict[str, dict[str, Any]] = {}

    for dataset_name, report in reports.items():
        examined = report.records_examined
        accepted = report.records_accepted
        rejected = report.records_rejected

        if examined == 0:
            acceptance_rate = 0.0
            rejection_rate = 0.0
        else:
            acceptance_rate = round(
                accepted / examined * 100,
                2,
            )
            rejection_rate = round(
                rejected / examined * 100,
                2,
            )

        datasets[dataset_name] = {
            "dataset": report.dataset,
            "contract_id": report.contract_id,
            "contract_version": report.contract_version,
            "records_examined": examined,
            "records_accepted": accepted,
            "records_rejected": rejected,
            "acceptance_rate_percent": acceptance_rate,
            "rejection_rate_percent": rejection_rate,
            "parquet_exists": report.parquet_path.is_file(),
        }

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path.write_text(
        json.dumps(
            {"datasets": datasets},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

def _escape_sql_path(path: Path) -> str:
    return str(path).replace("'", "''")


def _parse_number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return Decimal(str(value))
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            parsed = Decimal(stripped)
        except InvalidOperation:
            return None
        return parsed if parsed.is_finite() else None
    return None


def _parse_timestamp(value: Any, require_timezone: bool) -> datetime | None:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            dt = datetime.fromisoformat(stripped)
        except ValueError:
            return None
    else:
        return None

    has_tz = dt.tzinfo is not None and dt.tzinfo.utcoffset(dt) is not None
    if require_timezone and not has_tz:
        return None
    if has_tz:
        return dt.astimezone(UTC)
    return dt.replace(tzinfo=UTC)



def _reference_key_from_odcs_target(target: str) -> str | None:
    """Convert an ODCS relationship target into a reference_keys lookup key."""

    file_reference, separator, json_pointer = target.partition("#")

    if not separator:
        return None

    filename = Path(file_reference).name
    contract_suffix = ".odcs.yaml"

    if not filename.endswith(contract_suffix):
        return None

    dataset_name = filename[:-len(contract_suffix)]

    pointer_parts = [
        part for part in json_pointer.split("/") if part
    ]

    if len(pointer_parts) < 4 or pointer_parts[-2] != "properties":
        return None

    property_name = (
        pointer_parts[-1]
        .replace("~1", "/")
        .replace("~0", "~")
    )

    if not dataset_name or not property_name:
        return None

    return f"{dataset_name}.{property_name}"

def _validate_invalid_values_quality(
    prop: dict[str, Any],
    value: Any,
) -> list[str]:
    """Enforce ODCS library invalidValues rules for one property."""

    reasons: list[str] = []
    column_name = prop["name"]

    for rule in prop.get("quality") or []:
        if rule.get("type") not in (None, "library"):
            continue

        if rule.get("metric") != "invalidValues":
            continue

        rule_id = rule.get("id", "<unnamed>")
        arguments = rule.get("arguments") or {}

        pattern = arguments.get("pattern")
        valid_values = arguments.get("validValues")

        if pattern is not None:
            if not isinstance(pattern, str):
                raise ValueError(
                    f"Quality rule '{rule_id}' on '{column_name}' "
                    "must define its pattern as a string."
                )

            try:
                matches = re.fullmatch(pattern, str(value))
            except re.error as exc:
                raise ValueError(
                    f"Invalid regular expression in quality rule "
                    f"'{rule_id}' on '{column_name}': {exc}"
                ) from exc

            if matches is None:
                reasons.append(
                    f"Field '{column_name}' failed quality rule "
                    f"'{rule_id}': value {value!r} does not match "
                    f"pattern {pattern!r}."
                )

        elif valid_values is not None:
            if not isinstance(valid_values, list):
                raise ValueError(
                    f"Quality rule '{rule_id}' on '{column_name}' "
                    "must define validValues as a list."
                )

            if value not in valid_values:
                reasons.append(
                    f"Field '{column_name}' failed quality rule "
                    f"'{rule_id}': value {value!r} is not in "
                    f"validValues {valid_values!r}."
                )

        else:
            raise ValueError(
                f"Quality rule '{rule_id}' on '{column_name}' "
                "requires arguments.pattern or arguments.validValues."
            )

    return reasons

def validate_records_against_contract(
    contract_result: ContractValidationResult,
    records: list[dict[str, Any]],
    reference_keys: dict[str, set[str]] | None = None,
) -> tuple[list[dict[str, Any]], list[RejectedRecord]]:
    """Validate raw records against rules declared in a validated ODCS contract."""
    if not contract_result.valid or contract_result.document is None:
        raise ValueError(f"Cannot ingest with invalid contract: {contract_result.file_path}")

    schemas = contract_result.document.get("schema") or []
    if not schemas:
        raise ValueError(f"Contract has no schema objects: {contract_result.file_path}")

    schema_obj = schemas[0]
    properties: list[dict[str, Any]] = schema_obj.get("properties") or []

    pk_columns = [
        prop["name"]
        for prop in properties
        if prop.get("primaryKey") or prop.get("unique")
    ]
    id_column = pk_columns[0] if pk_columns else (properties[0]["name"] if properties else None)

    seen_unique: dict[str, set[Any]] = {col: set() for col in pk_columns}
    refs = reference_keys or {}

    accepted: list[dict[str, Any]] = []
    rejected: list[RejectedRecord] = []

    for row_index, raw_record in enumerate(records):
        reasons: list[str] = []
        normalized: dict[str, Any] = {}

        raw_id = raw_record.get(id_column) if id_column else None
        record_id = str(raw_id) if raw_id is not None else None

        for prop in properties:
            col_name: str = prop["name"]
            logical_type: str | None = prop.get("logicalType")
            is_required = bool(prop.get("required", False))
            options: dict[str, Any] = prop.get("logicalTypeOptions") or {}

            value = raw_record.get(col_name)
            is_missing = value is None or (isinstance(value, str) and value.strip() == "")

            if is_missing:
                if is_required:
                    reasons.append(f"Field '{col_name}' is required and cannot be empty.")
                else:
                    normalized[col_name] = None
                continue

            typed_value: Any = value

            if logical_type == "string":
                if not isinstance(value, str):
                    reasons.append(f"Field '{col_name}' must be a string.")
                    continue
                typed_value = value

            elif logical_type == "number":
                parsed_num = _parse_number(value)
                if parsed_num is None:
                    reasons.append(f"Field '{col_name}' must be a valid finite number.")
                    continue

                if "minimum" in options and parsed_num < Decimal(str(options["minimum"])):
                    reasons.append(
                        f"Field '{col_name}' must be >= {options['minimum']} (got {parsed_num})."
                    )
                if "exclusiveMinimum" in options and parsed_num <= Decimal(
                    str(options["exclusiveMinimum"])
                ):
                    reasons.append(
                        f"Field '{col_name}' must be > {options['exclusiveMinimum']} "
                        f"(got {parsed_num})."
                    )
                if "maximum" in options and parsed_num > Decimal(str(options["maximum"])):
                    reasons.append(
                        f"Field '{col_name}' must be <= {options['maximum']} (got {parsed_num})."
                    )
                if "exclusiveMaximum" in options and parsed_num >= Decimal(
                    str(options["exclusiveMaximum"])
                ):
                    reasons.append(
                        f"Field '{col_name}' must be < {options['exclusiveMaximum']} "
                        f"(got {parsed_num})."
                    )
                typed_value = parsed_num

            elif logical_type == "timestamp":
                require_tz = bool(options.get("timezone", False))
                parsed_ts = _parse_timestamp(value, require_timezone=require_tz)
                if parsed_ts is None:
                    reasons.append(
                        f"Field '{col_name}' must be a valid ISO-8601 timestamp"
                        + (" with timezone." if require_tz else ".")
                    )
                    continue
                typed_value = parsed_ts

            enum_entries = prop.get("enum")
            if enum_entries:
                allowed = {entry["value"] for entry in enum_entries if "value" in entry}
                if typed_value not in allowed:
                    reasons.append(
                        f"Field '{col_name}' value {typed_value!r} is not in allowed values: "
                        f"{sorted(allowed)}."
                    )
            reasons.extend(
                _validate_invalid_values_quality(
                    prop=prop,
                    value=typed_value,
                )
            )
            for rel in prop.get("relationships") or []:
                if rel.get("type", "foreignKey") == "foreignKey" and isinstance(
                    rel.get("to"), str
                ):
                    target = rel["to"]
                    lookup_key = target

                    if lookup_key not in refs:
                        reference_key = _reference_key_from_odcs_target(target)

                        if reference_key is not None:
                            lookup_key = reference_key

                    allowed_refs = refs.get(lookup_key)

                    if (
                        allowed_refs is not None
                        and str(typed_value) not in allowed_refs
                    ):
                        reasons.append(
                            f"Field '{col_name}' value {typed_value!r} references missing "
                            f"target '{lookup_key}'."
                        )

            normalized[col_name] = typed_value

        if not reasons:
            for col_name in pk_columns:
                key_val = normalized.get(col_name)
                if key_val is not None and key_val in seen_unique[col_name]:
                    reasons.append(
                        f"Field '{col_name}' value {key_val!r} violates uniqueness constraint."
                    )

        if reasons:
            rejected.append(
                RejectedRecord(
                    row_index=row_index,
                    record_id=record_id,
                    reasons=tuple(reasons),
                )
            )
        else:
            for col_name in pk_columns:
                key_val = normalized.get(col_name)
                if key_val is not None:
                    seen_unique[col_name].add(key_val)
            accepted.append(normalized)

    return accepted, rejected


def _duckdb_column_type(prop: dict[str, Any]) -> str:
    physical_type = prop.get("physicalType")
    if isinstance(physical_type, str) and physical_type.strip():
        return physical_type.strip()

    logical_type = prop.get("logicalType")
    mapping = {
        "string": "VARCHAR",
        "number": "DECIMAL(12, 2)",
        "integer": "BIGINT",
        "timestamp": "TIMESTAMPTZ",
        "date": "DATE",
        "boolean": "BOOLEAN",
    }
    return mapping.get(logical_type or "", "VARCHAR")


def write_accepted_parquet(
    contract_result: ContractValidationResult,
    accepted_records: list[dict[str, Any]],
    parquet_path: Path,
) -> None:
    """Write validated records to a Parquet file using DuckDB."""
    if not contract_result.valid or contract_result.document is None:
        raise ValueError(f"Cannot write Parquet for invalid contract: {contract_result.file_path}")

    schema_obj = contract_result.document["schema"][0]
    table_name: str = schema_obj["name"]
    properties: list[dict[str, Any]] = schema_obj["properties"]

    col_names = [prop["name"] for prop in properties]
    col_defs = ", ".join(
        f'"{prop["name"]}" {_duckdb_column_type(prop)}' for prop in properties
    )
    placeholders = ", ".join("?" for _ in col_names)

    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    escaped_out = _escape_sql_path(parquet_path)

    con = duckdb.connect(":memory:")
    try:
        con.execute(f'CREATE TABLE "{table_name}" ({col_defs})')
        if accepted_records:
            rows = [tuple(record.get(col) for col in col_names) for record in accepted_records]
            con.executemany(
                f'INSERT INTO "{table_name}" VALUES ({placeholders})',
                rows,
            )
        con.execute(f"COPY \"{table_name}\" TO '{escaped_out}' (FORMAT PARQUET)")
    finally:
        con.close()


def ingest_dataset(
    contract_result: ContractValidationResult,
    records: list[dict[str, Any]],
    output_dir: Path = DEFAULT_GENERATED_DIR,
    reference_keys: dict[str, set[str]] | None = None,
) -> IngestionReport:
    """Validate records against a contract, persist accepted rows to Parquet, and report quality."""
    if not contract_result.valid or contract_result.document is None:
        raise ValueError(f"Invalid contract: {contract_result.file_path}")

    schema_obj = contract_result.document["schema"][0]
    dataset_name: str = schema_obj["name"]
    physical_name: str = schema_obj.get("physicalName") or f"{dataset_name}.parquet"
    parquet_path = output_dir / physical_name

    accepted, rejected = validate_records_against_contract(
        contract_result=contract_result,
        records=records,
        reference_keys=reference_keys,
    )
    write_accepted_parquet(
        contract_result=contract_result,
        accepted_records=accepted,
        parquet_path=parquet_path,
    )

    return IngestionReport(
        dataset=dataset_name,
        contract_id=contract_result.contract_id or dataset_name,
        contract_version=contract_result.version or "unknown",
        records_examined=len(records),
        records_accepted=len(accepted),
        records_rejected=len(rejected),
        rejections=tuple(rejected),
        parquet_path=parquet_path,
    )


def generate_synthetic_datasets(
    customer_count: int = 24,
    order_count: int = 120,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate deterministic synthetic customers and orders for local demonstration (FR-005)."""
    rng = random.Random(seed)
    countries = ["DK", "SE", "NO", "DE"]
    statuses = ["paid", "paid", "paid", "pending", "cancelled", "refunded"]

    customers: list[dict[str, Any]] = []
    for idx in range(1, customer_count + 1):
        cid = f"cust-{idx:04d}"
        country = countries[(idx - 1) % len(countries)]
        customers.append(
            {
                "customer_id": cid,
                "country": country,
                "email": f"synthetic.user.{idx:04d}@example.invalid",
            }
        )

    base_start = datetime(2026, 1, 1, 8, 0, tzinfo=UTC)
    orders: list[dict[str, Any]] = []
    for idx in range(1, order_count + 1):
        customer = customers[rng.randrange(len(customers))]
        day_offset = rng.randint(0, 179)
        minute_offset = rng.randint(0, 12 * 60)
        order_ts = base_start + timedelta(days=day_offset, minutes=minute_offset)
        amount_cents = rng.randint(15000, 350000)
        amount_dkk = f"{amount_cents / 100:.2f}"
        status = rng.choice(statuses)

        orders.append(
            {
                "order_id": f"ord-{idx:05d}",
                "customer_id": customer["customer_id"],
                "order_timestamp": order_ts.isoformat().replace("+00:00", "Z"),
                "amount_dkk": amount_dkk,
                "status": status,
            }
        )

    return customers, orders


def ingest_synthetic_datasets(
    contracts_dir: Path = DEFAULT_CONTRACTS_DIR,
    output_dir: Path = DEFAULT_GENERATED_DIR,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    customer_count: int = 24,
    order_count: int = 120,
    seed: int = 42,
) -> dict[str, IngestionReport]:
    """Generate and ingest both synthetic datasets in foreign-key dependency order."""
    validator = load_odcs_validator(schema_path)
    customers_contract = validate_contract_file(
        contracts_dir / "customers.odcs.yaml", validator=validator
    )
    orders_contract = validate_contract_file(
        contracts_dir / "orders.odcs.yaml", validator=validator
    )

    customers_rows, orders_rows = generate_synthetic_datasets(
        customer_count=customer_count,
        order_count=order_count,
        seed=seed,
    )

    customers_report = ingest_dataset(
        contract_result=customers_contract,
        records=customers_rows,
        output_dir=output_dir,
    )

    accepted_customer_ids = {
        row["customer_id"]
        for idx, row in enumerate(customers_rows)
        if idx not in {rej.row_index for rej in customers_report.rejections}
    }

    orders_report = ingest_dataset(
        contract_result=orders_contract,
        records=orders_rows,
        output_dir=output_dir,
        reference_keys={"customers.customer_id": accepted_customer_ids},
    )

    return {
        "customers": customers_report,
        "orders": orders_report,
    }

def test_ingestion_enforces_country_and_email_patterns(tmp_path: Path) -> None:
    validator = load_odcs_validator()

    customers_contract = validate_contract_file(
        Path("contracts/customers.odcs.yaml"),
        validator=validator,
    )

    customers_input = [
        {
            "customer_id": "cust-valid",
            "country": "DK",
            "email": "valid@example.invalid",
        },
        {
            "customer_id": "cust-invalid-country",
            "country": "DNK",
            "email": "country@example.invalid",
        },
        {
            "customer_id": "cust-invalid-email",
            "country": "SE",
            "email": "not-an-email",
        },
    ]

    report = ingest_dataset(
        contract_result=customers_contract,
        records=customers_input,
        output_dir=tmp_path,
    )

    assert report.records_examined == 3
    assert report.records_accepted == 1
    assert report.records_rejected == 2

    rejections_by_row = {
        rejection.row_index: rejection
        for rejection in report.rejections
    }

    assert any(
        "country_two_uppercase_letters" in reason
        for reason in rejections_by_row[1].reasons
    )

    assert any(
        "email_basic_format" in reason
        for reason in rejections_by_row[2].reasons
    )