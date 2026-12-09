# ContractGuard — Decision Log

This file records decisions that affect the project's scope or architecture.

A decision should include its reason. Revisit it when new technical evidence
shows that it should change.

## D-001 — Build a local portfolio application

**Status:** Accepted

**Decision:** ContractGuard will be a local application, not a publicly hosted
commercial platform.

**Reason:** The objective is to demonstrate engineering competence through
source code, tests, documentation, and a working demonstration. Paid hosting
and external users are unnecessary.

## D-002 — Provide a desktop graphical interface

**Status:** Accepted

**Decision:** The project will include a desktop interface.

**Reason:** A graphical application makes the project easier to demonstrate
and gives the developer practical frontend and desktop application experience.

## D-003 — Use Electron, React, and TypeScript

**Status:** Proposed; to be confirmed through initial setup

**Decision:** Use Electron for the desktop runtime, React for the interface,
and TypeScript for frontend application code.

**Reason:** This uses established web-development technologies and avoids
requiring Rust for the first desktop implementation.

**Trade-off:** Electron bundles Chromium and has a larger application footprint
than some alternatives. It is acceptable for this local portfolio project.

## D-004 — Run the backend in Docker

**Status:** Accepted

**Decision:** The Python backend and supporting services will run in Docker
containers managed by Docker Compose. The Electron desktop application runs
on macOS outside Docker.

**Reason:** This provides a reproducible backend environment while allowing
the desktop application to behave like a normal Mac application.

## D-005 — Keep execution local

**Status:** Accepted

**Decision:** No cloud hosting or paid model API is required.

**Reason:** The project must be buildable and demonstrable without a hosting
budget.

## D-006 — Use Python for backend and agent logic

**Status:** Proposed; to be confirmed during dependency setup

**Decision:** Python will implement the backend and AI agent.

**Reason:** The developer already has Python and PydanticAI experience. This
also keeps the data and agent components in one language.

## D-007 — Use ODCS for data contracts

**Status:** Accepted; exact schema must be verified

**Decision:** Use the Open Data Contract Standard for dataset contract files.

**Intended initial version:** ODCS 3.2.0.

**Reason:** It provides a recognised structure for describing data products,
schemas, ownership, quality expectations, and AI-related context.

**Important:** Validate contract examples against the official schema.
Do not invent YAML field names or assume unsupported properties.

## D-008 — Keep agent permissions separate from dataset contracts

**Status:** Accepted

**Decision:** ODCS describes the dataset agreement. A separate application
policy defines what an agent may do with that dataset.

**Reason:** Describing a dataset does not, by itself, enforce a particular
agent's permissions for a particular task.

## D-009 — Use DuckDB and Parquet

**Status:** Proposed; to be confirmed with a small prototype

**Decision:** Use Parquet for analytical data files and DuckDB to query them.

**Reason:** This provides a local analytical workflow without requiring a
separate database server.

## D-010 — Use MCP for agent tools

**Status:** Accepted; SDK and transport not yet selected

**Decision:** Expose approved data operations through MCP tools.

**Reason:** This demonstrates structured agent-tool integration with explicit
input and output contracts.

## D-011 — Backend-enforced permissions

**Status:** Accepted

**Decision:** Data access restrictions must be enforced by backend code.
The language model is not trusted to enforce them.

**Reason:** Model instructions alone cannot provide reliable access control.

## D-012 — Do not execute arbitrary model-generated SQL

**Status:** Accepted

**Decision:** The agent will produce structured query requests. The backend
will validate them and map approved identifiers to known query logic.

**Reason:** This makes allowed operations explicit and testable.

## D-013 — Use synthetic business data

**Status:** Accepted

**Decision:** The initial data domain will be synthetic e-commerce data.

**Reason:** It provides understandable relationships between orders, customers,
and products without requiring real customer information.

## D-014 — Use one agent initially

**Status:** Accepted

**Decision:** Build and test one agent before considering multiple agents.

**Reason:** A single reliable agent provides enough evidence for the project's
initial scope.

## D-015 — Keep the initial application read-only

**Status:** Accepted

**Decision:** The agent will query data but will not modify business records.

**Reason:** Read-only access is sufficient to demonstrate data contracts,
agent tools, policies, and analytical queries. It also avoids unnecessary
write-operation complexity.

## D-016 — Use project-local Python dependencies

**Status:** Accepted

**Decision:** Use uv to manage the Python project and its virtual environment.

**Reason:** The project should not modify the global Anaconda Python
environment or depend on packages installed for unrelated projects.

---

## Decision changes

Add new decisions below. Do not silently rewrite an earlier decision when
implementation evidence changes it. Mark the earlier decision as superseded and
record the replacement decision.
