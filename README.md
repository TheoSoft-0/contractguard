# ContractGuard

ContractGuard is a local-first desktop application demonstrating how data contracts and backend-enforced policies govern AI agent access to business data.

It allows users to inspect data contracts, review data quality, run approved analytics, and interact with a local AI agent.

**Project status:** First-release functionality implemented. Final documentation and acceptance verification are in progress.

## Project objectives

ContractGuard demonstrates:

- Data contracts using the Open Data Contract Standard (ODCS).
- Contract-driven data validation and ingestion.
- Synthetic business data stored in Parquet.
- Governed analytical queries using DuckDB.
- Backend-enforced access policies.
- Structured AI agent tools through Model Context Protocol (MCP).
- A local AI agent using PydanticAI and Ollama.
- An Electron desktop application with React and TypeScript.
- Inspectable agent activity and policy decisions.
- Automated backend and integration tests.

The application uses synthetic customer and order data. It does not require real customer records or paid model APIs.

## Application features

The desktop application contains six sections.

| Section        | Functionality                                                                           |
| -------------- | --------------------------------------------------------------------------------------- |
| Dashboard      | Displays backend and AI model availability, registered contracts, and component status. |
| Data contracts | Displays registered contracts, descriptions, versions, fields, and validation results.  |
| Data quality   | Displays examined, accepted, and rejected records and quality reports.                  |
| Analytics      | Displays approved business analytics and their results.                                 |
| AI assistant   | Allows users to ask questions through the local ContractGuard AI Analyst.               |
| Settings       | Checks backend availability and local AI model availability.                            |

The AI assistant displays its tool calls, arguments, returned results, contract references, and policy decisions.

## Architecture

ContractGuard separates the desktop interface, backend API, MCP server, and local AI model.

| Component           | Technology              | Responsibility                                |
| ------------------- | ----------------------- | --------------------------------------------- |
| Desktop runtime     | Electron                | Runs the desktop application.                 |
| User interface      | React and TypeScript    | Displays application functionality.           |
| Desktop integration | Electron IPC            | Connects the interface to the main process.   |
| Backend API         | Python and FastAPI      | Exposes application operations.               |
| Containers          | Docker Compose          | Runs the API and MCP services.                |
| Data contracts      | ODCS 3.2.0              | Defines dataset structures and requirements.  |
| Contract format     | YAML                    | Stores contract definitions.                  |
| Analytical storage  | Parquet                 | Stores accepted records.                      |
| Query engine        | DuckDB                  | Executes approved analytical operations.      |
| Access policies     | YAML                    | Defines permitted data access.                |
| Agent interface     | MCP                     | Exposes structured backend tools.             |
| Agent framework     | PydanticAI              | Implements the AI analyst.                    |
| Local model runtime | Ollama                  | Runs the language model locally.              |
| Automated testing   | pytest                  | Verifies backend and agent behaviour.         |
| Python tooling      | uv and Ruff             | Manages dependencies and code quality.        |
| Desktop tooling     | npm, ESLint, TypeScript | Manages and verifies the desktop application. |

### Docker services

Docker Compose starts two services:

- `api`: FastAPI application on `127.0.0.1:8000`.
- `mcp`: MCP server on `127.0.0.1:8001`.

Both services share a persistent Docker volume named `contractguard-data`.

Ollama runs separately on the host machine. The Docker API connects to it through `host.docker.internal`.

The desktop application also runs on the host machine.

## Data products

The first release contains exactly two synthetic datasets.

**Customers**

- `customer_id`
- `country`
- `email`

The email field is classified as restricted information. The analyst policy prohibits access to customer email addresses.

**Orders**

- `order_id`
- `customer_id`
- `order_timestamp`
- `amount_dkk`
- `status`

The Orders contract defines a relationship between `orders.customer_id` and `customers.customer_id`.

Both contracts use ODCS version 3.2.0 and are validated against the official local JSON Schema.

## Approved analytics

The backend exposes five approved analytical operations:

- `orders_by_status`
- `paid_order_summary`
- `revenue_by_period`
- `revenue_by_country`
- `revenue_by_country_and_period`

The analyst policy restricts which datasets, fields, metrics, and dimensions can be accessed.

The backend validates requests before executing analytical queries.

Arbitrary SQL is not available to the AI agent.

The `paid_order_summary` operation returns:

- Total paid revenue.
- Number of paid orders.
- Average paid order value.

Only orders with `status='paid'` contribute to these figures.

## MCP tools

The MCP server exposes four structured tools:

1. `list_data_products`
2. `get_data_contract`
3. `get_data_quality_report`
4. `run_approved_analytics`

These tools provide controlled access to dataset information, contracts, quality reports, and approved analytics.

The AI agent accesses data through these tools. It does not directly query DuckDB or Parquet files.

## Prerequisites

The development setup has been tested on macOS with Apple Silicon.

Install the following software:

- Git.
- Python 3.13.
- uv.
- Node.js and npm.
- Docker Desktop with Docker Compose.
- Ollama for macOS.

The development environment has used Python 3.13, uv 0.13.5, Node.js 24, and npm 11.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/TheoSoft-0/contractguard.git
cd contractguard
```

### 2. Install Python dependencies

```bash
uv sync --locked --all-groups
```

This creates the project-local `.venv` environment and installs locked dependencies.

### 3. Validate the data contracts

```bash
uv run python scripts/validate_contracts.py
```

Expected output includes:

```text
Checking: contracts/orders.odcs.yaml
PASSED

Checking: contracts/customers.odcs.yaml
PASSED

ALL CONTRACTS PASSED
```

### 4. Install desktop dependencies

```bash
cd desktop
npm ci
cd ..
```

`npm ci` installs the exact dependency versions recorded in `desktop/package-lock.json`.

### 5. Install the local AI model

Start Ollama:

```bash
open -a Ollama
```

Download the required model:

```bash
ollama pull qwen3:4b-instruct
```

Verify the installed model:

```bash
curl -fsS http://localhost:11434/api/tags
```

The returned model list should contain `qwen3:4b-instruct`.

## Starting ContractGuard

Keep Docker, Ollama, and the desktop application running as separate processes.

### 1. Start Docker Desktop

```bash
open -a Docker
```

Wait until Docker is ready
