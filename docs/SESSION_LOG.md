# ContractGuard — Session Log

Last updated: 2026-12-15

## Current stage

**Stage 2: Data contracts and core backend foundations (in progress).**

## Completed

### 2026-12-09 — Environment inspection and specification

Verified the following on the development Mac:

- macOS 15.7.7.
- Apple Silicon architecture (`arm64`).
- Git 2.50.1.
- Docker 28.4.0.
- Docker Compose v2.39.4-desktop.1.
- Node.js v24.6.0.
- npm 11.6.3.
- Python 3.13.9 from Anaconda.
- uv 0.13.5.
- Ollama client 0.34.1.

Repository structure initialised on branch `main` at
`/Users/theo/Documents/Projects/programingProjects/contractguard`.

Drafted initial specification and requirements in `docs/REQUIREMENTS.md`
(`FR-001` through `FR-014` and `NFR-001` through `NFR-008`), narrowing the
first release dataset scope to `customers` and `orders` (excluding `products`).

### 2026-12-15 — ODCS v3.2.0 contracts and Python validation module

- Verified local official ODCS v3.2.0 JSON Schema at
  `contracts/schemas/odcs-json-schema-v3.2.0.json` (JSON Schema Draft 2019-09).
- Defined `contracts/customers.odcs.yaml` (`customer_id`, `country`, `email` with
  `classification: restricted` and `criticalDataElement: true`).
- Defined `contracts/orders.odcs.yaml` (`order_id`, `customer_id` with
  `foreignKey` relationship to `customers.customer_id`, `order_timestamp` in UTC
  ISO-8601 format, `amount_dkk >= 0`, and `status` enum).
- Initialised project-local `uv` Python environment (`pyproject.toml`, `uv.lock`,
  `.venv`) with `jsonschema==4.26.0`, `pyyaml==6.0.5`, `pytest==9.2.0`, and
  `ruff==0.17.7`.
- Implemented `backend/src/contractguard/contracts.py` (`FR-004`) to load and
  validate ODCS YAML contracts against the official schema and report structured
  validation issues.
- Added 6 deterministic tests in `tests/test_contracts.py` covering valid
  contracts, missing required fields, forbidden `from` in property-level
  relationships, invalid `logicalType`, malformed YAML, and missing files.
- Verified `uv run ruff check .` and `uv run pytest -v` (6 passed).

## Not yet completed

- Initial Git commit and GitHub remote setup.
- Synthetic data generation (`customers` and `orders`) (`FR-005`).
- Contract-driven record validation, rejection reporting, and Parquet storage
  (`FR-005`, `FR-006`).
- Approved analytical query service on DuckDB (`FR-007`).
- Backend agent access policy enforcement (`FR-008`).
- MCP tool server (`FR-009`) and PydanticAI + Ollama agent (`FR-010`, `FR-011`).
- FastAPI HTTP API (`FR-002`, `FR-003`, `FR-012`, `FR-013`, `FR-014`) and Docker
  Compose setup.
- Electron + React + TypeScript desktop application (`FR-001`).

## Immediate next action

1. Create the initial Git commit capturing the project documentation, ODCS
   v3.2.0 contracts, `uv` project setup, and verified contract validator.
2. Add `duckdb` and `pyarrow` (or DuckDB Parquet export) to `pyproject.toml`,
   verify installed versions, and implement synthetic data generation plus
   contract-enforced record ingestion and data-quality reporting (`FR-005` and
   `FR-006`).

## Working method

Work in small, verifiable steps.

For every command or code change:

1. Explain what it does.
2. Give the exact command or file path.
3. State the expected result.
4. Verify the result before continuing.

When an error occurs, stop and inspect it. Do not continue on top of a failed
step.
