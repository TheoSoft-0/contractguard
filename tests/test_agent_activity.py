"""Tests for privacy-preserving agent activity records."""

from types import SimpleNamespace

from pydantic_ai.messages import ToolCallPart, ToolReturnPart

from contractguard.agent_activity import build_agent_activity


def create_tool_messages(
    tool_name: str,
    arguments: dict | str,
    content: dict,
    outcome: str = "success",
) -> list[SimpleNamespace]:
    """Create messages containing one actual tool call and return."""

    tool_call = ToolCallPart(
        tool_name=tool_name,
        args=arguments,
        tool_call_id="test-call-1",
    )

    tool_return = ToolReturnPart(
        tool_name=tool_name,
        content=content,
        tool_call_id="test-call-1",
        outcome=outcome,
    )

    return [
        SimpleNamespace(parts=[tool_call]),
        SimpleNamespace(parts=[tool_return]),
    ]


def test_successful_analytics_activity_preserves_governance_evidence() -> None:
    messages = create_tool_messages(
        tool_name="run_approved_analytics",
        arguments='{"query_name":"paid_order_summary","secret":"hidden"}',
        content={
            "status": "success",
            "query_name": "paid_order_summary",
            "metric_definition": "Total paid revenue and paid order count.",
            "rows": [
                {
                    "paid_revenue_dkk": "135762.12",
                    "paid_order_count": 69,
                    "customer_email": "private@example.com",
                }
            ],
            "contracts_used": [
                {
                    "dataset": "orders",
                    "contract_id": "contractguard-orders",
                    "contract_version": "1.0.0",
                    "extra_field": "must not appear",
                }
            ],
            "policy_id": "contractguard-analyst-policy",
            "policy_version": "1.0.0",
            "policy_decisions": [
                {
                    "allowed": True,
                    "reason": "Query is approved.",
                    "policy_id": "contractguard-analyst-policy",
                    "policy_version": "1.0.0",
                    "extra_field": "must not appear",
                }
            ],
        },
    )

    activity = build_agent_activity(messages)

    assert len(activity) == 1

    record = activity[0]

    assert record["tool_name"] == "run_approved_analytics"
    assert record["arguments"] == {
        "query_name": "paid_order_summary",
    }
    assert record["outcome"] == "success"

    assert record["result"]["status"] == "success"
    assert record["result"]["query_name"] == "paid_order_summary"

    assert record["result"]["rows"] == [
        {
            "paid_revenue_dkk": "135762.12",
            "paid_order_count": 69,
        }
    ]

    assert record["result"]["contracts_used"] == [
        {
            "dataset": "orders",
            "contract_id": "contractguard-orders",
            "contract_version": "1.0.0",
        }
    ]

    assert record["result"]["policy_decisions"] == [
        {
            "allowed": True,
            "reason": "Query is approved.",
            "policy_id": "contractguard-analyst-policy",
            "policy_version": "1.0.0",
        }
    ]

    # Restricted customer information must not appear in activity.
    assert "private@example.com" not in repr(activity)
    assert "must not appear" not in repr(activity)
    assert "hidden" not in repr(activity)


def test_denied_analytics_activity_preserves_policy_decision() -> None:
    messages = create_tool_messages(
        tool_name="run_approved_analytics",
        arguments={"query_name": "paid_order_summary"},
        content={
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
            "rows": [
                {
                    "paid_revenue_dkk": "999999.00",
                }
            ],
        },
    )

    activity = build_agent_activity(messages)

    assert len(activity) == 1

    record = activity[0]

    assert record["outcome"] == "denied"
    assert record["result"]["status"] == "denied"

    assert record["result"]["policy_decisions"] == [
        {
            "allowed": False,
            "reason": "Access to customers.email is denied.",
            "policy_id": "contractguard-analyst-policy",
            "policy_version": "1.0.0",
        }
    ]

    # A rejected query must not expose analytical results.
    assert "rows" not in record["result"]
    assert "999999.00" not in repr(activity)


def test_failed_tool_call_does_not_expose_exception_details() -> None:
    messages = create_tool_messages(
        tool_name="get_data_quality_report",
        arguments={"dataset": "orders"},
        content="Internal exception details must remain hidden.",
        outcome="failed",
    )

    activity = build_agent_activity(messages)

    assert activity == [
        {
            "tool_name": "get_data_quality_report",
            "arguments": {
                "dataset": "orders",
            },
            "outcome": "failed",
            "result": None,
        }
    ]