# CMIS MCP Server (Python)

Python MCP server for CMIS-backed ECM systems (IBM FileNet, Alfresco, OpenText-compatible CMIS endpoints).

## Features

- Repository and connection diagnostics
- Document type and property introspection
- Property choice-list (enum-like) discovery and validation
- Folder browsing and existence/ensure helpers
- CMIS query + basic create/update/download operations

## MCP Tools

- `ping`
- `list_repositories`
- `check_connection`
- `discover_document_classes`
- `inspect_type_properties`
- `inspect_property_choices`
- `validate_property_choice_value`
- `generate_property_choice_enum`
- `browse_folder`
- `check_folder_exists`
- `ensure_folder`
- `query_documents`
- `create_document`
- `create_folder`
- `update_document_metadata`
- `download_document`

## Project Layout

- `pyproject.toml`
- `src/cmis_mcp/`
- `scripts/cmis_smoke_test.py`
- `.env.example`

## Quick Start (PowerShell)

```powershell
cd mcp-server
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
Copy-Item .env.example .env
```

Set in `.env`:

- `CMIS_URL`
- `CMIS_USER`
- `CMIS_PASSWORD`
- optional: `CMIS_REPOSITORY_ID`, `CMIS_DEFAULT_LIMIT`

Run server:

```powershell
cmis-mcp-server
```

## Smoke Test

Read-only:

```powershell
python .\scripts\cmis_smoke_test.py --limit 20
```

With write checks:

```powershell
python .\scripts\cmis_smoke_test.py --run-write-tests --folder "/Temp" --limit 20
```

## Choice List Workflow

1. `inspect_type_properties(type_id)` -> find `hasChoices=true`
2. `inspect_property_choices(type_id, property_id)`
3. `validate_property_choice_value(type_id, property_id, value)`
4. `generate_property_choice_enum(type_id, property_id, enum_name)`
