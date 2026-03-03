import * as vscode from 'vscode';
import { execFile } from 'node:child_process';
import * as fs from 'node:fs';
import * as path from 'node:path';

const SECRET_KEY = 'cmisMcp.connection.password';

function buildEnv(config: vscode.WorkspaceConfiguration, password: string): Record<string, string | number | null> {
  const env: Record<string, string | number | null> = {};

  for (const [key, value] of Object.entries(process.env)) {
    if (value !== undefined) {
      env[key] = value;
    }
  }

  const url = config.get<string>('cmisMcp.connection.url', '').trim();
  const user = config.get<string>('cmisMcp.connection.user', '').trim();
  const repositoryId = config.get<string>('cmisMcp.connection.repositoryId', '').trim();
  const defaultLimit = config.get<number>('cmisMcp.connection.defaultLimit', 100);

  if (url) {
    env.CMIS_URL = url;
  }
  if (user) {
    env.CMIS_USER = user;
  }
  if (password) {
    env.CMIS_PASSWORD = password;
  }
  if (repositoryId) {
    env.CMIS_REPOSITORY_ID = repositoryId;
  }
  env.CMIS_DEFAULT_LIMIT = Math.max(1, Math.floor(defaultLimit || 100)).toString();

  return env;
}

function detectWorkspacePython(): string | undefined {
  const folders = vscode.workspace.workspaceFolders ?? [];
  const candidates = [
    ['.venv', 'Scripts', 'python.exe'],
    ['.venv', 'bin', 'python'],
    ['venv', 'Scripts', 'python.exe'],
    ['venv', 'bin', 'python'],
    ['mcp-server', '.venv', 'Scripts', 'python.exe'],
    ['mcp-server', '.venv', 'bin', 'python'],
    ['mcp-server', 'venv', 'Scripts', 'python.exe'],
    ['mcp-server', 'venv', 'bin', 'python'],
    ['..', 'mcp-server', '.venv', 'Scripts', 'python.exe'],
    ['..', 'mcp-server', '.venv', 'bin', 'python'],
    ['..', 'mcp-server', 'venv', 'Scripts', 'python.exe'],
    ['..', 'mcp-server', 'venv', 'bin', 'python'],
  ];

  for (const folder of folders) {
    for (const candidateParts of candidates) {
      const candidate = path.join(folder.uri.fsPath, ...candidateParts);
      if (fs.existsSync(candidate)) {
        return candidate;
      }
    }
  }

  return undefined;
}

function resolvePythonCommand(config: vscode.WorkspaceConfiguration): string {
  const inspected = config.inspect<string>('cmisMcp.pythonCommand');
  const hasUserConfiguredValue = Boolean(
    inspected?.workspaceValue || inspected?.workspaceFolderValue || inspected?.globalValue
  );

  if (hasUserConfiguredValue) {
    const configured = config.get<string>('cmisMcp.pythonCommand', 'python').trim();
    return configured || 'python';
  }

  return detectWorkspacePython() ?? 'python';
}

function runPythonConnectionCheck(
  pythonCommand: string,
  env: Record<string, string | number | null>
): Promise<string> {
  const script = [
    'import json',
    'from cmis_mcp.server import check_connection',
    'print(json.dumps(check_connection(), ensure_ascii=False))'
  ].join('; ');

  const normalizedEnv: Record<string, string> = {};
  for (const [key, value] of Object.entries(env)) {
    if (value !== null && value !== undefined) {
      normalizedEnv[key] = String(value);
    }
  }

  return new Promise((resolve, reject) => {
    execFile(
      pythonCommand,
      ['-c', script],
      {
        env: {
          ...process.env,
          ...normalizedEnv,
        },
        windowsHide: true,
      },
      (error, stdout, stderr) => {
        if (error) {
          reject(new Error(stderr?.trim() || error.message));
          return;
        }
        resolve(stdout.trim());
      }
    );
  });
}

async function promptForConnectionConfig(context: vscode.ExtensionContext): Promise<void> {
  const config = vscode.workspace.getConfiguration();
  const target = vscode.workspace.workspaceFolders?.length
    ? vscode.ConfigurationTarget.Workspace
    : vscode.ConfigurationTarget.Global;

  const currentUrl = config.get<string>('cmisMcp.connection.url', '');
  const currentUser = config.get<string>('cmisMcp.connection.user', '');
  const currentRepositoryId = config.get<string>('cmisMcp.connection.repositoryId', '');
  const currentDefaultLimit = config.get<number>('cmisMcp.connection.defaultLimit', 100);
  const hasPassword = Boolean(await context.secrets.get(SECRET_KEY));

  const url = await vscode.window.showInputBox({
    title: 'CMIS MCP Connection',
    prompt: 'CMIS endpoint URL (CMIS_URL)',
    value: currentUrl,
    ignoreFocusOut: true,
    validateInput: (input) => {
      if (!input.trim()) {
        return 'CMIS URL is required.';
      }
      return undefined;
    }
  });
  if (url === undefined) {
    return;
  }

  const user = await vscode.window.showInputBox({
    title: 'CMIS MCP Connection',
    prompt: 'CMIS username (CMIS_USER)',
    value: currentUser,
    ignoreFocusOut: true,
    validateInput: (input) => {
      if (!input.trim()) {
        return 'CMIS user is required.';
      }
      return undefined;
    }
  });
  if (user === undefined) {
    return;
  }

  const password = await vscode.window.showInputBox({
    title: 'CMIS MCP Connection',
    prompt: hasPassword
      ? 'CMIS password (leave empty to keep existing secret)'
      : 'CMIS password (CMIS_PASSWORD)',
    password: true,
    ignoreFocusOut: true
  });
  if (password === undefined) {
    return;
  }

  const repositoryId = await vscode.window.showInputBox({
    title: 'CMIS MCP Connection',
    prompt: 'CMIS repository id (optional)',
    value: currentRepositoryId,
    ignoreFocusOut: true
  });
  if (repositoryId === undefined) {
    return;
  }

  const defaultLimitValue = await vscode.window.showInputBox({
    title: 'CMIS MCP Connection',
    prompt: 'Default CMIS result limit (CMIS_DEFAULT_LIMIT)',
    value: String(currentDefaultLimit),
    ignoreFocusOut: true,
    validateInput: (input) => {
      const parsed = Number(input);
      if (!Number.isFinite(parsed) || parsed < 1) {
        return 'Enter a number greater than or equal to 1.';
      }
      return undefined;
    }
  });
  if (defaultLimitValue === undefined) {
    return;
  }

  const parsedLimit = Math.max(1, Math.floor(Number(defaultLimitValue)));

  await config.update('cmisMcp.connection.url', url.trim(), target);
  await config.update('cmisMcp.connection.user', user.trim(), target);
  await config.update('cmisMcp.connection.repositoryId', repositoryId.trim(), target);
  await config.update('cmisMcp.connection.defaultLimit', parsedLimit, target);

  if (password.trim().length > 0) {
    await context.secrets.store(SECRET_KEY, password);
  }

  vscode.window.showInformationMessage('CMIS MCP connection settings saved.');
}

export function activate(context: vscode.ExtensionContext): void {
  const providerId = 'cmis-mcp-provider.local';
  const didChangeEmitter = new vscode.EventEmitter<void>();
  const output = vscode.window.createOutputChannel('CMIS MCP');

  const configureCommand = vscode.commands.registerCommand('cmisMcp.configureConnection', async () => {
    await promptForConnectionConfig(context);
    didChangeEmitter.fire();
  });

  const testConnectionCommand = vscode.commands.registerCommand('cmisMcp.testConnection', async () => {
    const config = vscode.workspace.getConfiguration();
    const pythonCommand = resolvePythonCommand(config);
    const password = (await context.secrets.get(SECRET_KEY)) ?? '';
    const env = buildEnv(config, password);

    output.appendLine('--- CMIS MCP: Test Connection ---');
    output.appendLine(`pythonCommand=${pythonCommand}`);

    try {
      const rawResult = await runPythonConnectionCheck(pythonCommand, env);
      let message = rawResult;
      try {
        const parsed = JSON.parse(rawResult) as {
          connected?: boolean;
          repositoryCount?: number;
          activeRepositoryId?: string;
          error?: string;
        };

        if (parsed.connected) {
          message = `CMIS connected. repositories=${parsed.repositoryCount ?? 0}, active=${parsed.activeRepositoryId ?? 'n/a'}`;
        } else {
          message = `CMIS connection failed: ${parsed.error ?? 'unknown error'}`;
        }
      } catch {
        // Keep raw output as fallback
      }

      output.appendLine(`result=${message}`);
      output.show(true);
      vscode.window.showInformationMessage(message, 'Open Output').then((action) => {
        if (action === 'Open Output') {
          output.show(true);
        }
      });
    } catch (error) {
      const text = error instanceof Error ? error.message : String(error);
      output.appendLine(`error=${text}`);
      output.show(true);
      vscode.window.showErrorMessage(`CMIS connection check failed: ${text}`);
    }
  });

  const disposable = vscode.lm.registerMcpServerDefinitionProvider(providerId, {
    onDidChangeMcpServerDefinitions: didChangeEmitter.event,
    provideMcpServerDefinitions: async () => {
      const config = vscode.workspace.getConfiguration();
      const pythonCommand = resolvePythonCommand(config);
      const serverArgs = config.get<string[]>('cmisMcp.serverCommandArgs', ['-m', 'cmis_mcp.server']);
      const version = config.get<string>('cmisMcp.version', '0.1.1');
      const password = (await context.secrets.get(SECRET_KEY)) ?? '';

      const server = new vscode.McpStdioServerDefinition(
        'CMIS MCP',
        pythonCommand,
        serverArgs,
        buildEnv(config, password),
        version
      );

      return [server];
    }
  });

  const settingsWatcher = vscode.workspace.onDidChangeConfiguration((event) => {
    if (event.affectsConfiguration('cmisMcp')) {
      didChangeEmitter.fire();
    }
  });

  context.subscriptions.push(configureCommand);
  context.subscriptions.push(testConnectionCommand);
  context.subscriptions.push(settingsWatcher);
  context.subscriptions.push(didChangeEmitter);
  context.subscriptions.push(disposable);
  context.subscriptions.push(output);
}

export function deactivate(): void {
  // no-op
}
