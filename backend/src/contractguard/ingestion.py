"""Contract-driven record validation, Parquet ingestion, and synthetic data generation."""

from __future__ import annotations

import math
import random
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

            for rel in prop.get("relationships") or []:
                if rel.get("type", "foreignKey") == "foreignKey" and isinstance(
                    rel.get("to"), str
                ):
                    target = rel["to"]
                    allowed_refs = refs.get(target)
                    if allowed_refs is not None and str(typed_value) not in allowed_refs:
                        reasons.append(
                            f"Field '{col_name}' value {typed_value!r} references missing "
                            f"target '{target}'."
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
