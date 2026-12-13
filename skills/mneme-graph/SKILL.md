---
name: mneme-graph
description: Local code graph and layered memory for coding agents. Use before broad grep or whole-file reads to build a token-budgeted context pack, inspect callers with impact analysis, and persist decisions and SOPs across sessions. Trigger on "save this decision", "what calls X", "find code for", "reduce context", "project memory", or repeated repository exploration. No network and no dependencies.
---

# MnemeGraph

MnemeGraph indexes a repository into a SQLite graph (symbols, imports, calls) and pairs it with layered project memory. The point is to start each task from a small, ranked context pack instead of reading whole files.

## When to use this skill

- Before exploring an unfamiliar repository or a large module.
- Before a change that may affect callers (`mneme_impact`).
- When the user states a durable decision, convention, or SOP worth keeping (`mneme_remember`).
- At the start of a session, to recall prior decisions (`mneme_recall`).
- When context or token use matters more than exhaustive reading.

Do not use it to replace tests, a compiler, or reading a file end to end when correctness depends on the full text.

## Install

Requires Python 3.9+ and no runtime dependencies.

```bash
git clone https://github.com/dirty1234dirty-dev/mneme-graph.git
cd mneme-graph
python -m pip install -e .
mneme --version
```

Register the MCP server with a client (run from the project you want indexed):

```bash
mneme install --target qoder --scope project
mneme install --target claude --scope project
mneme install --target cursor --scope project
mneme install --target codex --scope project
```

`--target` also accepts `gemini`, `vscode`, `opencode`, and `all`. The installer backs up touched configs, writes only the `mneme-graph` entry, and is idempotent. Reload the client after installing.

If you only have the CLI, every MCP tool has a CLI equivalent.

## MCP tools

Call `mneme_pack` first. It returns ranked code, one-hop callers/callees, and relevant memories within a hard token budget.

| Tool | Use |
| --- | --- |
| `mneme_pack` | Start a task. Inputs: `task`, `budget` (200–8000, default 1200), `include_memory`. |
| `mneme_search` | Find symbols by name, path, or text when you need a list rather than a pack. |
| `mneme_impact` | List callers and dependents of a symbol. Input: `symbol`, `depth` (1–4). |
| `mneme_remember` | Persist a fact, decision, pattern, SOP, or skill. Requires `title` and `body`. |
| `mneme_recall` | Retrieve memories for a query; returns scored records. |
| `mneme_status` | Show index and memory counts, last sync, and root. |
| `mneme_index` | Force an index or sync pass when automatic sync is not enough. |
| `mneme_consolidate` | Merge duplicates and archive stale low-confidence records. |
| `mneme_forget` | Archive a memory by id. Bytes remain in the database. |

## Workflow

1. Call `mneme_pack` with a task phrased as the change or question, for example `"where is the pack budget enforced"`.
2. Read the returned ranges. Only open a full file if the pack is insufficient.
3. Before editing a public function, call `mneme_impact` on it.
4. After a durable decision, store it with `mneme_remember`:
   - `kind: decision`, `layer: L2` for architectural choices;
   - `kind: sop` or `kind: skill`, `layer: L3` for repeatable procedures;
   - `kind: fact`, `layer: L1` for stable project facts.
5. At the end of a substantial task, `mneme_remember` a short episode only if it changes future work. Do not store secrets, credentials, or customer data.

## CLI equivalents

Run from the repository root, or pass `--root` before the subcommand.

```bash
mneme index
mneme pack "where is the token budget enforced" --budget 1200
mneme search "pack" --limit 10
mneme impact build_pack --depth 3
mneme remember --title "..." --body "..." --kind decision --layer L2 --tags pack,budget
mneme recall "budget"
mneme status
mneme consolidate
mneme forget 12
mneme export --output mneme-export.json
mneme doctor
```

Use `--json` for machine-readable output. Exit code 2 means a requested symbol or memory was not found.

## Rules

- Packs are token-bounded; the final `tokens` value never exceeds `budget`.
- Memory is archive-only. `forget` hides a record; delete `.mneme/mneme.db` for physical erasure.
- `.mneme/` is gitignored and unencrypted. Do not commit it.
- The server is local stdio only, with no network calls, telemetry, or API keys.
- Automatic sync is throttled; call `mneme_index` after large edits when freshness matters.

## License

AGPL-3.0-or-later. Repository: https://github.com/dirty1234dirty-dev/mneme-graph
