"""MCP server exposing approved ContractGuard operations."""

import json
import os
from pathlib import Path
from typing import Any

import yaml
from mcp.server import MCPServer

from contractguard.analytics import (
    ApprovedAnalyticsService,
    PolicyDeniedError,
)
from contractguard.contracts import (
    DEFAULT_SCHEMA_PATH,
    get_contract_description,
    validate_contracts_directory,
)

server = MCPServer("ContractGuard")

PROJECT_ROOT = Path(__file__).resolve().parents[3]

CONTRACTS_DIRECTORY = PROJECT_ROOT / "contracts"

GENERATED_DATA_DIRECTORY = (
    PROJECT_ROOT / "data" / "generated"
)

POLICY_PATH = (
    PROJECT_ROOT / "policies" / "agent-access-policy.yaml"
)

ODCS_SCHEMA_PATH = PROJECT_ROOT / DEFAULT_SCHEMA_PATH
QUALITY_REPORT_PATH = (
    PROJECT_ROOT / "data" / "runtime" / "quality-reports.json"
)
def get_analytics_service() -> ApprovedAnalyticsService:
    """Create the analytics service using ContractGuard's local resources."""

    return ApprovedAnalyticsService(
        data_dir=GENERATED_DATA_DIRECTORY,
        contracts_dir=CONTRACTS_DIRECTORY,
        policy_path=POLICY_PATH,
        schema_path=ODCS_SCHEMA_PATH,
    )
@server.tool()
def list_data_products() -> dict[str, Any]:
    """List registered data products and their contract validation results."""

    results = validate_contracts_directory()

    products = [
        {
            "contract_id": result.contract_id,
            "name": result.name,
            "version": result.version,
            "api_version": result.api_version,
            "description": get_contract_description(result.document),
            "valid": result.valid,
            "issues": [
                {
                    "path": issue.path,
                    "message": issue.message,
                }
                for issue in result.issues
            ],
        }
        for result in results
    ]

    return {
        "count": len(products),
        "products": products,
    }

@server.tool()
def get_data_quality_report(dataset: str) -> dict[str, Any]:
    """Retrieve an aggregated, privacy-preserving data quality report."""

    allowed_datasets = {"customers", "orders"}

    normalized_dataset = dataset.strip().casefold()

    if not normalized_dataset:
        raise ValueError("The dataset name cannot be empty.")

    if normalized_dataset not in allowed_datasets:
        raise ValueError(
            f"Unknown dataset '{dataset}'. "
            f"Allowed datasets: {sorted(allowed_datasets)}."
        )

    if not QUALITY_REPORT_PATH.is_file():
        raise ValueError(
            "No data quality report exists. "
            "Run data ingestion before requesting a report."
        )

    try:
        saved_data = json.loads(
            QUALITY_REPORT_PATH.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as exc:
        raise ValueError(
            "The saved quality report contains invalid JSON."
        ) from exc

    if not isinstance(saved_data, dict):
        raise TypeError("The saved quality report must contain a JSON object.")

    if "datasets" not in saved_data:
        raise ValueError("The saved quality report has no dataset collection.")

    datasets = saved_data["datasets"]

    if not isinstance(datasets, dict):
        raise TypeError("The quality report dataset collection must be an object.")

    if normalized_dataset not in datasets:
        raise ValueError(
            f"No quality report exists for dataset '{dataset}'."
        )

    report = datasets[normalized_dataset]

    if not isinstance(report, dict):
        raise TypeError(
            f"The quality report for '{dataset}' must be an object."
        )

    # Only expose explicitly approved report fields.
    allowed_fields = (
        "dataset",
        "contract_id",
        "contract_version",
        "records_examined",
        "records_accepted",
        "records_rejected",
        "acceptance_rate_percent",
        "rejection_rate_percent",
        "parquet_exists",
    )

    missing_fields = [
        field for field in allowed_fields
        if field not in report
    ]

    if missing_fields:
        raise ValueError(
            f"The quality report is missing required fields: {missing_fields}."
        )

    return {
        field: report[field]
        for field in allowed_fields
    }
@server.tool()
def get_data_contract(contract_id: str) -> dict[str, Any]:
    """Retrieve an ODCS contract using its registered contract ID."""

    if not contract_id.strip():
        raise ValueError("The contract ID cannot be empty.")

    requested_identifier = contract_id.strip().casefold()

    for contract_path in sorted(
        CONTRACTS_DIRECTORY.glob("*.odcs.yaml")
    ):
        with contract_path.open(encoding="utf-8") as file:
            contract = yaml.safe_load(file)

        if not isinstance(contract, dict):
            continue

        registered_id = contract.get("id")
        registered_name = contract.get("name")

        matches_id = (
            isinstance(registered_id, str)
            and registered_id.casefold() == requested_identifier
        )

        matches_name = (
            isinstance(registered_name, str)
            and registered_name.casefold() == requested_identifier
        )

        if matches_id or matches_name:
            return contract

    raise ValueError(
        f"No data contract found with ID '{contract_id}'."
    )

@server.tool()
def run_approved_analytics(query_name: str) -> dict[str, Any]:
    """Execute one approved analytical query through the access policy."""

    analytics_service = get_analytics_service()

    approved_methods = {
        "orders_by_status": analytics_service.query_orders_by_status,
        "paid_order_summary": analytics_service.query_paid_order_summary,
        "revenue_by_period": analytics_service.query_revenue_by_period,
        "revenue_by_country": analytics_service.query_revenue_by_country,
        "revenue_by_country_and_period": (
            analytics_service.query_revenue_by_country_and_period
        ),
    }

    query_aliases = {
        "total_paid_revenue_and_orders": "paid_order_summary",
        "total_paid_revenue": "paid_order_summary",
        "total_paid_revenue_and_paid_orders": "paid_order_summary",
        "total_paid_revenue_and_order_count": "paid_order_summary",
    }

    requested_query_name = query_name.strip().casefold()

    canonical_query_name = query_aliases.get(
        requested_query_name,
        requested_query_name,
    )

    if canonical_query_name not in approved_methods:
        raise ValueError(
            f"Analytical query '{query_name}' is not available. "
            f"Approved queries: {sorted(approved_methods)}."
        )

    try:
        result = approved_methods[canonical_query_name]()
    except PolicyDeniedError as error:
        decision = error.decision

        return {
            "status": "denied",
            "query_name": canonical_query_name,
            "policy_id": decision.policy_id,
            "policy_version": decision.policy_version,
            "policy_decisions": [
                {
                    "allowed": decision.allowed,
                    "reason": decision.reason,
                    "policy_id": decision.policy_id,
                    "policy_version": decision.policy_version,
                }
            ],
        }

    return {
        "status": "success",
        "query_name": result.query_name,
        "metric_definition": result.metric_definition,
        "rows": list(result.rows),
        "contracts_used": list(result.contracts_used),
        "policy_id": result.policy_id,
        "policy_version": result.policy_version,
        "policy_decisions": [
            {
                "allowed": decision.allowed,
                "reason": decision.reason,
                "policy_id": decision.policy_id,
                "policy_version": decision.policy_version,
            }
            for decision in result.policy_decisions
        ],
    }

if __name__ == "__main__":
    server.run(
        transport="streamable-http",
        host=os.getenv("CONTRACTGUARD_MCP_HOST", "127.0.0.1"),
        port=int(os.getenv("CONTRACTGUARD_MCP_PORT", "8001")),
    )