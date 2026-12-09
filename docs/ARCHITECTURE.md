# ContractGuard — Architecture

Status: Proposed architecture. Details will be confirmed during implementation.

## 1. System boundary

ContractGuard is a local desktop application.

The desktop interface runs on the macOS host. The Python backend runs in
Docker-managed containers. Ollama runs locally on the host computer.

No public hosting is required.

## 2. Component diagram

```mermaid
flowchart TB
    User[User]
    Desktop[Electron desktop application]
    UI[React and TypeScript interface]
    API[FastAPI application API]
    Agent[PydanticAI agent]
    MCPClient[MCP client]
    MCPServer[MCP server]
    Policy[Policy enforcement]
    Contract[Contract registry and validator]
    Ingestion[Data ingestion and quality checks]
    Query[Approved query service]
    DuckDB[DuckDB]
    Parquet[Parquet datasets]
    Ollama[Ollama local model]

    User --> Desktop
    Desktop --> UI
    UI -->|Local API requests| API
    API --> Agent
    Agent --> Ollama
    Agent --> MCPClient
    MCPClient --> MCPServer
    MCPServer --> Policy
    MCPServer --> Contract
    MCPServer --> Query
    Ingestion --> Contract
    Ingestion --> Parquet
    Query --> DuckDB
    DuckDB --> Parquet
```

This diagram describes logical responsibilities. It does not yet prescribe the
number of processes or containers.

## 3. Desktop application

Planned technologies:

- Electron.
- React.
- TypeScript.
- CSS.

Electron provides the desktop application window and application lifecycle.

React renders the interface.

TypeScript is used for frontend application code.

The renderer must not receive unrestricted access to operating-system or
Node.js capabilities. Electron security settings and preload communication
must be configured deliberately.

The desktop application communicates with the backend through a local API.

## 4. Python backend

Planned technologies:

- Python.
- FastAPI.
- Pydantic.
- PydanticAI.

The backend owns application rules and data access.

The user interface must not enforce data permissions. The backend must enforce
them for every request.

The backend should use clearly separated modules for:

- API routes.
- Contract registry.
- Contract validation.
- Data ingestion.
- Data-quality validation.
- Policy enforcement.
- Query planning and execution.
- MCP tools.
- Agent coordination.
- Audit and activity records.

The final module boundaries will be specified before implementation.

## 5. Contract processing

Contract files will be stored as YAML under `contracts/`.

The application will validate contract documents against the official ODCS
schema.

Data-record quality checks are a separate execution concern. The ingestion
pipeline must evaluate the applicable requirements and report failures.

Do not assume every desired business validation rule is automatically
implemented by validating the ODCS document itself.

## 6. Data storage and query execution

Accepted data will be stored in Parquet files.

DuckDB will query the Parquet files.

DuckDB is embedded in the application process. It does not require a separate
database server for the initial project.

The query service will expose approved metrics, dimensions, and filters.

The agent must not connect directly to DuckDB or read Parquet files.

## 7. Agent access flow

The intended request flow is:

1. The user enters a business question in the desktop interface.
2. The backend sends the question to the agent.
3. The agent determines what information is needed.
4. The agent requests an approved MCP tool operation.
5. The backend validates the tool input.
6. The policy component checks the agent's permissions.
7. The query service checks the requested metric, dimensions, and filters.
8. DuckDB executes the approved query against Parquet data.
9. The backend validates and structures the result.
10. The agent receives the result and prepares an answer.
11. The desktop interface displays the answer and supporting evidence.

The backend is authoritative for permissions. A model response cannot override
a backend denial.

## 8. MCP integration

MCP will provide structured tool interfaces to the agent.

Potential tools include:

- List available data products.
- Retrieve a data contract.
- Retrieve a data-quality report.
- Execute an approved analytical query.

The MCP SDK version and supported transport must be checked before choosing
the final process arrangement.

The MCP tool interface must not expose arbitrary database execution.

## 9. Local AI model

Ollama runs on the macOS host.

The Python backend will need to communicate with the local Ollama service.

If the backend runs inside Docker Desktop, host-service networking must be
configured and tested. On Docker Desktop for macOS, `host.docker.internal` is
a candidate hostname for reaching a service on the host.

This connection must be verified with a small test before agent integration.

No model API key or paid external model service is required.

## 10. Container boundary

Docker Compose will manage the backend and any supporting container services.

DuckDB is embedded in the backend and does not need its own container.

The Electron desktop application is a host application. It is not required to
run inside Docker.

Persistent application data must be stored outside the disposable container
filesystem. The exact bind mounts or volumes will be defined in the Docker
configuration.

The backend API should bind to the local machine only by default.

## 11. Data and security boundaries

The initial application uses synthetic data only.

The agent receives only the data returned by approved tools.

The backend must:

- Validate tool inputs.
- Check dataset permissions.
- Check field permissions.
- Check metric and dimension permissions.
- Limit result size.
- Use parameterised filters.
- Reject unsupported operations.
- Avoid logging secrets or unnecessary sensitive values.

A natural-language instruction is not an access-control mechanism.

## 12. Open architectural questions

These decisions require technical investigation before implementation:

1. The exact ODCS schema file and validation library.
2. How contract-defined quality requirements map to executable checks.
3. The MCP SDK version and transport.
4. Whether MCP components run in the API process or separately.
5. The exact FastAPI and agent integration boundary.
6. The method for connecting the container to Ollama on macOS.
7. The frontend build and packaging approach.
8. How persistent local data is mounted and backed up.
9. The exact testing strategy for Electron and React.

These are deliberately unresolved. We should decide them using official
documentation and small tests rather than assumptions.
