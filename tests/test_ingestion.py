"""Deterministic tests for contract-driven ingestion, rejection reporting, and Parquet storage."""

import json
from pathlib import Path

import duckdb

from contractguard.contracts import load_odcs_validator, validate_contract_file
from contractguard.ingestion import (
    ingest_dataset,
    ingest_synthetic_datasets,
    save_quality_reports,
)


def test_ingest_synthetic_datasets_writes_valid_parquet(tmp_path: Path) -> None:
    reports = ingest_synthetic_datasets(
        contracts_dir=Path("contracts"),
        output_dir=tmp_path,
        customer_count=12,
        order_count=30,
        seed=7,
    )

    customers_report = reports["customers"]
    assert customers_report.dataset == "customers"
    assert customers_report.contract_id == "contractguard-customers"
    assert customers_report.contract_version == "1.0.0"
    assert customers_report.records_examined == 12
    assert customers_report.records_accepted == 12
    assert customers_report.records_rejected == 0
    assert customers_report.rejections == ()
    assert customers_report.parquet_path == tmp_path / "customers.parquet"
    assert customers_report.parquet_path.exists()

    orders_report = reports["orders"]
    assert orders_report.dataset == "orders"
    assert orders_report.contract_id == "contractguard-orders"
    assert orders_report.contract_version == "1.0.0"
    assert orders_report.records_examined == 30
    assert orders_report.records_accepted == 30
    assert orders_report.records_rejected == 0
    assert orders_report.rejections == ()
    assert orders_report.parquet_path == tmp_path / "orders.parquet"
    assert orders_report.parquet_path.exists()

    con = duckdb.connect(":memory:")
    try:
        cust_count = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{customers_report.parquet_path}')"
        ).fetchone()[0]
        ord_count = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{orders_report.parquet_path}')"
        ).fetchone()[0]
    finally:
        con.close()

    assert cust_count == 12
    assert ord_count == 30


def test_ingestion_detects_and_reports_all_contract_violations(tmp_path: Path) -> None:
    validator = load_odcs_validator()
    customers_contract = validate_contract_file(
        Path("contracts/customers.odcs.yaml"), validator=validator
    )
    orders_contract = validate_contract_file(
        Path("contracts/orders.odcs.yaml"), validator=validator
    )

    customers_input = [
        {"customer_id": "cust-1", "country": "DK", "email": "one@example.invalid"},
        {"customer_id": "cust-1", "country": "SE", "email": "dup@example.invalid"},
        {"customer_id": "", "country": "NO", "email": "missing-id@example.invalid"},
    ]
    cust_report = ingest_dataset(
        contract_result=customers_contract,
        records=customers_input,
        output_dir=tmp_path,
    )

    assert cust_report.records_examined == 3
    assert cust_report.records_accepted == 1
    assert cust_report.records_rejected == 2
    assert cust_report.rejections[0].row_index == 1
    assert any("uniqueness" in r for r in cust_report.rejections[0].reasons)
    assert cust_report.rejections[1].row_index == 2
    assert any("required" in r for r in cust_report.rejections[1].reasons)

    orders_input = [
        {
            "order_id": "ord-1",
            "customer_id": "cust-1",
            "order_timestamp": "2026-02-01T12:00:00Z",
            "amount_dkk": "499.95",
            "status": "paid",
        },
        {
            "order_id": "ord-1",
            "customer_id": "cust-1",
            "order_timestamp": "2026-02-01T12:05:00Z",
            "amount_dkk": "100.00",
            "status": "paid",
        },
        {
            "order_id": "ord-2",
            "customer_id": "cust-999",
            "order_timestamp": "2026-02-02T12:00:00Z",
            "amount_dkk": "200.00",
            "status": "paid",
        },
        {
            "order_id": "ord-3",
            "customer_id": "cust-1",
            "order_timestamp": "2026-02-03T12:00:00Z",
            "amount_dkk": "-10.00",
            "status": "paid",
        },
        {
            "order_id": "ord-4",
            "customer_id": "cust-1",
            "order_timestamp": "2026-02-04T12:00:00Z",
            "amount_dkk": "50.00",
            "status": "shipped",
        },
        {
            "order_id": "ord-5",
            "customer_id": "cust-1",
            "order_timestamp": "2026-02-05T12:00:00",
            "amount_dkk": "75.00",
            "status": "pending",
        },
    ]

    ord_report = ingest_dataset(
        contract_result=orders_contract,
        records=orders_input,
        output_dir=tmp_path,
        reference_keys={"customers.customer_id": {"cust-1"}},
    )

    assert ord_report.records_examined == 6
    assert ord_report.records_accepted == 1
    assert ord_report.records_rejected == 5

    by_row = {rej.row_index: rej for rej in ord_report.rejections}
    assert any("uniqueness" in r for r in by_row[1].reasons)
    assert any("missing target 'customers.customer_id'" in r for r in by_row[2].reasons)
    assert any(">= 0" in r for r in by_row[3].reasons)
    assert any("allowed values" in r for r in by_row[4].reasons)
    assert any("timezone" in r for r in by_row[5].reasons)


def test_zero_accepted_records_still_writes_empty_parquet_schema(tmp_path: Path) -> None:
    validator = load_odcs_validator()
    customers_contract = validate_contract_file(
        Path("contracts/customers.odcs.yaml"), validator=validator
    )

    report = ingest_dataset(
        contract_result=customers_contract,
        records=[{"customer_id": None, "country": "DK", "email": "bad@example.invalid"}],
        output_dir=tmp_path,
    )

    assert report.records_examined == 1
    assert report.records_accepted == 0
    assert report.records_rejected == 1
    assert report.parquet_path.exists()

    con = duckdb.connect(":memory:")
    try:
        rows = con.execute(f"SELECT * FROM read_parquet('{report.parquet_path}')").fetchall()
    finally:
        con.close()
    assert rows == []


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

def test_quality_report_excludes_individual_rejection_details(
    tmp_path: Path,
) -> None:
    validator = load_odcs_validator()

    customers_contract = validate_contract_file(
        Path("contracts/customers.odcs.yaml"),
        validator=validator,
    )

    report = ingest_dataset(
        contract_result=customers_contract,
        records=[
            {
                "customer_id": "customer-test-001",
                "country": "invalid-country",
                "email": "private-address@example.invalid",
            }
        ],
        output_dir=tmp_path,
    )

    assert report.records_examined == 1
    assert report.records_accepted == 0
    assert report.records_rejected == 1

    report_path = tmp_path / "quality-reports.json"

    save_quality_reports(
        reports={"customers": report},
        report_path=report_path,
    )

    assert report_path.exists()

    saved_text = report_path.read_text(encoding="utf-8")
    saved_report = json.loads(saved_text)

    customer_report = saved_report["datasets"]["customers"]

    assert customer_report["records_examined"] == 1
    assert customer_report["records_accepted"] == 0
    assert customer_report["records_rejected"] == 1

    assert customer_report["acceptance_rate_percent"] == 0.0
    assert customer_report["rejection_rate_percent"] == 100.0

    assert customer_report["parquet_exists"] is True

    # Individual rejection details must never be persisted.
    assert "rejections" not in customer_report
    assert "record_id" not in saved_text
    assert "private-address@example.invalid" not in saved_text
    assert "customer-test-001" not in saved_text