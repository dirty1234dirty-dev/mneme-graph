<div align="center">
  <img src="docs/assets/hero.png" alt="MnemeGraph — local-first context engine" width="100%">
</div>

<h1 align="center">MnemeGraph</h1>

<p align="center"><strong>The smallest context that explains the change.</strong><br>
A local code graph, layered project memory, and hard token budgets behind one MCP server and one CLI.</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#use-as-a-github-action">GitHub Action</a> ·
  <a href="#connect-a-client">Client setup</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#documentation">Docs</a> ·
  <a href="#sponsors">Sponsors</a>
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="https://github.com/dirty1234dirty-dev/mneme-graph/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/dirty1234dirty-dev/mneme-graph/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/dirty1234dirty-dev/mneme-graph/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/dirty1234dirty-dev/mneme-graph"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776AB">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-48e0bf">
  <img alt="MCP stdio" src="https://img.shields.io/badge/MCP-9%20tools-48e0bf">
  <img alt="7 client adapters" src="https://img.shields.io/badge/clients-7-ffb86b">
  <img alt="92.5% fewer tokens" src="https://img.shields.io/badge/tokens-92.5%25%20fewer-48e0bf">
  <img alt="38 tests" src="https://img.shields.io/badge/tests-38%20passing-48e0bf">
  <img alt="AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-9b8cff">
</p>

MnemeGraph is a local-first context engine for coding agents. Instead of grepping a repository and reading whole files, an agent makes one call and receives the smallest ranked set of symbols, call links, and durable project memories that can explain the task.

It combines three ideas:

- **Code graph** — files, symbols, imports, and call edges in SQLite with FTS5 search.
- **Layered memory** — episodes, facts, decisions, patterns, and SOPs that dedupe, score, consolidate, and archive instead of piling up.
- **Context packs** — a hard token budget that includes memory, code, graph links, and the footer, so the reported pack never silently overshoots.

Everything runs on your machine. No network calls, no API keys, no telemetry, and no Python packages outside the standard library.

---

## Why

A coding agent often spends its first thousand tokens discovering where a change belongs:

1. search for a term,
2. open every matched file,
3. read context that is mostly irrelevant,
4. forget the same decision next session.

MnemeGraph flips that order. It indexes once, keeps a graph, recalls settled decisions, and returns exact `file:line` ranges. The agent starts with a map instead of a haystack.

| Without MnemeGraph | With MnemeGraph |
| --- | --- |
| grep, then read several whole files | one `mneme_pack` call with ranked fragments |
| repeated discovery every session | durable decisions and facts recalled automatically |
| context grows until the window is full | a hard token budget enforced after links and footer |
| client-specific glue | validated config writers for seven clients |

---

## Benchmarks

<div align="center">
  <img src="docs/assets/token-savings.png" alt="Measured token savings versus grep plus read" width="100%">
</div>

Measured on the shipped `mneme_graph` package: **12 files, 140 symbols, 28,203 repo tokens**, six representative tasks, default budget **1,200 tokens**.

| Task | MnemeGraph pack | grep + read | Saved | Calls (pack / grep) |
| --- | ---: | ---: | ---: | ---: |
| Context pack | 1,114 | 13,429 | 91.7% | 1 / 7 |
| Index sync | 1,170 | 15,110 | 92.3% | 1 / 6 |
| Layered memory | 1,040 | 14,129 | 92.6% | 1 / 5 |
| Client install | 1,086 | 8,808 | 87.7% | 1 / 4 |
| Impact analysis | 1,141 | 16,241 | 93.0% | 1 / 6 |
| Symbol search | 1,171 | 22,163 | 94.7% | 1 / 7 |
| **Aggregate** | **6,722** | **89,880** | **92.5%** | **6 / 35** |

- Mean pack size: **1,120.3 tokens**.
- Tool calls: **82.9% fewer** than grep + read every matched file.
- Tokens are estimated with `ceil(characters / 4)`, the same rule MnemeGraph uses internally. This is a transparent approximation, not a tokenizer-specific count.
- The baseline reads every matched file in full. A smarter agent would read less, so treat these numbers as an upper-bound comparison, not a universal guarantee.

Reproduce it:

```bash
python benchmarks/run_benchmark.py
python benchmarks/render_charts.py
```

Full method and limitations: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

---

## How it works

<div align="center">
  <img src="docs/assets/context-flow.png" alt="From a task to a token-budgeted pack" width="100%">
</div>

1. **Sync** — compare size and mtime; hash only when a file changed. Unchanged files are skipped.
2. **Rank** — search symbols by name, qualified name, docstring, code, and path with FTS5 prefix queries and a LIKE fallback.
3. **Expand** — add one-hop callers and callees around the best seeds.
4. **Recall** — score layered memory by layer weight, confidence, title/tag matches, recency, and use count.
5. **Budget** — reserve room for memory, graph links, and the footer before selecting code; trim at line breaks.
6. **Return** — exact `file:line` ranges, links, memories, and next actions.

The packer treats the budget as an invariant, not a suggestion. After links and the footer are appended, it drops trailing symbols until the final estimated token count is at or below the requested budget. Defaults are clamped to 200–8,000 tokens.

---

## Install

### Option A — run from a clone (no installation)

```bash
git clone https://github.com/dirty1234dirty-dev/mneme-graph.git
cd mneme-graph
python -m mneme_graph index
python -m mneme_graph pack "Fix budget overflow in ContextPacker.pack"
```

Python 3.9 or newer. There are no third-party dependencies.

### Option B — install the command-line entry points

```bash
python -m pip install .
mneme index
mneme pack "Fix budget overflow in ContextPacker.pack"
mneme-mcp --root /path/to/repository
```

`pip install .` installs two console scripts: `mneme` for the CLI and `mneme-mcp` for the stdio server. The installer automatically uses the checkout launcher when it exists and falls back to `python -m mneme_graph.mcp_server` for installed packages.

### Point it at a repository

Run from the repository root, or pass a root explicitly:

```bash
mneme --root /path/to/repo index
```

Root resolution order:

1. `--root`
2. `MNEME_ROOT`
3. the nearest parent containing `.mneme/` or `.git/`
4. the current directory

The index lives in `.mneme/mneme.db` and creates a local `.gitignore` inside `.mneme/`, so it is not committed by default.

---

## Quick start

```bash
# Build or incrementally sync the graph
mneme index

# One token-budgeted context pack
mneme pack "Fix budget overflow in ContextPacker.pack" --budget 1200

# Search and impact analysis
mneme search "context pack" --limit 8
mneme impact ContextPacker --depth 2

# Durable project memory
mneme remember \
  --title "Packs reserve memory first" \
  --body "Each pack reserves about 25 percent of its budget for layered memory before code." \
  --kind decision \
  --tags context,budget,memory
mneme recall "budget memory" --limit 5

# Health check
mneme status
mneme doctor
```

Machine-readable output is available with `--json` on the relevant commands. `impact` returns exit code `2` when the symbol is missing; `forget` does the same when the memory id is unknown.

A pack is plain Markdown, for example:

```markdown
# MnemeGraph context pack
Task: Fix budget overflow in ContextPacker.pack
Repo: my-service | Budget: ~1200 tok | Retrieval: code graph + layered memory

## Memory
- [L2/decision] Packs reserve memory first

### `src/context/packer.py:15-191` — ContextPacker (class)
`class ContextPacker`

## Graph links
- Indexer.pack -> ContextPacker  (`src/context/graph.py:243`)

_2 symbols, ~457 tokens. Use mneme_impact for callers/callees and mneme_remember for decisions._
```

---

## Use as a GitHub Action

The repository root is a composite GitHub Action. It runs MnemeGraph straight from the action checkout with nothing to install beyond Python, so a workflow can index a repository, search it, or build a bounded context pack and hand the result to later steps.

```yaml
name: Context pack
on: [push]
permissions:
  contents: read
jobs:
  context:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - id: mneme
        uses: dirty1234dirty-dev/mneme-graph@v1.1.0
        with:
          command: pack
          query: token budget enforcement in the packer
          budget: "400"
      - name: Show the budget
        env:
          TOKENS: ${{ steps.mneme.outputs.tokens }}
          BUDGET: ${{ steps.mneme.outputs.budget }}
        run: echo "pack used $TOKENS of $BUDGET tokens"
```

| Input | Default | Purpose |
| --- | --- | --- |
| `command` | `pack` | `pack`, `index`, `search`, `impact`, or `status`. |
| `query` | — | Task for `pack`, query for `search`, symbol for `impact`. |
| `budget` | `1200` | Pack token budget, 100–32000. |
| `depth` | `2` | Call depth for `impact`, 1–8. |
| `limit` | `10` | Maximum hits for `search`, 1–100. |
| `working-directory` | `.` | Repository subdirectory inside the workspace. |
| `python-version` | `3.12` | Python used by the action, 3.9 or newer. |

| Output | Contents |
| --- | --- |
| `command` | The command that ran. |
| `result` | Full JSON result from the CLI. For `pack`, includes the Markdown pack in `text`. |
| `tokens` | Tokens used by the pack; empty for other commands. |
| `budget` | Requested pack budget; empty for other commands. |

Every run also writes a short Markdown summary to the job page. The index lives in `.mneme/` inside the workspace; add it to `.gitignore` or cache it between runs. The action needs only `contents: read`.

---

## Connect a client

The installer writes idempotent entries, creates a timestamped backup before editing an existing file, writes atomically, and removes only its own entry on uninstall. It never stores tokens or secrets.

```bash
# Preview first
mneme install --target qoder --scope user --dry-run

# Wire one client
mneme install --target claude --scope user

# Wire every client whose config already exists
mneme install --target all --scope user

# Pin the server to one repository
mneme install --target cursor --scope project --server-root /path/to/repo

# Remove only the MnemeGraph entry
mneme uninstall --target claude --scope user
```

`--scope project` writes to the current directory's local config path. `--scope user` writes to the home directory.

| Client | User config | Project config | Entry shape |
| --- | --- | --- | --- |
| Qoder | `~/.qoder/settings.json` | `.qoder/settings.json` | `mcpServers` + `alwaysAllow` read tools |
| Claude Code | `~/.claude.json` | `.mcp.json` | `mcpServers` |
| Cursor | `~/.cursor/mcp.json` | `.cursor/mcp.json` | `mcpServers` |
| Gemini CLI | `~/.gemini/settings.json` | `.gemini/settings.json` | `mcpServers` |
| VS Code | `Code/User/mcp.json` | `.vscode/mcp.json` | `servers` + `type: stdio` |
| OpenCode | `~/.config/opencode/opencode.json` | `opencode.json` | `mcp` + `type: local`, command array |
| Codex | `~/.codex/config.toml` | `.codex/config.toml` | marked `[mcp_servers.mneme-graph]` block |
| Any MCP client | your config file | your config file | standard stdio command + args |

Windows VS Code user scope resolves to `%APPDATA%\Code\User\mcp.json`. macOS and Linux use `~/.config/Code/User/mcp.json`.

If you use a custom config path, pass `--path`. If a client changes its config format, use `--dry-run`, inspect the generated entry, and adjust manually. Details and troubleshooting: [docs/CLIENTS.md](docs/CLIENTS.md).

<div align="center">
  <img src="docs/assets/client-integration.png" alt="Seven first-class client adapters and any MCP client" width="100%">
</div>

### Manual entry

If your client is not covered, use a standard stdio entry. For a cloned checkout:

```json
{
  "mcpServers": {
    "mneme-graph": {
      "command": "python",
      "args": [
        "/absolute/path/to/mneme-graph/scripts/mneme_mcp.py",
        "--root",
        "/absolute/path/to/your/repo"
      ]
    }
  }
}
```

For an installed package, `["-m", "mneme_graph.mcp_server", "--root", "/path/to/repo"]` works with the same Python interpreter.

---

## MCP tools

The server speaks JSON-RPC 2.0 over stdio, negotiates MCP protocol versions `2024-11-05`, `2025-03-26`, and `2025-06-18`, and auto-syncs the index on access unless `--no-auto-sync` or `MNEME_AUTO_SYNC=0` is set.

| Tool | Read-only | Purpose |
| --- | --- | --- |
| `mneme_pack` | yes | Build a ranked, token-budgeted context pack for a task. |
| `mneme_search` | yes | Search symbols by name, doc, code, or path. |
| `mneme_impact` | yes | Callers, callees, and affected files up to depth 4. |
| `mneme_remember` | no | Persist a durable fact, decision, pattern, or SOP. |
| `mneme_recall` | yes | Recall memories by query, layer, or both. |
| `mneme_status` | yes | Index counts, languages, last sync, FTS/auto-sync flags, memory stats. |
| `mneme_index` | no | Force or incremental sync; normally unnecessary. |
| `mneme_consolidate` | no | Merge duplicate titles and archive stale low-confidence facts. |
| `mneme_forget` | no | Archive a memory by id; no hard delete. |

Tool errors are returned as MCP tool errors with `isError: true` rather than crashing the server. Read-only tools carry `readOnlyHint` and `openWorldHint: false`.

Protocol details and raw examples: [docs/MCP.md](docs/MCP.md).

If your client supports Agent Skills, [skills/mneme-graph/SKILL.md](skills/mneme-graph/SKILL.md) teaches it when to call the pack, impact, remember, and recall tools. A packaged `.skill` archive is attached to each release.

---

## CLI

| Command | What it does |
| --- | --- |
| `mneme index` / `mneme sync` | Build or incrementally sync the graph. `--force` re-parses everything. |
| `mneme pack TASK...` | Build a context pack. `--budget`, `--no-memory`, `--json`. |
| `mneme search QUERY` | Search symbols. `--limit`, `--json`. |
| `mneme impact SYMBOL` | Callers, callees, affected files. `--depth 1..4`, `--json`. |
| `mneme remember` | Persist memory. `--title`, `--body`, `--kind`, `--layer`, `--tags`, `--confidence`, `--source`, `--supersedes`. |
| `mneme recall QUERY` | Recall memory. `--limit`, `--layer`, `--json`. |
| `mneme status` | Index and memory status. |
| `mneme consolidate` | Merge duplicates and archive stale facts. `--older-than-days`. |
| `mneme forget ID` | Archive a memory by id. |
| `mneme export` | Export all memories, including archived records. `--output`. |
| `mneme install` / `uninstall` | Wire or remove a client entry. `--target`, `--scope`, `--path`, `--server-root`, `--dry-run`, `--json`. |
| `mneme mcp` | Run the stdio server from the CLI. `--no-auto-sync`. |
| `mneme doctor` | Paths, index, memory, and client wiring. `--scope`, `--json`. |

Every command accepts the global `--root` before the subcommand:

```bash
mneme --root /path/to/repo pack "rename the cache key" --json
```

Full reference and exit behavior: [docs/CLI.md](docs/CLI.md).

---

## Memory model

<div align="center">
  <img src="docs/assets/memory-layers.png" alt="Four memory layers and the lifecycle" width="100%">
</div>

| Layer | Kinds | Weight | Use |
| --- | --- | ---: | --- |
| `L3` | `sop`, `skill` | 4.0 | Repeatable procedures the agent should follow the same way. |
| `L2` | `decision`, `pattern` | 3.2 | Why the codebase is the way it is: tradeoffs and conventions. |
| `L1` | `fact` | 2.0 | Durable project truths: paths, versions, invariants, owners. |
| `L0` | `episode` | 1.0 | Compressed events with enough evidence to drill down later. |

- **Dedupe** — `sha256(normalized body)`; an exact duplicate merges tags, confidence, and source instead of creating a second row.
- **Recall score** — `layer weight + confidence × 2 + title/tag/body matches + recency + log(1 + uses)`. Exact title matches get a larger bonus.
- **Consolidate** — merge duplicate titles within the same layer and kind; keep the strongest body and union the tags and sources.
- **Archive, never hard-delete** — `forget` sets `archived=1`; `export` includes archived records. Stale rule: `L1`, zero uses, confidence `< 0.7`, older than 180 days by default.
- **Traceability** — every record keeps its source, confidence, creation/update timestamps, `supersedes`, and content hash.

The default pack reserves about 25% of the budget for memory (`min(360, max(120, budget // 4))`), then spends the rest on code, links, and the footer. Memory text is capped separately.

Details: [docs/MEMORY.md](docs/MEMORY.md).

---

## What gets indexed

| Input | Handling |
| --- | --- |
| Python (`.py`, `.pyi`) | Standard-library `ast`; classes, functions, methods, imports, and call sites. |
| JavaScript / TypeScript (`.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts`, `.cts`) | Classes, functions, arrow functions, imports, and calls with safe heuristics. |
| Go, Rust, Java, Kotlin, C#, C, C++, Swift, Dart, Ruby, PHP, Lua, Elixir, Scala, Shell | Language-specific declaration, import, and call heuristics. |
| Markdown, RST, and text (`.md`, `.mdx`, `.rst`, `.txt`) | Headings become section symbols. |
| Config and markup (`.toml`, `.yaml`, `.yml`, `.json`, `.jsonc`, `.ini`, `.cfg`, `.html`, `.css`, `.scss`, `.sql`) | Indexed as text symbols/snippets. |

Files larger than **512 KiB**, binaries, minified assets, lock files, and common vendor/build directories (`node_modules`, `.venv`, `dist`, `build`, `target`, `vendor`, caches, IDE folders) are skipped.

Parsing is deliberately lightweight: these are not full compilers or language servers. A broken file produces a warning and does not abort the whole index. Call resolution prefers a symbol with the same name in the same file, then a qualified-name match, and leaves unresolved external calls as graph targets without a local symbol id.

---

## Architecture

<div align="center">
  <img src="docs/assets/architecture.png" alt="MnemeGraph architecture" width="100%">
</div>

```
Agents / IDE clients
        │  MCP stdio (JSON-RPC 2.0)          CLI
        ▼                                      ▼
┌──────────────────────────────────────────────────────┐
│  mneme_graph core (Python 3.9+, standard library)    │
│  code graph · context packer · layered memory        │
│  client installer · CLI · MCP server                 │
└──────────────────────────┬───────────────────────────┘
                           ▼
             SQLite WAL + FTS5 (LIKE fallback)
                    .mneme/mneme.db
```

Key implementation properties:

- **Portable storage** — one SQLite file, foreign keys, hash indexes, WAL mode, and FTS5 when the interpreter ships it.
- **Incremental by default** — compare size and mtime; hash only on change; delete rows for removed files.
- **No daemon** — each MCP session runs one process. The CLI opens the database on demand.
- **No hidden service** — scanning is in place. There is no upload or shadow copy of the repository.
- **Protocol tolerance** — negotiated MCP versions, compact JSON responses, ping, empty resources/prompts, and tool-level errors.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Privacy and security

- **Local only** — no network, API keys, accounts, or telemetry.
- **Auditable** — the index and memory are ordinary SQLite; inspect them with any SQLite client.
- **Gitignored by default** — `.mneme/` and `*.mneme-bak-*` are ignored.
- **Installer safety** — idempotent entries, atomic writes, timestamped backups, and uninstall that removes only the `mneme-graph` entry.
- **No secrets are written** by MnemeGraph, but the database stores code fragments and memory bodies. Treat `.mneme/mneme.db` as sensitive project data.
- **Backups may already contain secrets** from the client config being edited. Review or delete `*.mneme-bak-*` files when they are no longer needed.
- **Archive, not erase** — `forget` hides a memory from recall but keeps it in exports. Delete the database or clear archived rows manually if you need physical erasure.

Report vulnerabilities privately through GitHub Security Advisories. See [SECURITY.md](SECURITY.md).

---

## Limitations

- The benchmark is one corpus with six tasks. It demonstrates the mechanism; it does not promise a fixed saving on every repository.
- Token counts use `ceil(chars / 4)`, not a model tokenizer. Actual savings vary by language and content.
- Non-Python parsers are heuristics, not full syntax trees. Dynamic imports, generated code, and unusual syntax may be missed.
- Call edges are resolved by name with a same-file preference. Overloads and dynamic dispatch are approximate.
- There are no embeddings or vector search. Retrieval is lexical plus graph expansion, which keeps it fast and dependency-free.
- Client config formats change. The installer covers the shapes in this repository as of v1.0.0; always dry-run after a client upgrade.
- Memory is shared per repository root. Use separate roots (or separate databases) when projects must not share memory.

---

## Documentation

| Document | Contents |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, schema, sync semantics, tradeoffs. |
| [docs/CLI.md](docs/CLI.md) | Every command, flag, JSON shape, and exit code. |
| [docs/MCP.md](docs/MCP.md) | Protocol negotiation, tools, raw JSON-RPC, errors. |
| [docs/MEMORY.md](docs/MEMORY.md) | Layers, scoring, dedupe, consolidation, archival. |
| [docs/CLIENTS.md](docs/CLIENTS.md) | Per-client paths, entry shapes, backups, troubleshooting. |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Corpus, tasks, token model, results, reproduction. |
| [Use as a GitHub Action](#use-as-a-github-action) | Action inputs, outputs, and a workflow example. |
| [CHANGELOG.md](CHANGELOG.md) | Release history. |

The README is also available in [繁體中文](README.zh-TW.md) and [简体中文](README.zh-CN.md).

---

## Contributing and community

- Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.
- By participating, you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).
- Use GitHub Issues for bugs and feature requests. Include your OS, Python version, client, and a minimal reproduction.
- Web-based commits must include a Developer Certificate of Origin sign-off (`Signed-off-by:`), matching the repository's required sign-off setting.
- Security reports: [SECURITY.md](SECURITY.md).
- Release history: [CHANGELOG.md](CHANGELOG.md).

Good first contributions: parser fixtures for a language edge case, a new client adapter with a fixture, benchmark tasks on a public repository, and documentation fixes that make the security model clearer.

---

## Sponsors

MnemeGraph is built and maintained in public. If it saves you context, time, or tokens, you can support the work:

- [Buy Me a Coffee](https://buymeacoffee.com/dirty1234dj)
- [olithm.com/me](https://www.olithm.com/me) — top-ups on OLITHM also count as support.

Sponsorship does not buy priority, hidden features, or influence over the security model.

---

## License

GNU Affero General Public License v3.0 or later. See [LICENSE](LICENSE).

If you run a modified version as a network service, the AGPL requires you to offer the corresponding source to its users.

---

## Search terms

MnemeGraph, mneme graph, MCP memory server, model context protocol, code graph MCP, code index, context engineering, context pack, token reduction, token savings, fewer tokens, agent memory, AI agent memory, long-term memory, layered memory, project memory, memory consolidation, codebase memory, local-first RAG, RAG for code, SQLite FTS5, Python code graph, Claude Code memory, Claude Code MCP, Cursor memory, Cursor MCP, Qoder MCP, Qoder memory, Codex MCP, OpenCode MCP, Gemini CLI MCP, VS Code MCP, GitHub Copilot MCP, coding agent tools, developer productivity, repository indexing, symbol search, impact analysis, call graph, dependency graph, AST index, offline coding assistant, zero dependency MCP, AGPL developer tools, GitHub Action, GitHub Marketplace, CI context pack, workflow code index, SuperMemory alternative.

Chinese search terms: 代码图谱, 代碼圖譜, 代码索引, 代碼索引, 智能体记忆, 智能體記憶, 长期记忆, 長期記憶, 上下文压缩, 上下文壓縮, 节省 Token, 節省 Token, 代码搜索, 程式碼搜尋, MCP 记忆服务器, MCP 記憶伺服器, 本地优先, 本地優先.
