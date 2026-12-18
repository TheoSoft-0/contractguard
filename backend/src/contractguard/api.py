"""FastAPI application for ContractGuard."""

"""FastAPI application for ContractGuard."""

import json
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI

from contractguard.analytics import ApprovedAnalyticsService
from contractguard.contracts import (
    DEFAULT_SCHEMA_PATH,
    validate_contracts_directory,
)
from contractguard.ingestion import (
    ingest_synthetic_datasets,
    save_quality_reports,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]

CONTRACTS_DIRECTORY = PROJECT_ROOT / "contracts"

GENERATED_DATA_DIRECTORY = (
    PROJECT_ROOT / "data" / "generated"
)

QUALITY_REPORT_PATH = (
    PROJECT_ROOT / "data" / "runtime" / "quality-reports.json"
)

ODCS_SCHEMA_PATH = PROJECT_ROOT / DEFAULT_SCHEMA_PATH
app = FastAPI(
    title="ContractGuard API",
    description="Backend API for contract-governed data access.",
    version="0.1.0",
)


def get_analytics_service() -> ApprovedAnalyticsService:
    """Provide the analytics service for API requests."""
    return ApprovedAnalyticsService()


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report whether the ContractGuard API is responding."""
    return {
        "status": "ok",
        "service": "contractguard-api",
    }


@app.get("/contracts")
def get_contract_catalog() -> dict[str, object]:
    """Return registered contracts and their validation results."""

    results = validate_contracts_directory()

    contracts = [
        {
            "contract_id": result.contract_id,
            "name": result.name,
            "version": result.version,
            "api_version": result.api_version,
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

    valid_count = sum(
        1 for contract in contracts if contract["valid"]
    )

    invalid_count = len(contracts) - valid_count

    return {
        "count": len(contracts),
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "contracts": contracts,
    }
@app.post("/ingestion/synthetic")
def ingest_synthetic_data() -> dict[str, object]:
    """Generate, validate, and store synthetic datasets and quality reports."""

    GENERATED_DATA_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    reports = ingest_synthetic_datasets(
        contracts_dir=CONTRACTS_DIRECTORY,
        output_dir=GENERATED_DATA_DIRECTORY,
        schema_path=ODCS_SCHEMA_PATH,
    )

    save_quality_reports(
        reports=reports,
        report_path=QUALITY_REPORT_PATH,
    )

    saved_report = json.loads(
        QUALITY_REPORT_PATH.read_text(encoding="utf-8")
    )

    return {
        "status": "completed",
        "datasets": saved_report["datasets"],
    }

@app.get("/analytics/paid-order-summary")
def get_paid_order_summary(
    analytics_service: Annotated[
        ApprovedAnalyticsService,
        Depends(get_analytics_service),
    ],
) -> dict[str, object]:
    """Return paid-order metrics through the approved analytics service."""

    result = analytics_service.query_paid_order_summary()

    return {
        "query_name": result.query_name,
        "metric_definition": result.metric_definition,
        "rows": list(result.rows),
        "contracts_used": list(result.contracts_used),
        "policy_id": result.policy_id,
        "policy_version": result.policy_version,
    }