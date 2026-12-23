# ContractGuard — Architecture

**Status: Implemented architecture.**

This document describes the implemented first-release architecture.

The application runs locally on macOS. Docker Compose manages its Python services.

## 1. System boundary

ContractGuard consists of three execution environments:

1. The Electron desktop application runs on the macOS host.
2. The FastAPI API and MCP server run in Docker containers.
3. Ollama runs directly on the macOS host.

The desktop communicates with FastAPI through a local HTTP connection.

The API communicates with the separate MCP container. The agent communicates with Ollama.

Persistent application data is stored in a named Docker volume.

No cloud hosting or paid model API is required.

## 2. Component diagram

```mermaid
flowchart TB
    User[User]

    subgraph Host["macOS host"]
        Desktop[Electron desktop application]
        Renderer[React and TypeScript]
        Main[Electron main process]
        Preload[Electron preload API]
        Ollama[Ollama local model]
    end

    subgraph Docker["Docker Compose"]
        API[FastAPI application]
        Agent[PydanticAI agent]
        MCP[MCP server]
        Contracts[Contract registry and validation]
        Ingestion[Data ingestion]
        Analytics[Approved analytics and policy enforcement]
        Parquet[Parquet datasets]
        DuckDB[DuckDB]
        Volume[Persistent data volume]
    end

    User --> Desktop
    Desktop --> Renderer
    Renderer --> Preload
    Preload --> Main
    Main -->|HTTP localhost:8000| API

    API --> Agent
    Agent --> Ollama
    Agent -->|MCP client| MCP

    MCP --> Contracts
    MCP --> Analytics
    MCP -->|Quality reports| Volume

    API --> Ingestion
    Ingestion --> Contracts
    Ingestion --> Parquet
    Parquet --> Volume

    Analytics --> DuckDB
    DuckDB --> Volume
```

The diagram shows logical responsibilities and communication paths.

The API and MCP server use separate Docker containers.

The PydanticAI agent runs inside the API service.

Ollama runs outside Docker on the macOS host.

## 3. Desktop application

**Technologies:** Electron, React, TypeScript, and CSS.

The desktop application has six navigation sections:

1. Dashboard.
2. Data contracts.
3. Data quality.
4. Analytics.
5. AI assistant.
6. Settings.

The React renderer displays the application interface.

The Electron main process handles backend HTTP requests through IPC handlers.

The preload script exposes a typed application API through Electron's context bridge.

The renderer calls the exposed API through `window.api`.

The renderer does not directly make backend HTTP requests.

The Dashboard checks backend and local model availability.

The Settings section provides manual availability checks and readable errors.

The AI assistant displays answers and structured agent activity.

## 4. Python backend

The Python backend is implemented in `backend/src/contractguard/`.

| Module              | Responsibility                                                     |
| ------------------- | ------------------------------------------------------------------ |
| `api.py`            | FastAPI application and HTTP endpoints.                            |
| `agent.py`          | PydanticAI agent configuration and MCP tool integration.           |
| `agent_activity.py` | Converts agent messages into structured activity records.          |
| `agent_cli.py`      | Command-line interface for the agent.                              |
| `analytics.py`      | Approved analytical operations and backend policy enforcement.     |
| `contracts.py`      | Contract loading, ODCS validation, and contract metadata.          |
| `ingestion.py`      | Synthetic data generation, record validation, and Parquet writing. |
| `mcp_server.py`     | MCP server and its four registered tools.                          |

The API coordinates application services.

The backend owns data access, request validation, and permission enforcement.

The desktop interface does not independently enforce data-access permissions.

## 5. Contract processing

Contract documents are stored under `contracts/`.

The first release contains two contracts:

- `contracts/customers.odcs.yaml`
- `contracts/orders.odcs.yaml`

Both use ODCS version 3.2.0.

The official local JSON Schema is stored at:

`contracts/schemas/odcs-json-schema-v3.2.0.json`

The `contracts.py` module loads and validates the contract documents.

The `/contracts` API endpoint returns registered contract information.

The returned information includes descriptions, versions, fields, and validation status.

The desktop displays this information in its Data contracts section.

Contract-document validation and incoming-record validation are separate operations.

Validating a contract document does not automatically validate every incoming record.

## 6. Data generation, ingestion, and quality

The `ingestion.py` module generates synthetic Customers and Orders records.

The ingestion process applies the corresponding contract requirements.

Accepted records are written to Parquet files.

Rejected records are reported with their validation failures.

Quality reports record examined, accepted, and rejected record counts.

The generated datasets and runtime reports are stored under `/app/data/` inside Docker.

The Docker volume preserves data when containers are stopped or recreated.

Previously verified synthetic ingestion results:

| Dataset   | Examined | Accepted | Rejected |
| --------- | -------: | -------: | -------: |
| Customers |       24 |       24 |        0 |
| Orders    |      120 |      120 |        0 |

## 7. Data storage and query execution

Parquet provides persistent analytical dataset storage.

DuckDB reads and queries the Parquet datasets.

DuckDB is embedded in the backend process. It does not require a separate database container.

The `analytics.py` module exposes approved analytical operations.

The agent cannot directly access DuckDB or Parquet files.

The approved analytical operations are:

- `orders_by_status`
- `paid_order_summary`
- `revenue_by_period`
- `revenue_by_country`
- `revenue_by_country_and_period`

The backend validates the requested operation and its parameters.

Unsupported operations are rejected.

Arbitrary model-generated SQL is not accepted.

## 8. Backend policy enforcement

Agent permissions are defined separately from data contracts.

The policy document is:

`policies/agent-access-policy.yaml`

The analyst policy defines permitted analytical operations and column access.

It prohibits access to customer email addresses.

It also prohibits unrestricted SQL execution.

The backend checks permissions before executing analytical operations.

Policy decisions include whether access was allowed and the reason.

The response includes the policy identifier and version.

A model instruction cannot override a backend permission denial.

## 9. Agent access flow

The implemented request flow is:

1. The user submits a question through the desktop.
2. Electron sends the request to the FastAPI backend.
3. The API invokes the PydanticAI analyst agent.
4. The agent determines which available MCP tool is required.
5. The agent requests the tool through the MCP client.
6. The MCP server validates and processes the tool request.
7. The analytics service checks the applicable access policy.
8. Approved analytics execute through DuckDB.
9. The backend returns structured results and governance evidence.
10. The agent prepares its answer from the returned information.
11. The API returns the answer and activity records.
12. The desktop displays the answer and supporting evidence.

The backend remains authoritative for access decisions.

The agent cannot grant itself additional permissions.

## 10. MCP integration

The MCP server runs as a separate Docker Compose service.

It uses the Streamable HTTP transport.

The server exposes four tools:

| Tool                      | Responsibility                             |
| ------------------------- | ------------------------------------------ |
| `list_data_products`      | Lists registered data products.            |
| `get_data_contract`       | Retrieves a registered data contract.      |
| `get_data_quality_report` | Retrieves dataset quality information.     |
| `run_approved_analytics`  | Executes an approved analytical operation. |

The API connects to the MCP service through:

`http://mcp:8001/mcp`

The host can reach the MCP service through:

`http://127.0.0.1:8001/mcp`

The API service waits for the MCP health check before starting its dependent operations.

The MCP tools do not expose unrestricted database execution.

## 11. Local AI model

Ollama runs directly on the macOS host.

The configured model is:

`qwen3:4b-instruct`

The native Ollama OpenAI-compatible endpoint is:

`http://localhost:11434/v1`

The API container reaches Ollama through:

`http://host.docker.internal:11434/v1`

The model availability check uses Ollama's local model-list endpoint:

`http://127.0.0.1:11434/api/tags`

The Settings section checks whether Ollama responds and the required model is installed.

No external paid model API is required.

## 12. Container boundary

Docker Compose manages two services:

**API service**

- Builds from the root `Dockerfile`.
- Runs the FastAPI application through Uvicorn.
- Listens on container port 8000.
- Exposes `127.0.0.1:8000` on the host.

**MCP service**

- Uses the same backend Docker image.
- Runs `contractguard.mcp_server`.
- Listens on container port 8001.
- Exposes `127.0.0.1:8001` on the host.

Both services share the named `contractguard-data` volume.

The volume is mounted at `/app/data`.

The API service uses Docker's `mcp` service hostname to reach the MCP server.

The API uses `host.docker.internal` to reach Ollama.

The Electron application runs outside Docker.

## 13. Application interfaces and evidence

The FastAPI application exposes the backend operations used by the desktop.

These include:

- Backend health.
- Contract catalog.
- Synthetic data ingestion.
- Data quality reports.
- Approved analytics.
- AI agent questions.

The desktop exposes the following functionality:

- Backend and model availability.
- Contract descriptions and field definitions.
- Dataset quality reports.
- Approved analytics.
- AI agent conversations.
- Agent activity and governance evidence.

Agent activity records include tool names, arguments, outcomes, and returned results.

Successful analytical operations also expose contract references and policy decisions.

The interface does not present denied or failed tool calls as successful operations.

## 14. Data and security boundaries

ContractGuard uses synthetic business data only.

The initial release contains Customers and Orders datasets.

The system enforces these boundaries:

- The model receives data through approved MCP tools.
- Backend services validate tool inputs.
- Backend policies govern permitted data access.
- Customer email addresses are restricted.
- Arbitrary SQL execution is not available.
- Analytical operations return structured results.
- Sensitive exception details are not exposed in agent activity.
- Docker services bind to host loopback addresses.
- Ollama runs locally on the host.

These controls demonstrate local, backend-enforced data access governance.

They do not constitute a complete production security implementation.

## 15. Architectural decisions implemented

The following decisions have been implemented:

1. Local desktop application rather than a hosted service.
2. Electron, React, and TypeScript for the desktop.
3. Docker Compose for the backend services.
4. Python and FastAPI for backend operations.
5. ODCS 3.2.0 for data contracts.
6. Separate YAML policy definitions for agent permissions.
7. Parquet and DuckDB for analytical storage and execution.
8. MCP for structured agent tools.
9. Backend-enforced access restrictions.
10. No arbitrary model-generated SQL.
11. Synthetic Customers and Orders datasets.
12. One local AI analyst agent.
13. Read-only analytical operations.
14. Project-local Python dependency management using `uv`.

The main architectural questions have been resolved through implementation and testing.

Remaining first-release work concerns documentation, final acceptance verification, and publishing the final changes. See `docs/REQUIREMENTS.md` and `docs/SESSION_LOG.md`.
