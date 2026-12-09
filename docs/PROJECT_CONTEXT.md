# ContractGuard — Project Context

Last updated: 2026-12-09

## 1. Project identity

**Name:** ContractGuard

**Description:** A local desktop application for exploring contract-governed
data access by AI agents.

**Portfolio objective:** Demonstrate practical software engineering
competence through a working, tested, documented application.

This is not intended to be a commercial platform or a hosted service.

## 2. Why this project exists

The project combines several areas of software engineering:

- Data contracts and data quality.
- Data ingestion and analytical storage.
- AI agents and structured tool use.
- Enforcement of data-access permissions.
- API design and software architecture.
- Desktop user-interface development.
- Containerisation.
- Automated testing and technical documentation.

The project should show that an AI agent can use business data through explicit,
machine-validated interfaces and backend-enforced restrictions.

It should also provide a graphical application that is pleasant to use and
easy for an employer to run.

## 3. Intended application

ContractGuard is a local-first desktop application.

The user launches the application from macOS. The interface appears in its own
desktop window.

The planned desktop stack is:

- Electron for the desktop runtime.
- React for the user interface.
- TypeScript for frontend application code.
- CSS for styling and responsive layouts.

Electron uses Chromium internally to display the interface. The user does not
need to open a browser or navigate to a web address.

The Python backend will run in Docker containers managed by Docker Compose.
The Electron desktop application will run on the host computer.

The AI model will run locally through Ollama.

## 4. Core business scenario

The application will use synthetic e-commerce data.

The initial datasets are expected to include:

- Orders.
- Customers.
- Products.

All data will be generated for this project. Real personal or customer data
must not be used.

The application will provide an AI assistant that can answer questions about
permitted business information.

An example request is:

"Compare monthly revenue between Denmark and Germany."

The agent should:

1. Interpret the user's request.
2. Identify the relevant registered dataset and contract.
3. Identify an approved metric and dimensions.
4. Construct a structured query request.
5. Call an approved MCP tool.
6. Allow the backend to validate permissions and query parameters.
7. Receive structured results and metadata.
8. Produce an answer grounded in the returned results.

The application should make it possible to inspect the relevant contract,
policy decision, tool call, and result.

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

The project will use the Model Context Protocol (MCP) to expose approved tools.

Tools should have explicit input schemas. Where appropriate, they should also
have explicit output schemas.

The application must validate tool requests and results.

Official MCP documentation:
https://modelcontextprotocol.io/specification/

The exact MCP SDK version, server transport, and integration approach must be
checked before implementation.

## 6. Planned architecture

### Desktop application

Electron, React, and TypeScript.

Responsibilities:

- Display the graphical interface.
- Show datasets and contract information.
- Let users interact with the AI assistant.
- Display agent activity and validation results.
- Display application status and configuration.

### Python backend

Python and FastAPI.

Responsibilities:

- Provide the API used by the desktop application.
- Load and validate contract definitions.
- Manage registered data products.
- Ingest and validate datasets.
- Enforce data-access policies.
- Execute approved analytical queries.
- Coordinate the AI agent.
- Return structured results and errors.

### Contract definitions

ODCS documents stored as YAML files.

The project must validate these files against the official ODCS JSON Schema.
The exact schema file and validation process must be documented.

### Data storage

Parquet files store accepted analytical datasets.

DuckDB queries the Parquet data.

DuckDB is an embedded analytical database engine. It does not need a separate
database server for this application's initial local scope.

### Policy enforcement

A dedicated backend component checks every agent data request.

It must not depend on the language model correctly following natural-language
instructions.

The backend will expose a limited set of approved query operations.

### MCP tools

The MCP server exposes approved operations to the agent.

Potential initial tools:

- List available data products.
- Retrieve a data contract.
- Retrieve a data-quality report.
- Execute an approved analytical query.

Final tool names and schemas will be defined in the technical specification.

### AI agent

PydanticAI will coordinate the agent.

Ollama will provide the local language model.

The agent should not access DuckDB or Parquet files directly.

It should use approved MCP tools and receive structured results.

## 7. Query safety and business semantics

The initial agent must not generate and execute arbitrary SQL.

Instead, it should produce a structured query request.

The backend should resolve metric and dimension identifiers through an
allow-list. An allow-list is an explicit set of permitted values.

For example, the backend may permit:

- Metric: `net_revenue`
- Dimension: `country`
- Time grouping: `month`

The backend maps those identifiers to known query logic.

Filter values must be passed as bound parameters rather than concatenated into
SQL strings.

Business metrics must have documented definitions.

Revenue calculations must not combine different currencies without an explicit
conversion rule.

## 8. Data quality

Initial requirements are expected to include:

- Required fields must not be missing.
- Identifiers must be unique where required.
- Numeric amounts must satisfy defined ranges.
- Enum fields must use approved values.
- Timestamps must follow the agreed representation.
- Foreign-key relationships must be checked where applicable.
- Dataset freshness must be measured and reported.

The exact rules must be recorded in the data contracts and implementation
specification.

The ingestion pipeline should report rejected records and reasons. It must not
silently accept records that fail required validation.

## 9. Evidence and traceability

An agent answer should include relevant evidence.

The initial design should aim to expose:

- The dataset used.
- The contract identifier and version.
- The data period or freshness information.
- The data-quality status.
- The approved metric and dimensions.
- The tool call and its result.
- Any policy restrictions applied.

The user interface should make this information inspectable.

## 10. Planned interface screens

### Dashboard

Shows:

- Application status.
- Registered data products.
- Contract validation status.
- Latest ingestion information.
- Recent agent activity.

### Data explorer

Shows:

- Available datasets.
- Dataset descriptions.
- Fields and business meanings.
- Relevant data-quality information.

### Contract viewer

Shows:

- Contract identity and version.
- Schema objects and properties.
- Ownership information.
- Quality requirements.
- Validation results.

The first version may be read-only. Editing contracts through the interface is
not required.

### AI assistant

Allows a user to:

- Enter a business question.
- View the agent's response.
- Inspect supporting data and metadata.
- See why a request was rejected.

### Agent activity

Shows:

- Tool calls.
- Structured request parameters.
- Policy decisions.
- Tool results.
- Validation failures.

Sensitive values must not be exposed in logs.

### Settings

Shows local configuration, model availability, and application status.

Secrets must not be committed to Git or displayed in logs.

## 11. Project constraints

The project must be achievable by one developer.

It should run locally without paid cloud services.

It should avoid:

- Public hosting.
- Subscription systems.
- Billing.
- Multi-user account management.
- Real customer information.
- Production-scale infrastructure.
- Unnecessary microservices.
- Unrestricted SQL execution by the model.
- Multiple agents before one agent works reliably.

Docker should containerise the backend and required supporting services.
The desktop interface will run as a host desktop application.

The application API should be exposed only to the local computer by default.

## 12. Intended engineering evidence

The repository should provide inspectable evidence of:

- Clear component boundaries.
- Typed models and validation.
- Data contract definitions.
- Contract schema validation.
- Data ingestion and quality checks.
- Backend-enforced access policies.
- Structured MCP tools.
- AI agent integration.
- Error handling.
- Automated tests.
- Docker-based local execution.
- Desktop application packaging.
- Technical documentation.

The README must distinguish implemented functionality from planned functionality.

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

The development computer is a MacBook Pro using Apple Silicon.

Verified environment on 2026-12-09:

| Tool | Installed version or result |
|---|---|
| macOS | 15.7.7 |
| Architecture | arm64 |
| Git | 2.50.1 |
| Docker | 28.4.0 |
| Docker Compose | v2.39.4-desktop.1 |
| Node.js | v24.6.0 |
| npm | 11.6.3 |
| Python | 3.13.9 |
| uv | 0.13.5 |
| Ollama client | 0.34.1 |

Docker Engine was verified running with version 28.4.0.

Ollama is installed, but its server was not running during the initial
environment check.

The default Terminal prompt shows the Anaconda `base` environment. The project
should use a project-local Python environment managed by uv. Do not install
project dependencies into the global Anaconda environment.

## 15. Repository location and current state

Repository path:

`/Users/theo/Documents/Projects/programingProjects/contractguard`

Git has been initialised.

The primary branch is named `main`.

The project directory structure has been created.

No application code has been written.

No initial Git commit has been created.

No GitHub remote has been configured.

See `docs/SESSION_LOG.md` for the precise current progress and next action.
