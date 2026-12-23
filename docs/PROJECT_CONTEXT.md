# ContractGuard — Project Context

Last updated: 2026-12-23

## 1. Project identity

**Name:** ContractGuard

**Description:** A local desktop application demonstrating contract-governed data access by AI agents.

**Portfolio objective:** Demonstrate practical software engineering through a working, tested, and documented application.

The application combines data contracts, data engineering, backend-enforced access policies, AI agent integration, and desktop application development.

ContractGuard is a local portfolio project. It is not a commercial platform or hosted service.

## 2. Why this project exists

The project demonstrates several areas of software engineering:

- Data contracts and data quality.
- Synthetic data generation and ingestion.
- Analytical storage and querying.
- AI agents and structured tool integration.
- Backend-enforced access permissions.
- API design and software architecture.
- Desktop application development.
- Containerisation.
- Automated testing and technical documentation.

The central engineering objective is to demonstrate that an AI agent can retrieve useful business information through explicitly defined interfaces.

The backend independently validates requests and enforces data-access permissions.

The desktop application makes the agent's operations, returned data, and policy decisions inspectable.

## 3. Implemented application

ContractGuard is a local-first desktop application.

The application runs in its own Electron window on macOS.

The implemented desktop technologies are:

- Electron for the desktop runtime.
- React for the user interface.
- TypeScript for frontend application code.
- CSS for styling.

Electron uses Chromium to display the interface.

The Python backend runs in Docker containers managed by Docker Compose.

The desktop application runs directly on the host computer.

The AI model runs locally through Ollama.

The desktop communicates with the backend through Electron's preload API and main-process IPC handlers.

## 4. Core business scenario

The application uses synthetic e-commerce data.

The first release contains exactly two datasets:

- Orders.
- Customers.

A Products dataset is explicitly excluded from the first release.

All records are generated for this project. Real personal or customer data must not be used.

The application provides a local AI assistant named **ContractGuard AI Analyst**.

The agent answers questions using approved analytical operations and structured MCP tools.

A verified question is:

"What is the total paid revenue and the number of paid orders?"

The agent retrieves the approved `paid_order_summary` operation.

The backend validates the operation and enforces the analyst access policy.

The verified response is:

- Paid revenue: 135,762.12 DKK.
- Paid orders: 69.

The application exposes the supporting analytics result, Orders contract version, policy identifier, policy version, and individual policy decisions.

Users can inspect the contracts, data quality reports, analytics, agent activity, and local service availability through the desktop interface.

## 5. Three separate kinds of contract

These concepts must remain distinct.

### 5.1 Data contract

A data contract describes a dataset and the agreement surrounding its use.

It can describe:

- Dataset identity and purpose.
- Dataset owner and support information.
- Schema objects and fields.
- Field types and descriptions.
- Business meanings and synonyms.
- Data-quality expectations.
- Freshness expectations.
- Version information.
- Relevant AI usage context.

The project will use the Open Data Contract Standard (ODCS).

The intended initial standard version is ODCS 3.2.0. Its exact schema and
supported fields must be checked against the official specification before
writing contract files.

Official documentation:
https://bitol-io.github.io/open-data-contract-standard/v3.2.0/home/

Official GitHub project:
https://github.com/bitol-io/open-data-contract-standard

### 5.2 Agent access policy

An agent access policy defines what a particular agent is allowed to do.

It is separate from the ODCS dataset description.

It should specify:

- The agent identity or role.
- The permitted purpose.
- The datasets it may access.
- The fields it may access.
- The approved metrics and dimensions.
- The permitted filters and operations.
- Prohibited operations.
- Any additional restrictions.

The backend enforces this policy. The AI model cannot grant itself access.

The initial analyst agent should have read-only access.

### 5.3 Tool contract

A tool contract defines the structured inputs and outputs of an operation
available to the agent.

The application uses the Model Context Protocol (MCP) to expose approved tools.

The MCP Python SDK implements the server and client integration.

The server uses the Streamable HTTP transport.

The implemented tools are:

- `list_data_products`
- `get_data_contract`
- `get_data_quality_report`
- `run_approved_analytics`

The PydanticAI agent connects to the MCP server through an MCP toolset.

Backend services validate requests and enforce access permissions before
executing approved analytical operations.

Official MCP documentation:
https://modelcontextprotocol.io/specification/

## 6. Implemented architecture

### Desktop application

**Technologies:** Electron, React, TypeScript, and CSS.

The desktop application has six navigation sections:

1. Dashboard.
2. Data contracts.
3. Data quality.
4. Analytics.
5. AI assistant.
6. Settings.

Responsibilities:

- Display backend and local AI model availability.
- Display registered datasets and their contracts.
- Display contract descriptions, versions, and field definitions.
- Display data-quality reports.
- Display approved analytical results.
- Allow users to interact with ContractGuard AI Analyst.
- Display agent activity and policy decisions.

Electron handles backend HTTP requests through its main process.

The preload script exposes a typed application API through Electron IPC.

The React renderer uses this API to communicate with the backend.

### Python backend

**Technologies:** Python, FastAPI, PydanticAI, and DuckDB.

The backend is implemented in `backend/src/contractguard/`.

| Module              | Responsibility                                                     |
| ------------------- | ------------------------------------------------------------------ |
| `api.py`            | FastAPI application and HTTP endpoints.                            |
| `agent.py`          | PydanticAI agent configuration and MCP integration.                |
| `agent_activity.py` | Structured records of agent tool calls and results.                |
| `agent_cli.py`      | Command-line agent interaction.                                    |
| `analytics.py`      | Approved analytical operations and access-policy enforcement.      |
| `contracts.py`      | ODCS contract loading, validation, and metadata.                   |
| `ingestion.py`      | Synthetic data generation, record validation, and Parquet writing. |
| `mcp_server.py`     | MCP server and its four registered tools.                          |

### Contract definitions

ODCS documents are stored as YAML files.

The registered contracts are:

- `contracts/customers.odcs.yaml`
- `contracts/orders.odcs.yaml`

The application uses ODCS v3.2.0 and its official JSON Schema.

The backend validates the contract documents and exposes their metadata through the API.

The desktop displays contract identity, descriptions, versions, fields, and validation status.

Contract-document validation and incoming-record validation are separate operations.

### Data storage

Accepted synthetic records are stored in Parquet files.

DuckDB queries the Parquet datasets.

The generated datasets and runtime reports are stored in the persistent Docker volume `contractguard-data`.

### Policy enforcement

The analyst access policy is stored in:

`policies/agent-access-policy.yaml`

The backend enforces permissions independently of the AI model.

The policy restricts approved analytical operations and column access.

Customer email addresses and arbitrary SQL execution are prohibited.

Policy decisions include their outcome, reason, identifier, and version.

### MCP tools

The MCP server exposes four tools:

- `list_data_products`
- `get_data_contract`
- `get_data_quality_report`
- `run_approved_analytics`

The server runs in a separate Docker container.

It uses the Streamable HTTP transport.

The API connects to the MCP server through the internal Docker address:

`http://mcp:8001/mcp`

### AI agent

The project implements one agent named ContractGuard AI Analyst.

The agent uses PydanticAI and the local Ollama model:

`qwen3:4b-instruct`

The agent retrieves information through approved MCP tools.

It does not directly access DuckDB or Parquet files.

The backend validates requests and enforces access permissions before executing analytical operations.

The agent prepares answers using the structured results returned by those tools.

## 7. Query safety and business semantics

The AI agent does not generate and execute arbitrary SQL.

Instead, it requests one of the explicitly approved analytical operations.

The backend accepts these five query names:

- `orders_by_status`
- `paid_order_summary`
- `revenue_by_period`
- `revenue_by_country`
- `revenue_by_country_and_period`

The backend validates the requested operation and its parameters.

Unknown operations are rejected.

The analyst policy determines which operations and columns are permitted.

The backend performs the permission checks before executing analytical queries.

Business metrics have explicit definitions.

The `paid_order_summary` operation returns:

- Total paid revenue.
- Number of paid orders.
- Average paid order value.

Only orders with `status='paid'` contribute to this result.

All monetary amounts use Danish kroner (DKK).

The AI agent cannot request arbitrary SQL or invent additional approved query names.

## 8. Data quality

The ingestion pipeline validates synthetic records against the applicable
data contracts.

Implemented validation includes:

- Required-field validation.
- Unique identifier validation where required.
- Numeric minimum-value validation.
- Allowed-value validation for enumerated fields.
- Timestamp and timezone validation.
- Foreign-key relationship validation.
- Detection and reporting of invalid records.

The Orders contract requires non-negative `amount_dkk` values.

Order timestamps use UTC.

Order status values are restricted to the contract's approved enumeration.

The Customers and Orders contracts define the fields and relationships
used during ingestion.

The ingestion pipeline reports:

- Records examined.
- Records accepted.
- Records rejected.
- Validation failures and rejection reasons.

Accepted records are written to Parquet files.

Quality reports are available through the backend API and desktop interface.

Rejected records are reported rather than silently accepted.

## 9. Evidence and traceability

The application exposes supporting evidence for agent operations.

Agent activity records include:

- Tool name.
- Structured tool arguments.
- Execution outcome.
- Returned result details.

Successful analytical operations expose:

- Approved query name.
- Metric definition.
- Returned aggregate results.
- Dataset and contract identifier.
- Contract version.
- Policy identifier.
- Policy version.
- Individual policy decisions and explanations.

The AI assistant displays this information alongside the agent's answer.

Denied, failed, and successful tool calls have distinct outcomes.

The activity interface does not present denied or failed operations as successful.

Sensitive customer email addresses are not exposed through approved analytics.

These records allow users to inspect which operation produced an answer
and which backend permissions were applied.

## 10. Implemented interface sections

The Electron desktop application contains six navigation sections.

### Dashboard

Displays:

- Number of registered data contracts.
- Backend API connection status.
- Local AI model availability.
- Registered Orders and Customers contracts.
- Application component implementation status.
- Backend integration status.

The Dashboard checks backend health and local Ollama model availability.

### Data contracts

Displays:

- Registered data products.
- Contract identifiers and versions.
- Contract validation status.
- Contract descriptions.
- Field names and logical types.
- Physical types and field requirements.
- Field descriptions and additional constraints.
- Relationships and allowed values where applicable.

The first release supports inspection only. Contract editing is not required.

### Data quality

Displays dataset quality reports.

The reports include:

- Dataset name.
- Contract identifier and version.
- Records examined.
- Records accepted.
- Records rejected.
- Acceptance and rejection percentages.
- Parquet availability.

### Analytics

Displays the approved analytical results provided by the backend.

The first release includes the paid-order summary interface.

Analytical results are governed by backend-approved operations.

### AI assistant

Provides an interface for asking questions of ContractGuard AI Analyst.

Displays:

- User questions.
- Agent responses.
- Tool names and execution outcomes.
- Structured tool arguments.
- Returned analytical results.
- Contract references.
- Policy decisions.
- Policy identifiers and versions.

Agent activity is displayed within this section. It is not a separate navigation section.

### Settings

Displays local service and model availability.

The page checks:

- ContractGuard backend API availability.
- Ollama availability.
- Installation of `qwen3:4b-instruct`.

Users can request another availability check.

Unavailable services produce readable error messages.

Secrets and API credentials are not displayed.

## 11. Project constraints and exclusions

ContractGuard is a local portfolio application developed by one developer.

The first release is designed to run locally without paid cloud services.

The implemented scope is deliberately limited.

### Included

- One local desktop application.
- One FastAPI backend.
- One separate MCP server.
- One local AI analyst agent.
- Two synthetic datasets: Customers and Orders.
- ODCS data contracts.
- Contract-driven data ingestion and validation.
- Parquet storage and DuckDB analytics.
- Backend-enforced access policies.
- Read-only analytical operations.
- Local Ollama model execution.
- Automated backend and agent tests.

### Excluded

- Public hosting or cloud deployment.
- Subscription systems and billing.
- Multi-user account management.
- Real customer or personal data.
- A Products dataset.
- Arbitrary SQL execution by the AI model.
- Modifying business records through the agent.
- Multiple cooperating AI agents.
- Production-scale infrastructure.

The Docker Compose configuration runs the API and MCP services.

The Electron desktop application and Ollama run on the host computer.

The API and MCP services bind to local loopback addresses on the host by default.

## 12. Implemented engineering evidence

The repository contains inspectable evidence of the following engineering work.

### Architecture and separation of responsibilities

- Electron main process, preload, and React renderer separation.
- FastAPI application and dedicated backend modules.
- Separate MCP server process.
- Separate data contracts and agent access policies.
- Embedded DuckDB analytics over Parquet files.

### Data contracts and validation

- ODCS v3.2.0 contract documents.
- Official local ODCS JSON Schema.
- Contract loading and validation.
- Field definitions, descriptions, constraints, and relationships.
- Automated contract validation tests.

### Data ingestion and quality

- Synthetic Customers and Orders generation.
- Contract-driven record validation.
- Accepted Parquet storage.
- Rejected-record reporting.
- Dataset quality reports.
- Automated ingestion and validation tests.

### Backend governance

- Explicit analyst access policy.
- Approved analytical operation registry.
- Backend permission checks.
- Prohibited customer email access.
- Rejection of arbitrary SQL.
- Policy decisions and explanations.
- Automated permission enforcement tests.

### AI agent and MCP integration

- Four structured MCP tools.
- PydanticAI agent implementation.
- Local Ollama integration.
- Agent tool-call and result inspection.
- Tests for successful, denied, and failed tool interactions.
- Supporting contract and policy evidence.

### Desktop application

- Six implemented navigation sections.
- Contract inspection and validation results.
- Data quality reporting.
- Approved analytics presentation.
- AI assistant with inspectable agent activity.
- Backend and model availability checks.
- Electron production build configuration.

### Automated verification

The repository contains:

- Python tests using pytest.
- Python code-quality checks using Ruff.
- Desktop linting using ESLint.
- TypeScript compilation checks.
- Electron production builds.
- Docker health checks.

The latest complete Python test run recorded during development passed all 37 tests.

### Technical documentation

The repository documents:

- Project requirements.
- Implemented architecture.
- Technical decisions.
- Project context.
- Development history.
- Installation and startup instructions.
- Testing instructions.
- Known limitations.

The README describes implemented functionality and identifies the first-release exclusions.

## 13. Development rules

Work in small, verifiable steps.

Before changing an existing file, inspect its current contents.

Use exact package APIs and check their current documentation before relying on
them.

Do not invent configuration keys, package APIs, schema fields, or command-line
options.

Use deterministic automated tests for validation and access-control logic.

AI model behaviour should have separate evaluation tests. Core permission
enforcement must not depend on the model passing an evaluation.

At the end of each substantial work session, update:

- `docs/SESSION_LOG.md`
- `docs/DECISIONS.md` when decisions change
- This context file when project scope or architecture changes
- `START_NEW_CHAT_PROMPT.md` when instructions materially change

## 14. Current environment

The development environment is macOS on Apple Silicon.

The following versions were recorded during initial environment verification on 2026-12-09:

| Tool           | Recorded version  |
| -------------- | ----------------- |
| macOS          | 15.7.7            |
| Architecture   | arm64             |
| Git            | 2.50.1            |
| Docker         | 28.4.0            |
| Docker Compose | v2.39.4-desktop.1 |
| Node.js        | v24.6.0           |
| npm            | 11.6.3            |
| Python         | 3.13.9            |
| uv             | 0.13.5            |
| Ollama client  | 0.34.1            |

These are recorded development environment versions. They are not claims about the latest available releases.

### Python environment

Python dependencies are managed through `uv`.

The repository contains:

- `pyproject.toml`
- `uv.lock`
- `.venv/`

Install the locked dependencies using:

```bash
uv sync --locked --all-groups
```

Run project Python commands through the local environment or `uv run`.

Do not install project dependencies into the global Anaconda environment.

### Desktop environment

The desktop application uses npm.

The repository contains `desktop/package.json` and `desktop/package-lock.json`.

Install desktop dependencies using:

```bash
cd desktop
npm ci
```

### Docker environment

Docker Desktop provides the local Docker Engine and Docker Compose.

The backend API and MCP server run as separate Docker Compose services.

Ollama runs directly on macOS and must be available when using the live AI agent.

### Local AI model

The configured Ollama model is:

`qwen3:4b-instruct`

The required model was confirmed installed on 2026-12-22.

The Ollama model availability check is integrated into the Dashboard and Settings sections.

## 15. Repository location and current state

Repository path:

`/Users/theo/Documents/Projects/programingProjects/contractguard`

Git repository:

`https://github.com/TheoSoft-0/contractguard.git`

Primary branch:

`main`

The repository has an `origin` remote configured for fetching and pushing.

The latest published commit verified during this development session is:

`1f8e9e5` — `feat: display contract field definitions in desktop`

That commit includes the contract metadata and desktop field-definition interface.

Subsequent application and documentation changes are being prepared for a separate commit.

### Current implementation

The first-release application functionality has been implemented.

The desktop application contains six navigation sections:

1. Dashboard.
2. Data contracts.
3. Data quality.
4. Analytics.
5. AI assistant.
6. Settings.

The backend and MCP services run through Docker Compose.

Ollama runs locally on the host.

Both ODCS contracts have passed validation.

The complete automated test suite most recently passed:

```text
37 passed in 16.50s
```

Desktop linting, TypeScript checks, and production builds have also passed after the recent application changes.

### Remaining project work

The remaining work is:

1. Complete documentation review.
2. Verify the requirements against the original Definition of Done.
3. Run final backend, desktop, and Docker acceptance checks.
4. Commit and push the verified changes to GitHub.

See `docs/SESSION_LOG.md` for the development history and remaining actions.
