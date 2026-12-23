# ContractGuard — Decision Log

This file records decisions that affect the project's scope or architecture.

Each decision includes its reason and implementation status.

A decision should be revisited when new technical evidence shows that it should change.

## D-001 — Build a local portfolio application

**Status:** Accepted and implemented

**Decision:** ContractGuard is a local application, not a publicly hosted commercial platform.

**Reason:** The objective is to demonstrate engineering competence through source code, tests, documentation, and a working demonstration. Paid hosting and external users are unnecessary.

## D-002 — Provide a desktop graphical interface

**Status:** Accepted and implemented

**Decision:** The project provides an Electron desktop application.

**Reason:** A graphical application makes the project easier to demonstrate and provides practical frontend and desktop application experience.

## D-003 — Use Electron, React, and TypeScript

**Status:** Implemented

**Decision:** Use Electron for the desktop runtime, React for the interface, and TypeScript for frontend application code.

**Reason:** This uses established web-development technologies and avoids requiring Rust for the first desktop implementation.

**Trade-off:** Electron bundles Chromium and has a larger application footprint than some alternatives. It is acceptable for this local portfolio project.

## D-004 — Run the backend in Docker

**Status:** Implemented

**Decision:** Docker Compose runs two backend services:

- FastAPI application.
- Separate MCP server.

The Electron desktop application and Ollama run directly on macOS.

**Reason:** This provides a reproducible backend environment while allowing the desktop application and local AI model to run as host applications.

The Docker API connects to Ollama through `host.docker.internal`.

## D-005 — Keep execution local

**Status:** Accepted and implemented

**Decision:** No cloud hosting or paid model API is required.

**Reason:** The project must be buildable and demonstrable without a hosting budget.

The desktop application, backend services, synthetic data, and AI model operate locally.

## D-006 — Use Python for backend and agent logic

**Status:** Implemented

**Decision:** Python implements the backend and AI agent.

**Reason:** Python supports the backend, data processing, analytics, and PydanticAI integration.

This also keeps the data and agent components in one language.

## D-007 — Use ODCS for data contracts

**Status:** Implemented

**Decision:** Use the Open Data Contract Standard for dataset contract files.

**Implemented version:** ODCS 3.2.0.

**Implementation:** The repository contains the official ODCS v3.2.0 JSON Schema.

The application validates both registered YAML contracts against that schema.

**Reason:** ODCS provides a recognised structure for describing data products, schemas, ownership, quality expectations, and AI-related context.

Contract definitions must continue to be checked against the official schema. Do not invent YAML field names or assume unsupported properties.

## D-008 — Keep agent permissions separate from dataset contracts

**Status:** Implemented

**Decision:** ODCS describes the dataset agreement. A separate application policy defines what an agent may do with that dataset.

**Implementation:** The analyst access policy is stored in `policies/agent-access-policy.yaml`.

**Reason:** Describing a dataset does not, by itself, enforce a particular agent's permissions for a particular task.

## D-009 — Use DuckDB and Parquet

**Status:** Implemented

**Decision:** Use Parquet for analytical data files and DuckDB to query them.

**Implementation:** The backend stores accepted records in Parquet files and queries them through DuckDB.

**Reason:** This provides a local analytical workflow without requiring a separate database server.

## D-010 — Use MCP for agent tools

**Status:** Implemented

**Decision:** Expose approved data operations through MCP tools.

**Implementation:** The project uses the MCP Python SDK and Streamable HTTP transport.

The server exposes four tools:

- `list_data_products`
- `get_data_contract`
- `get_data_quality_report`
- `run_approved_analytics`

**Reason:** This demonstrates structured agent-tool integration with explicit input and output contracts.

## D-011 — Backend-enforced permissions

**Status:** Implemented

**Decision:** Data access restrictions are enforced by backend code.

The language model is not trusted to enforce permissions.

**Reason:** Model instructions alone cannot provide reliable access control.

The backend checks permissions before executing approved analytical operations.

## D-012 — Do not execute arbitrary model-generated SQL

**Status:** Implemented

**Decision:** The agent requests approved analytical operations through structured MCP tools.

The backend validates the requested operation and its parameters before execution.

**Reason:** This makes allowed operations explicit and testable.

The backend rejects unsupported operations rather than accepting arbitrary SQL.

## D-013 — Use synthetic business data

**Status:** Implemented

**Decision:** The first release uses two synthetic e-commerce datasets:

- Customers.
- Orders.

A Products dataset is explicitly excluded from the first release.

**Reason:** Synthetic data provides understandable business relationships without requiring real customer information.

The dataset scope is deliberately limited to keep the first release achievable and testable.

## D-014 — Use one agent initially

**Status:** Implemented

**Decision:** ContractGuard implements one AI agent named ContractGuard AI Analyst.

**Reason:** A single reliable agent provides sufficient evidence for the project's initial scope.

The agent uses PydanticAI and the local Ollama model `qwen3:4b-instruct`.

## D-015 — Keep the initial application read-only

**Status:** Implemented

**Decision:** The agent can retrieve information and execute approved analytical queries. It cannot modify business records.

**Reason:** Read-only access is sufficient to demonstrate data contracts, agent tools, policies, and analytical queries.

It also avoids unnecessary write-operation complexity.

## D-016 — Use project-local Python dependencies

**Status:** Implemented

**Decision:** Use uv to manage the Python project and its virtual environment.

**Implementation:** The repository contains `pyproject.toml`, `uv.lock`, and the project-local `.venv` environment.

**Reason:** The project should not modify the global Anaconda Python environment or depend on packages installed for unrelated projects.

---

## Decision changes

No original architectural decision has been reversed.

The implementation statuses above were updated on 2026-12-23 to reflect the technologies and architecture actually implemented and verified.

Future changes must be recorded explicitly. Do not silently rewrite an earlier decision when implementation evidence changes it. Mark the earlier decision as superseded and record the replacement decision.
