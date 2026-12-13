# Architecture

MnemeGraph is a local context engine with three responsibilities:

1. keep a structural index of a repository,
2. keep a durable, layered project memory,
3. turn a task into a small context pack under a hard token budget.

The same core powers an MCP stdio server, a CLI, and the client installer. There is no daemon and no network service.

<div align="center">
  <img src="assets/architecture.png" alt="MnemeGraph architecture" width="100%">
</div>

## Design constraints

| Constraint | Consequence |
| --- | --- |
| Python 3.9+ standard library only | No install-time dependencies; `sqlite3`, `ast`, `json`, and `argparse` are enough. |
| Local-first | No network calls, API keys, telemetry, or hosted index. |
| One portable database | `.mneme/mneme.db` can be copied, inspected, deleted, and gitignored. |
| Incremental by default | Size and mtime checks skip unchanged files; SHA-256 is computed only when needed. |
| Bounded output | Packs enforce a token budget after memory, links, and footer are included. |
| Safe installer | Idempotent entries, timestamped backups, atomic writes, and narrow uninstall. |

## Component map

| Module | Responsibility |
| --- | --- |
| `mneme_graph/config.py` | Version, ignored paths, language map, root resolution, token estimation. |
| `mneme_graph/db.py` | SQLite schema, WAL, FTS5 setup and fallback, CRUD, search scoring, edge resolution. |
| `mneme_graph/parser.py` | Python `ast` parser plus heuristic parsers for 17 other languages and text/Markdown. |
| `mneme_graph/graph.py` | Repository walk, incremental sync, search, symbol lookup, impact traversal, status. |
| `mneme_graph/packer.py` | Candidate ranking, graph expansion, memory recall, budget enforcement, pack rendering. |
| `mneme_graph/memory.py` | Layered memory, dedupe, recall scoring, consolidation, archival, formatting. |
| `mneme_graph/installer.py` | Seven client adapters, JSON/TOML writes, backups, uninstall, status. |
| `mneme_graph/mcp_server.py` | JSON-RPC 2.0 stdio transport, protocol negotiation, nine tools. |
| `mneme_graph/cli.py` | Human and JSON CLI, exit codes, command dispatch. |
| `scripts/mneme.py`, `scripts/mneme_mcp.py` | Checkout launchers that work without `pip install`. |

## Request flow

### Context pack

```
task text
   │
   ├─ ensure_synced()                 (auto-sync throttled to 1s)
   ├─ MemoryStore.recall(task)        (layer/confidence/match/recency/use)
   ├─ format_memories(memory_budget)
   ├─ db.search_symbols(task, 14)     (FTS5 prefix, LIKE fallback)
   ├─ expand 1-hop callers/callees    (best 6 seeds)
   ├─ rank by score
   ├─ select under budget - 140 reserve
   ├─ assemble code + links + footer
   └─ drop trailing symbols until estimate_tokens(text) <= budget
```

The 140-token reserve is deliberate: graph links and the footer are appended after code selection. Without the reserve, a pack could pass its selection check and still exceed the requested budget. The final loop is the invariant.

### Index sync

```
walk repository
  │  skip ignored dirs, non-indexable suffixes, >512 KiB, binary NUL bytes
  ▼
existing file rows
  │  removed paths -> cascade delete
  ▼
for each file:
  size + mtime unchanged?  -> skip (unchanged)
  read bytes, SHA-256
  same hash as recorded?    -> touch size/mtime, skip parse
  parse -> replace file, symbols, import/call edges
  ▼
resolve unresolved call edges by name (same-file preference)
write meta: version, root, repo, last_sync, counts
```

A parse failure is recorded as a warning in `errors` and does not abort the sync.

### Impact traversal

`impact(name, depth)` resolves a root symbol, then performs a breadth-first walk over resolved call edges in both directions. Depth is clamped to 1–4. A visited set prevents cycles. External callees with no local symbol id are still listed but cannot be expanded.

## Storage schema

SQLite is opened with `journal_mode=WAL` and `foreign_keys=ON`, with a 10-second busy timeout. FTS5 is attempted at startup; if the interpreter's SQLite lacks FTS5, `fts_enabled` becomes false and searches use a LIKE fallback.

### Tables

| Table | Purpose | Important columns |
| --- | --- | --- |
| `meta` | Key/value metadata | `key`, `value` |
| `files` | One row per indexed file | `path` unique, `lang`, `size`, `mtime`, `sha256`, `indexed_at` |
| `symbols` | Classes, functions, methods, sections | `file_id`, `name`, `qualname`, `kind`, `start_line`, `end_line`, `signature`, `doc`, `code`, `is_public`, `lang` |
| `edges` | Imports and calls | `src_symbol_id`, `src_file_id`, `dst_symbol_id`, `dst_name`, `kind`, `line` |
| `memories` | Active and archived memory | `id`, `layer`, `kind`, `title`, `body`, `tags`, `confidence`, `source`, `repo`, timestamps, `uses`, `archived`, `hash`, `supersedes` |
| `symbols_fts` | FTS5 external-content index | `name`, `qualname`, `doc`, `code` |
| `memories_fts` | FTS5 memory index | `title`, `body`, `tags` |

Indexes cover file/symbol/edge lookups, memory layer, archival state, and a unique memory hash. Deleting a file cascades to its symbols and edges.

### FTS5 fallback

Symbol search first tries a prefix-query FTS5 match. If FTS5 is unavailable or returns no rows, it performs a `LIKE` scan over symbol name, qualified name, docstring, code, and file path. Results are then re-scored in Python so ranking is identical across both paths.

## Search and ranking

Search terms are extracted with `[A-Za-z0-9_$]+` and filtered to terms longer than one character. Symbol scoring:

| Signal | Weight |
| --- | ---: |
| Exact symbol name | +24 |
| Name starts with term | +12 |
| Name contains term | +8 |
| Exact qualified name | +18 |
| Qualified name contains term | +6 |
| Docstring contains term | +3 |
| Path contains term | +2 |
| Code contains term | +1 |
| Public symbol | +1.5 |
| Class/function/method kind | +0.5 |

Ties sort by shorter qualified name, then path. A snippet is a whitespace-collapsed 220-character view of the symbol body.

## Parser strategy

- Python uses `ast.parse`; on `SyntaxError` it falls back to the C-like heuristic parser.
- JavaScript/TypeScript has dedicated class, function, and arrow-function heuristics.
- Go, Rust, Java, Kotlin, C#, C/C++, Swift, Dart, Ruby, PHP, Lua, Elixir, Scala, and Shell use language-specific regular expressions for declarations, imports, and calls.
- Markdown/RST headings become `section` symbols.
- Config/markup files are indexed as text symbols.
- Code bodies are capped at `MAX_CODE_CHARS = 16,000`; file reads are capped at 512 KiB.

Call collection skips reserved words, common library noise, class/type/section symbols, and private Python calls. The resulting call graph is intentionally approximate but cheap and deterministic.

## Budget model

- Requested budget is clamped to **200–8,000**.
- Memory budget: `min(360, max(120, budget // 4))` when memory is enabled.
- Code selection limit: `budget - 140`.
- Individual snippets: `MAX_SNIPPET_CHARS = 1,200` before trimming.
- Footer records the number of symbols, used tokens, and whether trimming occurred.
- If no symbol or memory matches, a fallback message tells the agent to index or use a more concrete query.

## Concurrency

Each MCP session opens its own `Database` instance and closes it when the stdio loop ends. WAL allows readers and the index writer to coexist. SQLite's busy timeout handles short write contention. There is no cross-process cache or coordination layer.

## Failure behavior

| Failure | Behavior |
| --- | --- |
| Unreadable file | Warning in `errors`; sync continues. |
| Parser exception | Warning in `errors`; sync continues. |
| Missing FTS5 | Permanent LIKE fallback for that process. |
| Malformed JSON in a client config | Installer raises a `ValueError`; no write occurs. |
| Missing symbol | `impact` returns `None`; CLI exits 2; MCP returns `found: false`. |
| Unknown memory id | `forget` returns false; CLI exits 2. |
| Unknown MCP tool | Tool error response with `isError: true`. |
| Malformed JSON-RPC line | JSON-RPC parse error `-32700`. |
| Unknown JSON-RPC method | Error `-32601` when an id is present. |

## Security boundaries

- No network code exists in the package.
- Client installers never write credentials.
- `.mneme/` contains the database with code fragments and memories. It is sensitive.
- Backups created by the installer are full copies of existing client configs and may contain credentials that were already there.
- The MCP server accepts tool calls from the connected client. There is no additional authentication because the transport is a local process.
- SQLite files are not encrypted. Use OS-level disk protection for sensitive repositories.

## Extension points

- Add a language: update `LANG_BY_SUFFIX`, add declaration/import patterns, add a parser fixture.
- Add a client: add a target path, an entry shape, install/uninstall handling or markers, status detection, and a fixture test.
- Add an MCP tool: add a schema with annotations, implement `Runtime.call`, and test the handshake and error path.
- Change retrieval: `ContextPacker._candidates` controls seeds and expansion; `Database.search_symbols` controls lexical ranking.
- Change memory behavior: `MemoryStore.recall` and `consolidate` are isolated from storage.

The project deliberately avoids plugin discovery, background workers, and network integrations until there is a measured need. The simple, inspectable path is the feature.
