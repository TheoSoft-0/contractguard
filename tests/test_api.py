"""Tests for the ContractGuard FastAPI application."""

from fastapi.testclient import TestClient

from contractguard import api
from contractguard.api import app

client = TestClient(app)


def test_health_endpoint_returns_successful_response() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "contractguard-api",
    }


def test_contract_catalog_returns_both_registered_contracts() -> None:
    response = client.get("/contracts")

    assert response.status_code == 200

    payload = response.json()

    assert payload["count"] == 2
    assert payload["valid_count"] == 2
    assert payload["invalid_count"] == 0

    contracts_by_id = {contract["contract_id"]: contract for contract in payload["contracts"]}

    assert set(contracts_by_id) == {
        "contractguard-customers",
        "contractguard-orders",
    }

    assert contracts_by_id["contractguard-customers"]["name"] == "Customers"
    assert contracts_by_id["contractguard-orders"]["name"] == "Orders"
    expected_descriptions = {
        "contractguard-customers": {
            "purpose": (
                "Defines the structure and rules for synthetic "
                "customer records used by ContractGuard."
            ),
            "usage": ("Provides customer information for approved business analysis."),
            "limitations": (
                "Contains synthetic data only. Email addresses are sensitive "
                "personal information and must not be exposed to the analyst agent."
            ),
        },
        "contractguard-orders": {
            "purpose": (
                "Defines the structure and rules for synthetic "
                "customer orders used by ContractGuard."
            ),
            "usage": ("Used for approved business analysis by the ContractGuard analyst agent."),
            "limitations": (
                "Contains synthetic data only. It does not represent real transactions."
            ),
        },
    }

    for contract_id, expected_description in expected_descriptions.items():
        assert contracts_by_id[contract_id]["description"] == expected_description
    for contract in payload["contracts"]:
        assert contract["valid"] is True
        assert contract["version"] == "1.0.0"
        assert contract["api_version"] == "v3.2.0"
        assert contract["issues"] == []


def test_paid_order_summary_endpoint_returns_governed_result() -> None:
    from contractguard.analytics import (
        AnalyticalQueryResult,
        PolicyDecision,
    )
    from contractguard.api import get_analytics_service

    class StubAnalyticsService:
        def query_paid_order_summary(self) -> AnalyticalQueryResult:
            return AnalyticalQueryResult(
                query_name="paid_order_summary",
                metric_definition="Approved paid-order summary.",
                rows=(
                    {
                        "paid_revenue_dkk": "2150.50",
                        "paid_order_count": 3,
                        "average_paid_order_value_dkk": "716.8333333333333",
                    },
                ),
                contracts_used=(
                    {
                        "dataset": "orders",
                        "contract_id": "contractguard-orders",
                        "contract_version": "1.0.0",
                    },
                ),
                policy_id="contractguard-analyst-policy",
                policy_version="1.0.0",
                policy_decisions=(
                    PolicyDecision(
                        allowed=True,
                        reason=(
                            "Query 'paid_order_summary' is approved by policy "
                            "'contractguard-analyst-policy'."
                        ),
                        policy_id="contractguard-analyst-policy",
                        policy_version="1.0.0",
                    ),
                    PolicyDecision(
                        allowed=True,
                        reason=(
                            "Column 'orders.order_id' is approved by policy "
                            "'contractguard-analyst-policy'."
                        ),
                        policy_id="contractguard-analyst-policy",
                        policy_version="1.0.0",
                    ),
                    PolicyDecision(
                        allowed=True,
                        reason=(
                            "Column 'orders.amount_dkk' is approved by policy "
                            "'contractguard-analyst-policy'."
                        ),
                        policy_id="contractguard-analyst-policy",
                        policy_version="1.0.0",
                    ),
                    PolicyDecision(
                        allowed=True,
                        reason=(
                            "Column 'orders.status' is approved by policy "
                            "'contractguard-analyst-policy'."
                        ),
                        policy_id="contractguard-analyst-policy",
                        policy_version="1.0.0",
                    ),
                ),
            )

    app.dependency_overrides[get_analytics_service] = lambda: StubAnalyticsService()

    try:
        response = client.get("/analytics/paid-order-summary")
    finally:
        app.dependency_overrides.pop(get_analytics_service, None)

    assert response.status_code == 200

    payload = response.json()

    assert payload["query_name"] == "paid_order_summary"

    assert payload["rows"] == [
        {
            "paid_revenue_dkk": "2150.50",
            "paid_order_count": 3,
            "average_paid_order_value_dkk": "716.8333333333333",
        }
    ]

    assert payload["policy_id"] == "contractguard-analyst-policy"
    assert payload["policy_version"] == "1.0.0"
    assert payload["contracts_used"] == [
        {
            "dataset": "orders",
            "contract_id": "contractguard-orders",
            "contract_version": "1.0.0",
        }
    ]


def test_synthetic_ingestion_endpoint_saves_quality_reports(
    tmp_path,
    monkeypatch,
) -> None:
    generated_directory = tmp_path / "generated"
    quality_report_path = tmp_path / "runtime" / "quality-reports.json"

    # Keep generated test files outside the actual project data directory.
    monkeypatch.setattr(
        api,
        "GENERATED_DATA_DIRECTORY",
        generated_directory,
        raising=False,
    )

    monkeypatch.setattr(
        api,
        "QUALITY_REPORT_PATH",
        quality_report_path,
        raising=False,
    )

    response = client.post("/ingestion/synthetic")

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "completed"

    datasets = payload["datasets"]

    assert set(datasets) == {"customers", "orders"}

    customers = datasets["customers"]
    orders = datasets["orders"]

    assert customers["records_examined"] == 24
    assert customers["records_accepted"] == 24
    assert customers["records_rejected"] == 0
    assert customers["acceptance_rate_percent"] == 100.0

    assert orders["records_examined"] == 120
    assert orders["records_accepted"] == 120
    assert orders["records_rejected"] == 0
    assert orders["acceptance_rate_percent"] == 100.0

    # Verify that both Parquet datasets were actually created.
    assert (generated_directory / "customers.parquet").is_file()
    assert (generated_directory / "orders.parquet").is_file()

    # Verify that the quality report was actually saved.
    assert quality_report_path.is_file()

    # Verify that the response does not expose individual rejection details.
    assert "rejections" not in customers
    assert "rejections" not in orders
    assert "email" not in response.text


def test_contract_catalog_returns_field_definitions() -> None:
    response = client.get("/contracts")

    assert response.status_code == 200

    contracts_by_id = {
        contract["contract_id"]: contract for contract in response.json()["contracts"]
    }

    customers = {
        field["name"]: field for field in contracts_by_id["contractguard-customers"]["fields"]
    }

    orders = {field["name"]: field for field in contracts_by_id["contractguard-orders"]["fields"]}

    assert set(customers) == {"customer_id", "country", "email"}
    assert set(orders) == {
        "order_id",
        "customer_id",
        "order_timestamp",
        "amount_dkk",
        "status",
    }

    expected_types = {
        "customer_id": ("string", "VARCHAR"),
        "country": ("string", "VARCHAR"),
        "email": ("string", "VARCHAR"),
    }

    for name, (logical_type, physical_type) in expected_types.items():
        assert customers[name]["logical_type"] == logical_type
        assert customers[name]["physical_type"] == physical_type

    expected_order_types = {
        "order_id": ("string", "VARCHAR"),
        "customer_id": ("string", "VARCHAR"),
        "order_timestamp": ("timestamp", "TIMESTAMP WITH TIME ZONE"),
        "amount_dkk": ("number", "DECIMAL(12,2)"),
        "status": ("string", "VARCHAR"),
    }

    for name, (logical_type, physical_type) in expected_order_types.items():
        assert orders[name]["logical_type"] == logical_type
        assert orders[name]["physical_type"] == physical_type

    for field in [*customers.values(), *orders.values()]:
        assert field["required"] is True
        assert field["description"]

    assert customers["customer_id"]["unique"] is True
    assert customers["customer_id"]["primary_key"] is True

    assert orders["order_id"]["unique"] is True
    assert orders["order_id"]["primary_key"] is True

    assert "sensitive personal information" in (customers["email"]["description"].strip())

    assert orders["customer_id"]["relationships"] == [
        {
            "type": "foreignKey",
            "target": "customers.odcs.yaml#/schema/customers/properties/customer_id",
        }
    ]

    assert orders["status"]["allowed_values"] == [
        "pending",
        "paid",
        "cancelled",
        "refunded",
    ]
    assert orders["order_timestamp"]["logical_type_options"] == {
        "timezone": True,
        "default_timezone": "UTC",
        "format": "yyyy-MM-dd'T'HH:mm:ssXXX",
        "minimum": None,
    }

    assert orders["amount_dkk"]["logical_type_options"] == {
        "timezone": None,
        "default_timezone": None,
        "format": None,
        "minimum": 0,
    }
