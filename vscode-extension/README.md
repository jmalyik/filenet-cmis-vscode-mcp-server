# CMIS MCP Provider (VS Code Extension)

This extension publishes a CMIS MCP server definition to VS Code / Copilot Chat.

## What it does

- Registers an MCP Server Definition Provider (`cmis-mcp-provider.local`)
- Exposes a local stdio MCP server named **CMIS MCP**
- Launches your Python CMIS server process (default: `python -m cmis_mcp.server`)
- Provides a command-driven configuration UI for CMIS connection settings

## Configure Connection (UI)

Run command:

- `CMIS MCP: Configure Connection`
- `CMIS MCP: Test Connection` (checks connectivity and repository selection)

The extension prompts for:

- CMIS URL
- CMIS user
- CMIS password (stored in VS Code Secret Storage)
- Optional repository id
- Default query/list limit

After saving, server definitions are refreshed automatically.

## Prerequisites

- VS Code version compatible with MCP server definition providers
- Python installed
- `cmis-mcp-server` project dependencies installed in the selected Python environment
- CMIS connection configured via `CMIS MCP: Configure Connection` (saved to VS Code settings + Secret Storage)

Note: when using this VS Code extension, `.env` is not required. The extension injects `CMIS_URL`, `CMIS_USER`, `CMIS_PASSWORD`, optional `CMIS_REPOSITORY_ID`, and `CMIS_DEFAULT_LIMIT` into the MCP server process.

## Extension Settings

- `cmisMcp.pythonCommand` (string, default: `python`)
- `cmisMcp.serverCommandArgs` (string array, default: `['-m', 'cmis_mcp.server']`)
- `cmisMcp.version` (string, default: `0.1.1`)
- `cmisMcp.connection.url` (string)
- `cmisMcp.connection.user` (string)
- `cmisMcp.connection.repositoryId` (string, optional)
- `cmisMcp.connection.defaultLimit` (number, default: `100`)

If `cmisMcp.pythonCommand` is not explicitly set, the extension tries to auto-detect a virtual environment interpreter (`.venv` / `venv`), including monorepo layouts like `mcp-server/.venv`, before falling back to `python`.

## Local build and package

```powershell
cd vscode-extension
npm install
npm run build
npm run package
```

This generates a `.vsix` file that can be installed in VS Code.

## Install the `.vsix`

```powershell
code --install-extension .\cmis-mcp-provider-0.1.1.vsix
```

## End-to-end setup (quick path)

1) Install the extension from VSIX.

If you have never installed a VSIX before, use one of these options:

**Option A - VS Code UI (recommended)**

- Open VS Code.
- Go to **Extensions** (`Ctrl+Shift+X`).
- Click the `...` menu in the top-right of the Extensions view.
- Select **Install from VSIX...**
- Browse to this file and select it:
	- `vscode-extension/cmis-mcp-provider-0.1.1.vsix`
- Wait for installation to complete, then click **Reload** if prompted.

**Option B - Command line**

- Open a terminal in the repository root.
- Run:

```powershell
code --install-extension .\vscode-extension\cmis-mcp-provider-0.1.1.vsix
```

- Restart or reload VS Code after install.

2) Open Command Palette (`Ctrl+Shift+P` on Windows/Linux, `Cmd+Shift+P` on macOS) and run:

- `CMIS MCP: Configure Connection`

3) Fill in CMIS connection values:

- URL
- User
- Password
- Optional repository id
- Default limit

4) Ensure your Python environment can start the MCP server command:

- default command: `python -m cmis_mcp.server`
- monorepo recommendation: install the Python package in `mcp-server/.venv`
- if needed, set explicit interpreter path in `cmisMcp.pythonCommand` (for example: `<repo>/mcp-server/.venv/Scripts/python.exe`)

5) Open Copilot Chat and send a tool-oriented prompt, for example:

- "List CMIS document classes starting with invoice"

If configuration is correct, the extension publishes the `CMIS MCP` server and tools become callable by chat.

## Troubleshooting

- If tools are not called, reload window (`Developer: Reload Window`) after updating settings.
- Verify values entered in `CMIS MCP: Configure Connection` (URL, user, password) are correct.
- Run `CMIS MCP: Test Connection` to verify auth and repository access with current settings + Secret Storage password.
- If Python is not on PATH, set full interpreter path in `cmisMcp.pythonCommand`.

## Notes

This extension is intentionally thin: it only publishes the MCP server definition. The actual CMIS logic lives in the Python server package.
