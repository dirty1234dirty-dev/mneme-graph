# Client setup

MnemeGraph ships a small installer for MCP clients. It writes one server entry, creates a timestamped backup before editing an existing file, writes atomically, and removes only its own entry on uninstall.

<div align="center">
  <img src="assets/client-integration.png" alt="Seven client adapters and any MCP client" width="100%">
</div>

## Quick use

```bash
# Preview without touching files
mneme install --target qoder --scope user --dry-run

# Install for one client
mneme install --target claude --scope user

# Install into every client whose config already exists
mneme install --target all --scope user

# Pin the server to one repository
mneme install --target cursor --scope project --server-root /path/to/repo

# Remove only MnemeGraph
mneme uninstall --target claude --scope user
```

`--scope user` (default) uses the home directory. `--scope project` uses the current working directory.

## Targets and paths

| Target | User scope | Project scope |
| --- | --- | --- |
| `qoder` | `~/.qoder/settings.json` | `.qoder/settings.json` |
| `claude` | `~/.claude.json` | `.mcp.json` |
| `cursor` | `~/.cursor/mcp.json` | `.cursor/mcp.json` |
| `gemini` | `~/.gemini/settings.json` | `.gemini/settings.json` |
| `vscode` | `%APPDATA%\Code\User\mcp.json` (Windows), `~/.config/Code/User/mcp.json` (macOS/Linux) | `.vscode/mcp.json` |
| `opencode` | `~/.config/opencode/opencode.json` | `opencode.json` |
| `codex` | `~/.codex/config.toml` | `.codex/config.toml` |

Use `--path` if your installation uses a different file:

```bash
mneme install --target cursor --path /custom/mcp.json
```

## Entry shapes

All JSON entries use `sys.executable` as the command. In a cloned checkout, the args point at the absolute launcher path:

```text
<repo>/scripts/mneme_mcp.py
```

For an installed package where that launcher is absent, the installer falls back to:

```text
-m mneme_graph.mcp_server
```

Adding `--server-root /path/to/repo` appends `--root /path/to/repo`.

### Qoder, Claude Code, Cursor, Gemini CLI

Parent key: `mcpServers`.

```json
{
  "mcpServers": {
    "mneme-graph": {
      "command": "C:\\Path\\to\\python.exe",
      "args": [
        "C:\\Path\\to\\mneme-graph\\scripts\\mneme_mcp.py",
        "--root",
        "C:\\Path\\to\\repo"
      ]
    }
  }
}
```

Qoder additionally receives a pre-approved read-only tool list:

```json
"alwaysAllow": ["mneme_pack", "mneme_search", "mneme_impact", "mneme_recall", "mneme_status"]
```

The write tools (`mneme_remember`, `mneme_index`, `mneme_consolidate`, `mneme_forget`) are intentionally not pre-approved.

### VS Code

Parent key: `servers`; each entry declares stdio.

```json
{
  "servers": {
    "mneme-graph": {
      "type": "stdio",
      "command": "C:\\Path\\to\\python.exe",
      "args": ["C:\\Path\\to\\mneme-graph\\scripts\\mneme_mcp.py", "--root", "C:\\Path\\to\\repo"],
      "env": {}
    }
  }
}
```

### OpenCode

Parent key: `mcp`; local command array.

```json
{
  "mcp": {
    "mneme-graph": {
      "type": "local",
      "command": [
        "C:\\Path\\to\\python.exe",
        "C:\\Path\\to\\mneme-graph\\scripts\\mneme_mcp.py",
        "--root",
        "C:\\Path\\to\\repo"
      ],
      "enabled": true,
      "environment": {}
    }
  }
}
```

### Codex

Config is TOML. MnemeGraph writes a marked block so uninstall can remove exactly that block:

```toml
# >>> mneme-graph >>>
[mcp_servers.mneme-graph]
command = "C:\\Path\\to\\python.exe"
args = ["C:\\Path\\to\\mneme-graph\\scripts\\mneme_mcp.py", "--root", "C:\\Path\\to\\repo"]
# <<< mneme-graph <<<
```

The rest of the TOML file is preserved.

## Dry run

`--dry-run` computes the action and entry but does not create directories or files.

```bash
mneme install --target all --scope user --dry-run --json
```

For `--target all`, a real run installs only where the config already exists (so it does not create a config for an app you do not use). A dry run reports every target so you can inspect what would be written.

## Backups

Before editing an existing file, the installer copies it to:

```text
<config>.mneme-bak-<YYYYMMDD-HHMMSS>
```

Examples:

```text
settings.json.mneme-bak-20261213-120000
config.toml.mneme-bak-20261213-120005
```

A backup is an exact copy. If the original config contained credentials, the backup does too. Review and remove old backups according to your own security policy. Uninstall also creates a backup before removing the entry.

## Idempotency

Running install twice produces the same entry and reports `updated` instead of `created`. Running uninstall twice reports `not-present` the second time. JSON object key order is preserved for existing entries; a new `mneme-graph` entry is appended.

The installer never reorders unrelated configuration or rewrites unrelated TOML sections.

## Uninstall

```bash
mneme uninstall --target cursor --scope user
mneme uninstall --target all --scope user
```

For JSON clients it deletes the `mneme-graph` key. If that leaves the parent object empty, the parent key is removed. For Codex it removes the marked block. Other entries are untouched.

## Pinning a repository

Without `--server-root`, the server resolves the repository from `--root`, `MNEME_ROOT`, the nearest `.mneme/`/`.git/`, or the process working directory. That is flexible but can surprise a GUI client whose working directory is not the project.

Pin it explicitly for predictable behavior:

```bash
mneme install --target qoder --scope user --server-root /absolute/path/to/repo
```

The resulting args include `--root /absolute/path/to/repo`. Re-run the installer to change the pin.

## Verifying

```bash
mneme doctor --scope user
mneme status --json
```

`doctor` reports each client path, whether the file exists, and whether the `mneme-graph` entry is detected. It also prints the package path so you can confirm which code the launcher will import.

If the client supports MCP logs, inspect them for the exact launch command. A common failure is a relative Python or script path in a GUI process.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Client shows no tools | Run `mneme doctor`; confirm the entry exists and the absolute launcher path is valid. Restart the client after editing config. |
| Server exits immediately | Run the exact command from the config in a terminal. Check Python version (3.9+) and that `python -m mneme_graph.mcp_server --help` works. |
| Wrong repository indexed | Pass `--server-root /path/to/repo`; verify `mneme doctor` and `mneme status` roots. |
| JSON parse error during install | The config is not a JSON object or is invalid. Fix it manually; the installer will not overwrite it. |
| Config was reformatted | Use `--dry-run`, compare the generated entry, and adjust the target shape. Client formats change. |
| Tools are slow on first call | The first access performs an incremental sync. Later calls are throttled and much faster. |
| Permission denied | Close the client, check file ownership, or use `--path` with a writable config. |

## Validation scope

The installer tests in `tests/test_installer.py` validate:

- JSON install, idempotency, backup, and uninstall;
- OpenCode and VS Code entry shapes;
- Codex marked-block round trip;
- dry-run behavior;
- launcher args and root pinning.

These tests do not launch every client application. Client versions and config formats can change. Always dry-run after an upgrade and treat the table above as the supported shape for v1.0.0, not a permanent contract.

## Security

- MnemeGraph never stores tokens, API keys, or credentials in a client config.
- The installer does not read or modify environment secrets.
- Backups may contain existing secrets from the client's own config.
- The generated command uses an absolute Python executable and an absolute script path, which avoids PATH ambiguity in GUI clients.
- Uninstall is narrow: only the MnemeGraph entry or marked block is removed.
