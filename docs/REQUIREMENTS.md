# ContractGuard — Functional Requirements

Version: 1.0
Status: Initial proposed requirements
Date: 2026-12-09

## 1. Purpose

This document defines the first release of ContractGuard.

It describes the application functionality, acceptance criteria, and
constraints.

A feature is not considered complete merely because its code exists.
Its acceptance criteria must also be satisfied.

## 2. Initial application scope

ContractGuard is a local desktop application for contract-governed
access to synthetic business data by an AI agent.

The first release includes:

- A desktop application using Electron, React, and TypeScript.
- A Python backend using FastAPI.
- Docker Compose for running the backend.
- Data contracts using ODCS.
- Synthetic e-commerce data.
- Data validation and ingestion.
- Parquet storage and DuckDB queries.
- Agent-specific data-access policies.
- An MCP server exposing approved operations.
- A local AI agent using PydanticAI and Ollama.
- Tests and inspectable activity records.

The first release is intended for macOS on Apple Silicon.

## 3. Initial business datasets

The first release contains two data products.

### 3.1 Orders

The orders dataset is expected to contain:

- order_id
- customer_id
- order_timestamp
- amount_dkk
- status

The fields must have explicitly documented types and meanings.

The order identifier must be unique and required.

The customer identifier must be required and reference an existing customer.

The amount must be non-negative.

The status must use an explicitly defined set of allowed values.

The timestamp must use an explicitly defined timezone convention.

### 3.2 Customers

The customers dataset is expected to contain:

- customer_id
- country
- email

The customer identifier must be unique and required.

Country must be available as an approved analytical dimension.

Email must be classified as sensitive personal information and denied
to the initial analyst agent.

### 3.3 Business metric definitions

The first release must define these metrics:

- paid_revenue_dkk: Sum of amount_dkk for orders whose status is paid.
- paid_order_count: Number of orders whose status is paid.
- average_paid_order_value_dkk: paid_revenue_dkk divided by paid_order_count.

The application must define how empty results are represented.

The application must not combine currencies.

The initial dataset uses DKK only.

## 4. Functional requirements

### FR-001 — Desktop application startup

The user must be able to launch ContractGuard in a desktop window.

Acceptance criteria:

- The application opens without requiring the user to open a browser.
- The interface displays its application name.
- The interface displays whether the backend is reachable.
- Backend connection failures produce a readable error.
- The application must not claim that backend services are ready when they
  are unavailable.

### FR-002 — Backend health

The backend must expose a health endpoint.

Acceptance criteria:

- A successful health request returns a structured response.
- The desktop interface can display the backend status.
- A backend that is unavailable is displayed as unavailable.
- The health response must not expose secrets.

### FR-003 — Data product discovery

The application must list registered data products.

Acceptance criteria:

- The orders data product can be displayed.
- The customers data product can be displayed.
- Each product has an identifiable name and description.
- Missing or invalid contracts are reported.

### FR-004 — Data contract validation

The backend must validate contract documents against the official ODCS schema.

Acceptance criteria:

- A valid contract passes schema validation.
- An invalid contract fails schema validation.
- Validation errors identify the affected document and problem.
- The interface can display validation results.
- The application identifies the contract version being validated.

The exact schema file and validation implementation must be verified
against the official ODCS version selected for the project.

### FR-005 — Synthetic data generation and ingestion

The application must support generation and ingestion of synthetic data.

Acceptance criteria:

- Valid synthetic orders and customers can be generated.
- The ingestion process checks records before accepting them.
- Invalid records are rejected with identifiable reasons.
- Duplicate identifiers are detected.
- Missing required values are detected.
- Invalid references between orders and customers are detected.
- Accepted records are stored in Parquet files.
- Rejected records are reported.
- The ingestion process does not silently discard rejected records.

The initial implementation uses generated data. External data import is not
required for the first release.

### FR-006 — Data quality reporting

The application must make ingestion and data-quality results inspectable.

Acceptance criteria:

- The report shows the number of records examined.
- The report shows the number of accepted records.
- The report shows the number of rejected records.
- Rejected records have identifiable failure reasons.
- The report identifies the dataset concerned.

### FR-007 — Approved analytical queries

The backend must support a limited set of approved analytical queries.

Initial approved metrics:

- paid_revenue_dkk
- paid_order_count
- average_paid_order_value_dkk

Initial approved dimensions:

- country
- month

Acceptance criteria:

- An approved metric and dimension combination produces a result.
- Unknown metric identifiers are rejected.
- Unknown dimension identifiers are rejected.
- Unsupported filters are rejected.
- Query parameters are validated.
- Result size is limited.
- The model cannot execute arbitrary SQL.

### FR-008 — Agent access policies

The backend must enforce an explicit policy for the analyst agent.

Acceptance criteria:

- The analyst agent can access approved analytical metrics.
- The analyst agent can group approved metrics by country and month.
- The analyst agent cannot retrieve customer email addresses.
- A prohibited request is rejected by backend code.
- The rejection identifies the applicable policy restriction.
- Changing the model's natural-language instructions cannot override
  the backend policy.

### FR-009 — MCP tool interface

The application must expose approved data operations through MCP tools.

Initial planned tools:

- List available data products.
- Retrieve a data contract.
- Retrieve a data-quality report.
- Execute an approved analytical query.

Acceptance criteria:

- Each tool has an explicit input schema.
- Tool inputs are validated.
- Tool outputs have a defined structure.
- Invalid requests produce structured errors.
- Tool execution passes through backend permission checks.
- Tools do not expose unrestricted SQL execution.

The exact MCP SDK version and transport must be verified before implementation.

### FR-010 — AI agent interaction

The user must be able to ask the local agent questions through the desktop UI.

Acceptance criteria:

- The agent can interpret a supported business question.
- The agent uses approved MCP tools to retrieve information.
- The agent does not directly access DuckDB or Parquet files.
- The agent can answer questions about approved metrics.
- The agent explains when a request is not permitted.
- The agent does not invent numerical results when tools fail.
- The interface displays errors when the local model is unavailable.

### FR-011 — Answer evidence

An answer must expose relevant supporting information.

Acceptance criteria:

- The answer identifies the data product used.
- The answer identifies the contract version.
- The answer identifies the requested metric and dimensions.
- The answer includes relevant data-quality information.
- The answer provides the result returned by the backend.
- Failed or rejected queries are not presented as successful results.

### FR-012 — Agent activity

The application must display inspectable agent activity.

Acceptance criteria:

- Tool calls can be inspected.
- Tool names are displayed.
- Relevant structured inputs are displayed.
- Policy decisions are displayed.
- Tool errors are displayed.
- Sensitive values are not exposed in activity records.

### FR-013 — Contract and dataset interface

The desktop interface must display contract and dataset information.

Acceptance criteria:

- The user can select a registered dataset.
- The user can inspect its description.
- The user can inspect its fields and meanings.
- The user can inspect its contract version.
- The user can inspect contract validation results.
- The initial interface does not need to edit contracts.

### FR-014 — Application settings

The interface must display relevant local application configuration.

Acceptance criteria:

- The configured model is identifiable.
- Model availability can be checked.
- Backend availability can be checked.
- Missing configuration produces a readable error.
- Secrets are not displayed or logged.

## 5. Non-functional requirements

### NFR-001 — Local execution

The application must run locally without paid hosting or paid model APIs.

### NFR-002 — Desktop interaction

The normal user workflow must not require opening a browser.

The desktop interface must adapt to different application window sizes.

### NFR-003 — Containerisation

The Python backend and required backend services must be runnable using
Docker Compose.

The Electron application runs on macOS outside Docker.

### NFR-004 — Permission enforcement

Permission checks must be implemented in deterministic backend code.

The language model must not be responsible for enforcing data permissions.

### NFR-005 — Testability

Core validation, ingestion, query, and permission behaviour must be testable
without relying on unpredictable AI model responses.

### NFR-006 — Maintainability

Code must have clear module responsibilities, meaningful names, readable error
messages, and automated checks.

### NFR-007 — Data safety

Only synthetic data is used.

Secrets and local generated application data must not be committed to Git.

### NFR-008 — Reproducible setup

The repository must document how to install dependencies, configure the
application, start services, run tests, and launch the desktop application.

## 6. Explicit exclusions

The first release does not include:

- Public cloud hosting.
- Multiple application users or user accounts.
- Subscription or billing functionality.
- Real customer data.
- Business record modification.
- Arbitrary SQL execution by the model.
- Multiple cooperating AI agents.
- A graphical data-contract editor.
- A products dataset.
- A production deployment pipeline.

These features can be considered later. They are not required for the initial
portfolio demonstration.

## 7. Definition of done

The first release is complete when:

1. The desktop application opens successfully.
2. The backend runs using Docker Compose.
3. Contract documents are validated.
4. Synthetic data is ingested and quality results are visible.
5. Accepted data can be queried through approved operations.
6. Backend policies reject prohibited requests.
7. The agent uses approved MCP tools.
8. The agent can answer supported questions using returned data.
9. Answers expose supporting evidence.
10. The interface displays relevant application and agent activity.
11. Automated tests verify the core behaviour.
12. Documentation explains setup, architecture, tests, and limitations.

A planned feature is not considered complete until its acceptance criteria
have been tested.
