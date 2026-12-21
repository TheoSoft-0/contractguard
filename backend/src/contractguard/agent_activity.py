"""Build privacy-preserving activity records from agent execution messages."""

import json
from collections.abc import Iterable
from typing import Any

from pydantic_ai.messages import ToolCallPart, ToolReturnPart

TOOL_ARGUMENT_FIELDS = {
    "list_data_products": (),
    "get_data_contract": ("contract_id",),
    "get_data_quality_report": ("dataset",),
    "run_approved_analytics": ("query_name",),
}

QUALITY_REPORT_FIELDS = (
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

ANALYTICS_ROW_FIELDS = {
    "country",
    "period_month",
    "status",
    "order_count",
    "total_amount_dkk",
    "paid_revenue_dkk",
    "paid_order_count",
    "average_paid_order_value_dkk",
    "is_approved_revenue",
}

SCALAR_TYPES = (str, int, float, bool)


def _parse_arguments(raw_arguments: Any) -> dict[str, Any]:
    """Parse tool arguments without assuming their representation."""

    if isinstance(raw_arguments, dict):
        return raw_arguments

    if isinstance(raw_arguments, str):
        try:
            parsed = json.loads(raw_arguments)
        except json.JSONDecodeError:
            return {}

        if isinstance(parsed, dict):
            return parsed

    return {}


def _sanitize_arguments(
    tool_name: str,
    raw_arguments: Any,
) -> dict[str, str]:
    """Keep only explicitly approved arguments for each tool."""

    allowed_fields = TOOL_ARGUMENT_FIELDS.get(tool_name, ())
    arguments = _parse_arguments(raw_arguments)

    return {
        field: arguments[field]
        for field in allowed_fields
        if isinstance(arguments.get(field), str)
    }


def _sanitize_policy_decisions(
    raw_decisions: Any,
) -> list[dict[str, Any]]:
    """Keep only approved policy-decision fields."""

    if not isinstance(raw_decisions, list):
        return []

    decisions = []

    for decision in raw_decisions:
        if not isinstance(decision, dict):
            continue

        safe_decision = {}

        if isinstance(decision.get("allowed"), bool):
            safe_decision["allowed"] = decision["allowed"]

        for field in ("reason", "policy_id", "policy_version"):
            value = decision.get(field)

            if isinstance(value, str):
                safe_decision[field] = value

        decisions.append(safe_decision)

    return decisions


def _sanitize_contracts_used(
    raw_contracts: Any,
) -> list[dict[str, str]]:
    """Keep contract identifiers and versions used by analytics."""

    if not isinstance(raw_contracts, list):
        return []

    allowed_fields = (
        "dataset",
        "contract_id",
        "contract_version",
    )

    contracts = []

    for contract in raw_contracts:
        if not isinstance(contract, dict):
            continue

        safe_contract = {
            field: contract[field]
            for field in allowed_fields
            if isinstance(contract.get(field), str)
        }

        contracts.append(safe_contract)

    return contracts


def _sanitize_analytics_rows(
    raw_rows: Any,
) -> list[dict[str, Any]]:
    """Keep approved aggregate columns and scalar values only."""

    if not isinstance(raw_rows, list):
        return []

    rows = []

    for row in raw_rows:
        if not isinstance(row, dict):
            continue

        safe_row = {
            field: row[field]
            for field in ANALYTICS_ROW_FIELDS
            if field in row
            and (
                isinstance(row[field], SCALAR_TYPES)
                or row[field] is None
            )
        }

        rows.append(safe_row)

    return rows


def _sanitize_tool_result(
    tool_name: str,
    raw_result: Any,
) -> dict[str, Any] | None:
    """Return a safe summary of a known MCP tool result."""

    if not isinstance(raw_result, dict):
        return None

    if tool_name == "run_approved_analytics":
        status = raw_result.get("status", "success")

        if status == "denied":
            return {
                "status": "denied",
                "query_name": raw_result.get("query_name"),
                "policy_id": raw_result.get("policy_id"),
                "policy_version": raw_result.get("policy_version"),
                "policy_decisions": _sanitize_policy_decisions(
                    raw_result.get("policy_decisions")
                ),
            }

        if status != "success":
            return None

        return {
            "status": "success",
            "query_name": raw_result.get("query_name"),
            "metric_definition": raw_result.get("metric_definition"),
            "rows": _sanitize_analytics_rows(
                raw_result.get("rows")
            ),
            "contracts_used": _sanitize_contracts_used(
                raw_result.get("contracts_used")
            ),
            "policy_id": raw_result.get("policy_id"),
            "policy_version": raw_result.get("policy_version"),
            "policy_decisions": _sanitize_policy_decisions(
                raw_result.get("policy_decisions")
            ),
        }

    if tool_name == "get_data_quality_report":
        return {
            field: raw_result[field]
            for field in QUALITY_REPORT_FIELDS
            if field in raw_result
            and (
                isinstance(raw_result[field], SCALAR_TYPES)
                or raw_result[field] is None
            )
        }

    if tool_name == "list_data_products":
        raw_products = raw_result.get("products")
        products = []

        if isinstance(raw_products, list):
            for product in raw_products:
                if not isinstance(product, dict):
                    continue

                safe_product = {
                    field: product[field]
                    for field in (
                        "contract_id",
                        "name",
                        "version",
                        "api_version",
                        "valid",
                    )
                    if isinstance(product.get(field), SCALAR_TYPES)
                }

                issues = product.get("issues")

                if isinstance(issues, list):
                    safe_product["issues_count"] = len(issues)

                products.append(safe_product)

        return {
            "count": raw_result.get("count"),
            "products": products,
        }

    if tool_name == "get_data_contract":
        allowed_fields = (
            "id",
            "name",
            "version",
            "apiVersion",
            "kind",
            "status",
            "description",
        )

        return {
            field: raw_result[field]
            for field in allowed_fields
            if isinstance(raw_result.get(field), str)
        }

    return None


def build_agent_activity(
    messages: Iterable[Any],
) -> list[dict[str, Any]]:
    """Pair actual tool calls with their corresponding tool returns."""

    activity = []
    calls_by_id = {}

    for message in messages:
        for part in getattr(message, "parts", ()):
            if isinstance(part, ToolCallPart):
                activity_record = {
                    "tool_name": part.tool_name,
                    "arguments": _sanitize_arguments(
                        part.tool_name,
                        part.args,
                    ),
                    "outcome": "pending",
                    "result": None,
                }

                activity.append(activity_record)
                calls_by_id[part.tool_call_id] = activity_record

            elif isinstance(part, ToolReturnPart):
                activity_record = calls_by_id.get(
                    part.tool_call_id
                )

                if activity_record is None:
                    continue

                outcome = part.outcome

                activity_record["outcome"] = outcome

                if outcome in ("success", "denied"):
                    safe_result = _sanitize_tool_result(
                        part.tool_name,
                        part.content,
                    )

                    activity_record["result"] = safe_result

                    if (
                        isinstance(safe_result, dict)
                        and safe_result.get("status") == "denied"
                    ):
                        activity_record["outcome"] = "denied"

    return activity