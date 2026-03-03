# CMIS MCP Monorepo

This repository contains two related projects:

- `mcp-server/` - Python CMIS MCP server (FastMCP + cmislib)
- `vscode-extension/` - VS Code extension that publishes the local MCP server

## Compatibility

- VS Code extension compatibility: `^1.105.0` (VS Code `1.105+`)

## Tested environment

- Tested with IBM FileNet P8 CMIS (AtomPub) connection

## Feature list

- CMIS connection check and repository listing
- Folder browsing and folder existence/ensure operations
- Document class/type discovery and property inspection
- CMIS query execution and simplified metadata output
- Choice-list (enum) inspection, validation, and enum/code generation support
- VS Code integration via MCP server definition provider and connection commands

## Recommended structure

- Root keeps shared repo docs and git settings
- Each project keeps its own build config and README

## Quick start

### 1) Python MCP server

```powershell
cd mcp-server
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
Copy-Item .env.example .env
cmis-mcp-server
```

### 2) VS Code extension

```powershell
cd vscode-extension
npm install
npm run build
npm run package
code --install-extension .\cmis-mcp-provider-0.1.1.vsix --force
```

## Project docs

- MCP server docs: `mcp-server/README.md`
- VS Code extension docs: `vscode-extension/README.md`
