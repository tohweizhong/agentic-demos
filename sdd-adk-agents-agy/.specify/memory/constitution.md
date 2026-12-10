<!--
Sync Impact Report:
- Version change: Initial template -> v1.0.0
- List of modified principles:
  - Initial ratification of 3 principles:
    - I. No Raw SQL or ORM in Application Code (New)
    - II. Standardized Session State via ADK ToolContext (New)
    - III. Keep It Simple & Conserve Conventions (New)
- Added sections:
  - Core Principles
  - Technology & Security Constraints
  - Quality Gates & Workflow Rules
  - Governance
- Removed sections: None (templated slots resolved)
- Templates requiring updates:
  - .specify/templates/plan-template.md: ✅ Updated
- Follow-up TODOs: None
-->

# sdd-adk-agents-agy Constitution

## Core Principles

### I. No Raw SQL or ORM in Application Code
All database operations must exclusively go through Model Context Protocol (MCP) Toolbox tool definitions configured in `tools.yaml`. No raw SQL queries or SQL execution statements are allowed in Python application code. No Object-Relational Mapping (ORM) frameworks (such as SQLAlchemy, SQLModel, or Tortoise-ORM) may be introduced or used.

### II. Standardized Session State via ADK ToolContext
All conversation and agent session states must reside in the standard ADK `ToolContext.state` dictionary. Custom state management classes, in-memory global state stores, or external state backends are strictly prohibited to maintain framework consistency.

### III. Keep It Simple & Conserve Conventions
To minimize cognitive overhead and maintain developer productivity, the codebase must adhere strictly to the existing file structures, naming conventions, and layout patterns. Do not introduce new directory layers or non-standard abstractions unless absolutely necessary and approved.

## Technology & Security Constraints

- **Python Environment**: Target Python runtime must be >=3.12 managed via `uv` or standard pip.
- **Database Engine**: Cloud SQL PostgreSQL 17 is the authoritative database instance. All connection strings and credentials must be loaded dynamically from environment variables (`GOOGLE_CLOUD_PROJECT`, `REGION`, `DB_PASSWORD`).
- **Toolbox Sync**: The MCP Toolbox server must serve as the sole mediator for SQL executions, bound to the local loopback address at port 5000.

## Quality Gates & Workflow Rules

- **Spec-Driven Process**: Before any code modification or new feature implementation, a complete specification (`spec.md`) and design plan (`plan.md`) must be generated and approved.
- **Verification**: All tool functions and database operations must be validated using the local dev runbook steps prior to publishing.

## Governance

- This constitution is the supreme governing document for the `sdd-adk-agents-agy` project.
- Any proposed modification or deletion of these core principles requires a major version increment.
- The development agent must continuously verify that all implementation designs and deliverables comply with these rules.

**Version**: v1.0.0 | **Ratified**: 2026-08-17 | **Last Amended**: 2026-08-17