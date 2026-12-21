"""Tests for the ContractGuard MCP server."""

import json
from pathlib import Path

import anyio
from fastapi.testclient import TestClient
from mcp import Client

from contractguard import api, mcp_server
from contractguard.analytics import (
    ApprovedAnalyticsService,
    PolicyDecision,
    PolicyDeniedError,
)
from contractguard.ingestion import ingest_synthetic_datasets
from contractguard.mcp_server import server


def test_list_data_products_mcp_tool_returns_registered_contracts() -> None:
    async def run_test() -> None:
        async with Client(server) as client:

            # Check which tools the MCP server exposes.
            tools_result = await client.list_tools()

            tool_names = {
                tool.name for tool in tools_result.tools
            }

            assert "list_data_products" in tool_names

            # Call the data-product discovery tool.
            result = await client.call_tool(
                "list_data_products",
                {},
            )

            assert result.is_error is False
            assert result.structured_content is not None

            payload = result.structured_content

            assert payload["count"] == 2

            products_by_id = {
                product["contract_id"]: product
                for product in payload["products"]
            }

            assert set(products_by_id) == {
                "contractguard-customers",
                "contractguard-orders",
            }

            assert products_by_id["contractguard-customers"]["name"] == "Customers"
            assert products_by_id["contractguard-orders"]["name"] == "Orders"
            expected_descriptions = {
                "contractguard-customers": {
                    "purpose": (
                        "Defines the structure and rules for synthetic "
                        "customer records used by ContractGuard."
                    ),
                    "usage": (
                        "Provides customer information for approved business analysis."
                    ),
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
                    "usage": (
                        "Used for approved business analysis by the ContractGuard "
                        "analyst agent."
                    ),
                    "limitations": (
                        "Contains synthetic data only. It does not represent real transactions."
                    ),
                },
            }

            for contract_id, expected_description in expected_descriptions.items():
                assert products_by_id[contract_id]["description"] == expected_description
            assert all(
                product["valid"] is True
                for product in payload["products"]
            )

    anyio.run(run_test)


def test_get_data_contract_mcp_tool_returns_requested_contract() -> None:
    async def run_test() -> None:
        async with Client(server) as client:

            # Verify that the MCP server exposes the new tool.
            tools_result = await client.list_tools()

            tool_names = {
                tool.name for tool in tools_result.tools
            }

            assert "get_data_contract" in tool_names

            # Retrieve the Orders contract.
            result = await client.call_tool(
                "get_data_contract",
                {
                    "contract_id": "contractguard-orders",
                },
            )

            assert result.is_error is False
            assert result.structured_content is not None

            contract = result.structured_content

            assert contract["id"] == "contractguard-orders"
            assert contract["name"] == "Orders"
            assert contract["version"] == "1.0.0"
            assert contract["apiVersion"] == "v3.2.0"
            assert contract["schema"][0]["name"] == "orders"

            # A registered contract may also be retrieved by display name.
            display_name_result = await client.call_tool(
                "get_data_contract",
                {"contract_id": "Orders"},
            )

            assert display_name_result.is_error is False
            assert display_name_result.structured_content is not None
            assert (
                display_name_result.structured_content["id"]
                == "contractguard-orders"
            )


            # Verify that unknown contract IDs are rejected.
            invalid_result = await client.call_tool(
                "get_data_contract",
                {
                    "contract_id": "unknown-contract",
                },
            )

            assert invalid_result.is_error is True

    anyio.run(run_test)

def test_get_data_quality_report_returns_aggregated_report(
    tmp_path: Path,
    monkeypatch,
) -> None:
    report_path = tmp_path / "quality-reports.json"

    expected_report = {
        "dataset": "orders",
        "contract_id": "contractguard-orders",
        "contract_version": "1.0.0",
        "records_examined": 120,
        "records_accepted": 120,
        "records_rejected": 0,
        "acceptance_rate_percent": 100.0,
        "rejection_rate_percent": 0.0,
        "parquet_exists": True,
    }

    report_path.write_text(
        json.dumps({
            "datasets": {
                "orders": expected_report,
            }
        }),
        encoding="utf-8",
    )

    # Direct the MCP server to our temporary test file.
    monkeypatch.setattr(
        mcp_server,
        "QUALITY_REPORT_PATH",
        report_path,
        raising=False,
    )

    async def run_test() -> None:
        async with Client(server) as client:

            tools_result = await client.list_tools()

            tool_names = {
                tool.name for tool in tools_result.tools
            }

            assert "get_data_quality_report" in tool_names

            result = await client.call_tool(
                "get_data_quality_report",
                {
                    "dataset": "orders",
                },
            )

            assert result.is_error is False
            assert result.structured_content is not None

            assert result.structured_content == expected_report
            # Dataset names should work regardless of capitalization.
            capitalized_result = await client.call_tool(
                "get_data_quality_report",
                {
                    "dataset": "Orders",
                },
            )

            assert capitalized_result.is_error is False
            assert capitalized_result.structured_content == expected_report
            # Unknown datasets must be rejected.
            invalid_result = await client.call_tool(
                "get_data_quality_report",
                {
                    "dataset": "unknown-dataset",
                },
            )

            assert invalid_result.is_error is True

    anyio.run(run_test)

def test_api_ingestion_reports_are_available_through_mcp(
    tmp_path: Path,
    monkeypatch,
) -> None:
    generated_directory = tmp_path / "generated"
    quality_report_path = (
        tmp_path / "runtime" / "quality-reports.json"
    )

    # Make the API and MCP server use the same temporary files.
    monkeypatch.setattr(
        api,
        "GENERATED_DATA_DIRECTORY",
        generated_directory,
    )

    monkeypatch.setattr(
        api,
        "QUALITY_REPORT_PATH",
        quality_report_path,
    )

    monkeypatch.setattr(
        mcp_server,
        "QUALITY_REPORT_PATH",
        quality_report_path,
    )

    # Generate the datasets and save their quality reports.
    with TestClient(api.app) as api_client:
        response = api_client.post("/ingestion/synthetic")

    assert response.status_code == 200
    assert quality_report_path.is_file()

    async def run_test() -> None:
        async with Client(server) as client:

            for dataset, expected_examined in (
                ("customers", 24),
                ("orders", 120),
            ):
                result = await client.call_tool(
                    "get_data_quality_report",
                    {"dataset": dataset},
                )

                assert result.is_error is False
                assert result.structured_content is not None

                report = result.structured_content

                assert report["dataset"] == dataset
                assert report["records_examined"] == expected_examined
                assert report["records_accepted"] == expected_examined
                assert report["records_rejected"] == 0
                assert report["acceptance_rate_percent"] == 100.0
                assert report["rejection_rate_percent"] == 0.0
                assert report["parquet_exists"] is True

    anyio.run(run_test)


def test_run_approved_analytics_executes_only_approved_queries(
    tmp_path: Path,
    monkeypatch,
) -> None:
    # Generate deterministic test datasets.
    ingest_synthetic_datasets(
        output_dir=tmp_path,
    )

    # Create the analytics service using those test datasets.
    analytics_service = ApprovedAnalyticsService(
        data_dir=tmp_path,
    )

    # Make the MCP server use this test service.
    monkeypatch.setattr(
        mcp_server,
        "get_analytics_service",
        lambda: analytics_service,
        raising=False,
    )

    approved_queries = (
        "orders_by_status",
        "paid_order_summary",
        "revenue_by_period",
        "revenue_by_country",
        "revenue_by_country_and_period",
    )

    async def run_test() -> None:
        async with Client(server) as client:

            tools_result = await client.list_tools()

            tool_names = {
                tool.name for tool in tools_result.tools
            }

            assert "run_approved_analytics" in tool_names

            # Execute every approved analytical query.
            for query_name in approved_queries:
                result = await client.call_tool(
                    "run_approved_analytics",
                    {
                        "query_name": query_name,
                    },
                )

                assert result.is_error is False
                assert result.structured_content is not None

                payload = result.structured_content

                assert payload["query_name"] == query_name
                assert isinstance(payload["rows"], list)
                assert payload["policy_id"] == (
                    "contractguard-analyst-policy"
                )
                assert payload["policy_version"] == "1.0.0"

                assert len(payload["contracts_used"]) > 0
                # Verify that backend governance evidence survives MCP.
                policy_decisions = payload["policy_decisions"]

                assert len(policy_decisions) > 0

                assert all(
                    set(decision) == {
                        "allowed",
                        "reason",
                        "policy_id",
                        "policy_version",
                    }
                    for decision in policy_decisions
                )

                assert all(
                    decision["allowed"] is True
                    for decision in policy_decisions
                )

                assert all(
                    decision["policy_id"] == (
                        "contractguard-analyst-policy"
                    )
                    and decision["policy_version"] == "1.0.0"
                    for decision in policy_decisions
                )
            # A known natural-language alias must resolve to an approved query.
            alias_result = await client.call_tool(
                "run_approved_analytics",
                {
                    "query_name": "total_paid_revenue_and_orders",
                },
            )

            assert alias_result.is_error is False
            assert alias_result.structured_content is not None
            assert alias_result.structured_content["query_name"] == (
                "paid_order_summary"
            )

            # Arbitrary SQL must not be accepted.
            invalid_result = await client.call_tool(
                "run_approved_analytics",
                {
                    "query_name": "raw_sql",
                },
            )

            assert invalid_result.is_error is True

            # Unknown analytical operations must also be rejected.
            unknown_result = await client.call_tool(
                "run_approved_analytics",
                {
                    "query_name": "dump_all_customers",
                },
            )

            assert unknown_result.is_error is True

    anyio.run(run_test)
def test_run_approved_analytics_returns_structured_policy_denial(
    monkeypatch,
) -> None:
    denied_decision = PolicyDecision(
        allowed=False,
        reason="Access to customers.email is denied.",
        policy_id="contractguard-analyst-policy",
        policy_version="1.0.0",
    )

    # Simulate the analytics service rejecting a query.
    class DeniedAnalyticsService:
        def query_orders_by_status(self):
            raise AssertionError("Unexpected analytics method call.")

        def query_paid_order_summary(self):
            raise PolicyDeniedError(denied_decision)

        def query_revenue_by_period(self):
            raise AssertionError("Unexpected analytics method call.")

        def query_revenue_by_country(self):
            raise AssertionError("Unexpected analytics method call.")

        def query_revenue_by_country_and_period(self):
            raise AssertionError("Unexpected analytics method call.")
    # Make the MCP server use the simulated service.
    monkeypatch.setattr(
        mcp_server,
        "get_analytics_service",
        lambda: DeniedAnalyticsService(),
    )

    async def run_test() -> None:
        async with Client(server) as client:
            result = await client.call_tool(
                "run_approved_analytics",
                {
                    "query_name": "paid_order_summary",
                },
            )

            assert result.is_error is False
            assert result.structured_content is not None

            payload = result.structured_content

            assert payload == {
                "status": "denied",
                "query_name": "paid_order_summary",
                "policy_id": "contractguard-analyst-policy",
                "policy_version": "1.0.0",
                "policy_decisions": [
                    {
                        "allowed": False,
                        "reason": "Access to customers.email is denied.",
                        "policy_id": "contractguard-analyst-policy",
                        "policy_version": "1.0.0",
                    }
                ],
            }

            # A rejected query must never return analytical data.
            assert "rows" not in payload
            assert "contracts_used" not in payload

    anyio.run(run_test)