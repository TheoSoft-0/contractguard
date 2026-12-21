"""Agent access policy enforcement (FR-008) and approved DuckDB analytics (FR-007)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
import yaml

from contractguard.contracts import (
    DEFAULT_SCHEMA_PATH,
    load_odcs_validator,
    validate_contract_file,
)

DEFAULT_POLICY_PATH = Path("policies/agent-access-policy.yaml")
DEFAULT_CONTRACTS_DIR = Path("contracts")
DEFAULT_GENERATED_DIR = Path("data/generated")

APPROVED_PAID_STATUS = "paid"
ALL_ORDER_STATUSES = frozenset({"pending", "paid", "cancelled", "refunded"})


@dataclass(frozen=True)
class PolicyDecision:
    """Explicit result of an agent access policy check (FR-008, FR-011)."""

    allowed: bool
    reason: str
    policy_id: str
    policy_version: str

@dataclass(frozen=True)
class GovernanceEvidence:
    """Evidence produced by backend governance checks."""

    contracts_used: tuple[dict[str, str], ...]
    policy_decisions: tuple[PolicyDecision, ...]


class PolicyDeniedError(PermissionError):
    """Raised when a backend access-policy decision denies a request."""

    def __init__(self, decision: PolicyDecision) -> None:
        self.decision = decision
        super().__init__(decision.reason)

@dataclass(frozen=True)
class DatasetAccessRule:
    """Dataset-level column permissions declared in the agent access policy."""

    dataset: str
    contract_id: str
    allowed_columns: frozenset[str]
    denied_columns: dict[str, str]


@dataclass(frozen=True)
class AgentAccessPolicy:
    """Loaded and parsed agent access policy."""

    policy_id: str
    version: str
    agent_role: str
    datasets: dict[str, DatasetAccessRule]
    approved_queries: frozenset[str]
    denied_operations: dict[str, str]


@dataclass(frozen=True)
class AnalyticalQueryResult:
    """Structured analytical result with governance provenance (FR-007, FR-011)."""

    query_name: str
    metric_definition: str
    rows: tuple[dict[str, Any], ...]
    contracts_used: tuple[dict[str, str], ...]
    policy_id: str
    policy_version: str
    policy_decisions: tuple[PolicyDecision, ...]


def _escape_sql_path(path: Path) -> str:
    return str(path).replace("'", "''")


def load_access_policy(policy_path: Path = DEFAULT_POLICY_PATH) -> AgentAccessPolicy:
    """Load and validate the declarative agent access policy YAML."""
    if not policy_path.exists():
        raise FileNotFoundError(f"Agent access policy not found: {policy_path}")

    raw = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise TypeError(f"Agent access policy must be a YAML mapping: {policy_path}")

    datasets: dict[str, DatasetAccessRule] = {}
    for dataset_name, cfg in (raw.get("datasets") or {}).items():
        datasets[dataset_name] = DatasetAccessRule(
            dataset=dataset_name,
            contract_id=str(cfg.get("contractId") or dataset_name),
            allowed_columns=frozenset(cfg.get("allowedColumns") or []),
            denied_columns={
                str(col): str(msg) for col, msg in (cfg.get("deniedColumns") or {}).items()
            },
        )

    return AgentAccessPolicy(
        policy_id=str(raw.get("policyId") or "unknown-policy"),
        version=str(raw.get("version") or "0.0.0"),
        agent_role=str(raw.get("agentRole") or "business_analyst"),
        datasets=datasets,
        approved_queries=frozenset(raw.get("approvedQueries") or []),
        denied_operations={
            str(op): str(msg) for op, msg in (raw.get("deniedOperations") or {}).items()
        },
    )


def check_column_access(
    policy: AgentAccessPolicy,
    dataset: str,
    column: str,
) -> PolicyDecision:
    """Evaluate whether the agent is allowed to access a specific dataset column (FR-008)."""
    rule = policy.datasets.get(dataset)
    if rule is None:
        return PolicyDecision(
            allowed=False,
            reason=f"Dataset '{dataset}' is not approved for agent access.",
            policy_id=policy.policy_id,
            policy_version=policy.version,
        )

    if column in rule.denied_columns:
        return PolicyDecision(
            allowed=False,
            reason=rule.denied_columns[column],
            policy_id=policy.policy_id,
            policy_version=policy.version,
        )

    if column not in rule.allowed_columns:
        return PolicyDecision(
            allowed=False,
            reason=f"Column '{dataset}.{column}' is not on the approved allowlist.",
            policy_id=policy.policy_id,
            policy_version=policy.version,
        )

    return PolicyDecision(
        allowed=True,
        reason=f"Column '{dataset}.{column}' is approved by policy '{policy.policy_id}'.",
        policy_id=policy.policy_id,
        policy_version=policy.version,
    )


def check_query_access(policy: AgentAccessPolicy, query_name: str) -> PolicyDecision:
    """Evaluate whether a named analytical query or operation is permitted (FR-008)."""
    if query_name in policy.denied_operations:
        return PolicyDecision(
            allowed=False,
            reason=policy.denied_operations[query_name],
            policy_id=policy.policy_id,
            policy_version=policy.version,
        )

    if query_name not in policy.approved_queries:
        return PolicyDecision(
            allowed=False,
            reason=f"Query '{query_name}' is not in the approved analytical query catalog.",
            policy_id=policy.policy_id,
            policy_version=policy.version,
        )

    return PolicyDecision(
        allowed=True,
        reason=f"Query '{query_name}' is approved by policy '{policy.policy_id}'.",
        policy_id=policy.policy_id,
        policy_version=policy.version,
    )


class ApprovedAnalyticsService:
    """Executes policy-approved analytical queries on validated Parquet datasets (FR-007)."""

    def __init__(
        self,
        data_dir: Path = DEFAULT_GENERATED_DIR,
        contracts_dir: Path = DEFAULT_CONTRACTS_DIR,
        policy_path: Path = DEFAULT_POLICY_PATH,
        schema_path: Path = DEFAULT_SCHEMA_PATH,
    ) -> None:
        self.data_dir = data_dir
        self.contracts_dir = contracts_dir
        self.policy = load_access_policy(policy_path)
        self.schema_path = schema_path

    def _verify_governance(
        self,
        query_name: str,
        required_columns: list[tuple[str, str]],
    ) -> GovernanceEvidence:
        """Validate query and column permissions before accessing datasets."""

        policy_decisions: list[PolicyDecision] = []

        query_decision = check_query_access(self.policy, query_name)
        policy_decisions.append(query_decision)

        if not query_decision.allowed:
            raise PolicyDeniedError(query_decision)

        needed_datasets: list[str] = []

        for dataset, column in required_columns:
            column_decision = check_column_access(
                self.policy,
                dataset,
                column,
            )

            policy_decisions.append(column_decision)

            if not column_decision.allowed:
                raise PolicyDeniedError(column_decision)

            if dataset not in needed_datasets:
                needed_datasets.append(dataset)

        validator = load_odcs_validator(self.schema_path)
        contracts_meta: list[dict[str, str]] = []

        for dataset in needed_datasets:
            contract_path = self.contracts_dir / f"{dataset}.odcs.yaml"

            result = validate_contract_file(
                contract_path,
                validator=validator,
            )

            if not result.valid:
                raise ValueError(
                    f"Cannot query dataset '{dataset}': contract is invalid."
                )

            parquet_path = self.data_dir / f"{dataset}.parquet"

            if not parquet_path.exists():
                raise FileNotFoundError(
                    f"Validated Parquet dataset missing for '{dataset}': {parquet_path}"
                )

            contracts_meta.append(
                {
                    "dataset": dataset,
                    "contract_id": result.contract_id or dataset,
                    "contract_version": result.version or "unknown",
                }
            )

        return GovernanceEvidence(
            contracts_used=tuple(contracts_meta),
            policy_decisions=tuple(policy_decisions),
        )



    def _orders_parquet(self) -> str:
        return _escape_sql_path(self.data_dir / "orders.parquet")

    def _customers_parquet(self) -> str:
        return _escape_sql_path(self.data_dir / "customers.parquet")

    def query_orders_by_status(self) -> AnalyticalQueryResult:
        """Return order counts and DKK totals broken down by order status (FR-007)."""
        governance = self._verify_governance(
            "orders_by_status",
            [("orders", "order_id"), ("orders", "amount_dkk"), ("orders", "status")],
        )

        con = duckdb.connect(":memory:")
        try:
            raw_rows = con.execute(
                f"""
                SELECT
                    status,
                    COUNT(*)::BIGINT AS order_count,
                    COALESCE(SUM(amount_dkk), 0)::DECIMAL(14, 2) AS total_amount_dkk,
                    (status = '{APPROVED_PAID_STATUS}') AS is_approved_revenue
                FROM read_parquet('{self._orders_parquet()}')
                GROUP BY status
                ORDER BY status ASC
                """
            ).fetchall()
        finally:
            con.close()

        rows = tuple(
            {
                "status": str(row[0]),
                "order_count": int(row[1]),
                "total_amount_dkk": str(Decimal(str(row[2]))),
                "is_approved_revenue": bool(row[3]),
            }
            for row in raw_rows
        )

        return AnalyticalQueryResult(
            query_name="orders_by_status",
            metric_definition=(
                "Order count and total amount_dkk grouped by order status. "
                "Only status='paid' counts toward approved revenue."
            ),
            rows=rows,
            contracts_used=governance.contracts_used,
policy_decisions=governance.policy_decisions,
            policy_id=self.policy.policy_id,
            policy_version=self.policy.version,
        )
    def query_paid_order_summary(self) -> AnalyticalQueryResult:
        """Return total paid revenue, order count, and average order value."""

        governance = self._verify_governance(
            "paid_order_summary",
            [
                ("orders", "order_id"),
                ("orders", "amount_dkk"),
                ("orders", "status"),
            ],
        )

        con = duckdb.connect(":memory:")

        try:
            raw_row = con.execute(
                f"""
                SELECT
                    COUNT(*) FILTER (
                        WHERE status = '{APPROVED_PAID_STATUS}'
                    )::BIGINT AS paid_order_count,

                    COALESCE(
                        SUM(amount_dkk) FILTER (
                            WHERE status = '{APPROVED_PAID_STATUS}'
                        ),
                        0
                    )::DECIMAL(14, 2) AS paid_revenue_dkk

                FROM read_parquet('{self._orders_parquet()}')
                """
            ).fetchone()

        finally:
            con.close()

        paid_order_count = int(raw_row[0])
        paid_revenue = Decimal(str(raw_row[1]))

        average_paid_order_value = (
            paid_revenue / Decimal(paid_order_count)
            if paid_order_count > 0
            else None
        )

        rows = (
            {
                "paid_revenue_dkk": format(paid_revenue, ".2f"),
                "paid_order_count": paid_order_count,
                "average_paid_order_value_dkk": (
                    str(average_paid_order_value)
                    if average_paid_order_value is not None
                    else None
                ),
            },
        )

        return AnalyticalQueryResult(
            query_name="paid_order_summary",
            metric_definition=(
                "Total paid revenue, paid order count, and average paid order value. "
                "Only orders with status='paid' are included."
            ),
            rows=rows,
            contracts_used=governance.contracts_used,
policy_decisions=governance.policy_decisions,
            policy_id=self.policy.policy_id,
            policy_version=self.policy.version,
        )
    def query_revenue_by_period(self, include_non_paid: bool = False) -> AnalyticalQueryResult:
        """Return monthly DKK totals, defaulting strictly to approved paid orders (FR-007)."""
        governance = self._verify_governance(
            "revenue_by_period",
            [
                ("orders", "order_id"),
                ("orders", "order_timestamp"),
                ("orders", "amount_dkk"),
                ("orders", "status"),
            ],
        )

        where_clause = "" if include_non_paid else f"WHERE status = '{APPROVED_PAID_STATUS}'"
        group_cols = "period_month, status" if include_non_paid else "period_month"

        con = duckdb.connect(":memory:")
        try:
            raw_rows = con.execute(
                f"""
                SELECT
                    strftime(order_timestamp AT TIME ZONE 'UTC', '%Y-%m') AS period_month,
                    {"status" if include_non_paid else f"'{APPROVED_PAID_STATUS}' AS status"},
                    COUNT(*)::BIGINT AS order_count,
                    COALESCE(SUM(amount_dkk), 0)::DECIMAL(14, 2) AS total_amount_dkk,
                    {"(status = 'paid')" if include_non_paid else "TRUE"} AS is_approved_revenue
                FROM read_parquet('{self._orders_parquet()}')
                {where_clause}
                GROUP BY {group_cols}
                ORDER BY period_month ASC, status ASC
                """
            ).fetchall()
        finally:
            con.close()

        rows = tuple(
            {
                "period_month": str(row[0]),
                "status": str(row[1]),
                "order_count": int(row[2]),
                "total_amount_dkk": str(Decimal(str(row[3]))),
                "is_approved_revenue": bool(row[4]),
            }
            for row in raw_rows
        )

        definition = (
            "Monthly order counts and amount_dkk across all statuses (explicitly flagged by "
            "is_approved_revenue)."
            if include_non_paid
            else "Approved monthly paid revenue (SUM(amount_dkk) for orders where status='paid')."
        )

        return AnalyticalQueryResult(
            query_name="revenue_by_period",
            metric_definition=definition,
            rows=rows,
            contracts_used=governance.contracts_used,
policy_decisions=governance.policy_decisions,
            policy_id=self.policy.policy_id,
            policy_version=self.policy.version,
        )

    def query_revenue_by_country(self) -> AnalyticalQueryResult:
        """Return approved paid revenue and paid order count per customer country (FR-007)."""
        governance = self._verify_governance(
            "revenue_by_country",
            [
                ("orders", "order_id"),
                ("orders", "customer_id"),
                ("orders", "amount_dkk"),
                ("orders", "status"),
                ("customers", "customer_id"),
                ("customers", "country"),
            ],
        )

        con = duckdb.connect(":memory:")
        try:
            raw_rows = con.execute(
                f"""
                SELECT
                    c.country AS country,
                    COUNT(o.order_id)::BIGINT AS paid_order_count,
                    COALESCE(SUM(o.amount_dkk), 0)::DECIMAL(14, 2) AS paid_revenue_dkk
                FROM read_parquet('{self._orders_parquet()}') AS o
                INNER JOIN read_parquet('{self._customers_parquet()}') AS c
                    ON o.customer_id = c.customer_id
                WHERE o.status = '{APPROVED_PAID_STATUS}'
                GROUP BY c.country
                ORDER BY paid_revenue_dkk DESC, c.country ASC
                """
            ).fetchall()
        finally:
            con.close()

        rows = tuple(
            {
                "country": str(row[0]),
                "paid_order_count": int(row[1]),
                "paid_revenue_dkk": str(Decimal(str(row[2]))),
            }
            for row in raw_rows
        )

        return AnalyticalQueryResult(
            query_name="revenue_by_country",
            metric_definition=(
                "Approved paid revenue (SUM(amount_dkk) where status='paid') and paid order "
                "count grouped by customer country."
            ),
            rows=rows,
            contracts_used=governance.contracts_used,
policy_decisions=governance.policy_decisions,
            policy_id=self.policy.policy_id,
            policy_version=self.policy.version,
        )

    def query_revenue_by_country_and_period(self) -> AnalyticalQueryResult:
        """Return monthly approved paid revenue broken down by customer country (FR-007)."""
        governance = self._verify_governance(
            "revenue_by_country_and_period",
            [
                ("orders", "order_id"),
                ("orders", "customer_id"),
                ("orders", "order_timestamp"),
                ("orders", "amount_dkk"),
                ("orders", "status"),
                ("customers", "customer_id"),
                ("customers", "country"),
            ],
        )

        con = duckdb.connect(":memory:")
        try:
            raw_rows = con.execute(
                f"""
                SELECT
                    strftime(o.order_timestamp AT TIME ZONE 'UTC', '%Y-%m') AS period_month,
                    c.country AS country,
                    COUNT(o.order_id)::BIGINT AS paid_order_count,
                    COALESCE(SUM(o.amount_dkk), 0)::DECIMAL(14, 2) AS paid_revenue_dkk
                FROM read_parquet('{self._orders_parquet()}') AS o
                INNER JOIN read_parquet('{self._customers_parquet()}') AS c
                    ON o.customer_id = c.customer_id
                WHERE o.status = '{APPROVED_PAID_STATUS}'
                GROUP BY period_month, c.country
                ORDER BY period_month ASC, c.country ASC
                """
            ).fetchall()
        finally:
            con.close()

        rows = tuple(
            {
                "period_month": str(row[0]),
                "country": str(row[1]),
                "paid_order_count": int(row[2]),
                "paid_revenue_dkk": str(Decimal(str(row[3]))),
            }
            for row in raw_rows
        )

        return AnalyticalQueryResult(
            query_name="revenue_by_country_and_period",
            metric_definition=(
                "Approved monthly paid revenue (SUM(amount_dkk) where status='paid') grouped "
                "by UTC month (YYYY-MM) and customer country."
            ),
            rows=rows,
            contracts_used=governance.contracts_used,
policy_decisions=governance.policy_decisions,
            policy_id=self.policy.policy_id,
            policy_version=self.policy.version,
        )
