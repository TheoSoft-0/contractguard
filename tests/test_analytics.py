"""Deterministic tests for agent access policy (FR-008) and DuckDB analytics (FR-007)."""

from pathlib import Path

import pytest

from contractguard.analytics import (
    ApprovedAnalyticsService,
    check_column_access,
    check_query_access,
    load_access_policy,
)
from contractguard.contracts import load_odcs_validator, validate_contract_file
from contractguard.ingestion import ingest_dataset


def _seed_known_parquet_fixture(tmp_path: Path) -> None:
    validator = load_odcs_validator()
    customers_contract = validate_contract_file(
        Path("contracts/customers.odcs.yaml"), validator=validator
    )
    orders_contract = validate_contract_file(
        Path("contracts/orders.odcs.yaml"), validator=validator
    )

    customers = [
        {"customer_id": "cust-dk-1", "country": "DK", "email": "dk1@example.invalid"},
        {"customer_id": "cust-se-1", "country": "SE", "email": "se1@example.invalid"},
    ]
    ingest_dataset(customers_contract, customers, output_dir=tmp_path)

    orders = [
        {
            "order_id": "ord-1",
            "customer_id": "cust-dk-1",
            "order_timestamp": "2026-01-10T10:00:00Z",
            "amount_dkk": "1000.00",
            "status": "paid",
        },
        {
            "order_id": "ord-2",
            "customer_id": "cust-dk-1",
            "order_timestamp": "2026-01-15T10:00:00Z",
            "amount_dkk": "500.00",
            "status": "cancelled",
        },
        {
            "order_id": "ord-3",
            "customer_id": "cust-se-1",
            "order_timestamp": "2026-01-20T10:00:00Z",
            "amount_dkk": "750.50",
            "status": "paid",
        },
        {
            "order_id": "ord-4",
            "customer_id": "cust-se-1",
            "order_timestamp": "2026-02-05T10:00:00Z",
            "amount_dkk": "250.00",
            "status": "refunded",
        },
        {
            "order_id": "ord-5",
            "customer_id": "cust-dk-1",
            "order_timestamp": "2026-02-12T10:00:00Z",
            "amount_dkk": "400.00",
            "status": "paid",
        },
    ]
    ingest_dataset(
        orders_contract,
        orders,
        output_dir=tmp_path,
        reference_keys={"customers.customer_id": {"cust-dk-1", "cust-se-1"}},
    )


def test_access_policy_denies_restricted_email_and_raw_sql() -> None:
    policy = load_access_policy(Path("policies/agent-access-policy.yaml"))

    email_decision = check_column_access(policy, "customers", "email")
    assert email_decision.allowed is False
    assert "restricted personal information" in email_decision.reason
    assert email_decision.policy_id == "contractguard-analyst-policy"
    assert email_decision.policy_version == "1.0.0"

    country_decision = check_column_access(policy, "customers", "country")
    assert country_decision.allowed is True

    unknown_col_decision = check_column_access(policy, "customers", "phone_number")
    assert unknown_col_decision.allowed is False

    raw_sql_decision = check_query_access(policy, "raw_sql")
    assert raw_sql_decision.allowed is False
    assert "disabled" in raw_sql_decision.reason

    unknown_query_decision = check_query_access(policy, "dump_all_customers")
    assert unknown_query_decision.allowed is False


def test_approved_analytics_queries_return_exact_contract_governed_metrics(tmp_path: Path) -> None:
    _seed_known_parquet_fixture(tmp_path)
    service = ApprovedAnalyticsService(data_dir=tmp_path)

    by_status = service.query_orders_by_status()
    assert by_status.policy_id == "contractguard-analyst-policy"
    assert by_status.policy_version == "1.0.0"
    assert by_status.contracts_used == (
        {
            "dataset": "orders",
            "contract_id": "contractguard-orders",
            "contract_version": "1.0.0",
        },
    )
    status_map = {row["status"]: row for row in by_status.rows}
    assert status_map["paid"] == {
        "status": "paid",
        "order_count": 3,
        "total_amount_dkk": "2150.50",
        "is_approved_revenue": True,
    }
    assert status_map["cancelled"] == {
        "status": "cancelled",
        "order_count": 1,
        "total_amount_dkk": "500.00",
        "is_approved_revenue": False,
    }
    assert status_map["refunded"] == {
        "status": "refunded",
        "order_count": 1,
        "total_amount_dkk": "250.00",
        "is_approved_revenue": False,
    }

    by_period_paid = service.query_revenue_by_period(include_non_paid=False)
    assert list(by_period_paid.rows) == [
        {
            "period_month": "2026-01",
            "status": "paid",
            "order_count": 2,
            "total_amount_dkk": "1750.50",
            "is_approved_revenue": True,
        },
        {
            "period_month": "2026-02",
            "status": "paid",
            "order_count": 1,
            "total_amount_dkk": "400.00",
            "is_approved_revenue": True,
        },
    ]

    by_country = service.query_revenue_by_country()
    assert len(by_country.contracts_used) == 2
    assert list(by_country.rows) == [
        {
            "country": "DK",
            "paid_order_count": 2,
            "paid_revenue_dkk": "1400.00",
        },
        {
            "country": "SE",
            "paid_order_count": 1,
            "paid_revenue_dkk": "750.50",
        },
    ]

    by_country_period = service.query_revenue_by_country_and_period()
    assert list(by_country_period.rows) == [
        {
            "period_month": "2026-01",
            "country": "DK",
            "paid_order_count": 1,
            "paid_revenue_dkk": "1000.00",
        },
        {
            "period_month": "2026-01",
            "country": "SE",
            "paid_order_count": 1,
            "paid_revenue_dkk": "750.50",
        },
        {
            "period_month": "2026-02",
            "country": "DK",
            "paid_order_count": 1,
            "paid_revenue_dkk": "400.00",
        },
    ]


def test_service_blocks_execution_when_required_column_removed_from_policy(
    tmp_path: Path,
    monkeypatch,
) -> None:
    import contractguard.analytics as analytics_module
    from contractguard.analytics import PolicyDeniedError
    _seed_known_parquet_fixture(tmp_path)
    restrictive_policy = tmp_path / "restrictive.yaml"
    restrictive_policy.write_text(
        """
policyId: test-restrictive
version: 1.0.0
agentRole: business_analyst
datasets:
  customers:
    contractId: contractguard-customers
    allowedColumns:
      - customer_id
    deniedColumns:
      country: "Country column temporarily restricted."
  orders:
    contractId: contractguard-orders
    allowedColumns:
      - order_id
      - customer_id
      - order_timestamp
      - amount_dkk
      - status
    deniedColumns: {}
approvedQueries:
  - revenue_by_country
deniedOperations: {}
""".strip(),
        encoding="utf-8",
    )

    service = ApprovedAnalyticsService(data_dir=tmp_path, policy_path=restrictive_policy)
    def unexpected_duckdb_connection(*args, **kwargs):
        pytest.fail(
            "DuckDB must not be accessed after a denied policy decision."
        )

    monkeypatch.setattr(
        analytics_module.duckdb,
        "connect",
        unexpected_duckdb_connection,
    )

    with pytest.raises(
        PolicyDeniedError,
        match="Country column temporarily restricted",
    ) as exc_info:
        service.query_revenue_by_country()

    decision = exc_info.value.decision

    assert decision.allowed is False
    assert decision.reason == "Country column temporarily restricted."
    assert decision.policy_id == "test-restrictive"
    assert decision.policy_version == "1.0.0"


def test_paid_order_summary_returns_revenue_count_and_average(
    tmp_path: Path,
) -> None:
    from decimal import Decimal

    _seed_known_parquet_fixture(tmp_path)

    service = ApprovedAnalyticsService(data_dir=tmp_path)

    result = service.query_paid_order_summary()

    assert result.query_name == "paid_order_summary"
    assert len(result.rows) == 1

    summary = result.rows[0]

    assert summary["paid_revenue_dkk"] == "2150.50"
    assert summary["paid_order_count"] == 3

    assert (
        Decimal(summary["average_paid_order_value_dkk"])
        == Decimal("2150.50") / Decimal(3)
    )

    assert result.contracts_used == (
        {
            "dataset": "orders",
            "contract_id": "contractguard-orders",
            "contract_version": "1.0.0",
        },
    )

    assert result.policy_id == "contractguard-analyst-policy"
    assert result.policy_version == "1.0.0"
    # Verify that backend governance decisions are preserved.
    assert len(result.policy_decisions) == 4

    assert all(
        decision.allowed
        for decision in result.policy_decisions
    )

    assert [
        decision.reason
        for decision in result.policy_decisions
    ] == [
    "Query 'paid_order_summary' is approved by policy 'contractguard-analyst-policy'.",
    "Column 'orders.order_id' is approved by policy 'contractguard-analyst-policy'.",
    "Column 'orders.amount_dkk' is approved by policy 'contractguard-analyst-policy'.",
    "Column 'orders.status' is approved by policy 'contractguard-analyst-policy'.",
]

    assert all(
        decision.policy_id == "contractguard-analyst-policy"
        and decision.policy_version == "1.0.0"
        for decision in result.policy_decisions
    )


def test_paid_order_summary_returns_zero_and_null_when_no_paid_orders(
    tmp_path: Path,
) -> None:
    validator = load_odcs_validator()

    customers_contract = validate_contract_file(
        Path("contracts/customers.odcs.yaml"),
        validator=validator,
    )

    orders_contract = validate_contract_file(
        Path("contracts/orders.odcs.yaml"),
        validator=validator,
    )

    customers = [
        {
            "customer_id": "cust-1",
            "country": "DK",
            "email": "customer@example.invalid",
        }
    ]

    ingest_dataset(
        customers_contract,
        customers,
        output_dir=tmp_path,
    )

    orders = [
        {
            "order_id": "ord-1",
            "customer_id": "cust-1",
            "order_timestamp": "2026-02-01T12:00:00Z",
            "amount_dkk": "100.00",
            "status": "pending",
        }
    ]

    ingest_dataset(
        orders_contract,
        orders,
        output_dir=tmp_path,
        reference_keys={"customers.customer_id": {"cust-1"}},
    )

    service = ApprovedAnalyticsService(data_dir=tmp_path)
    result = service.query_paid_order_summary()

    assert result.rows == (
        {
            "paid_revenue_dkk": "0.00",
            "paid_order_count": 0,
            "average_paid_order_value_dkk": None,
        },
    )
