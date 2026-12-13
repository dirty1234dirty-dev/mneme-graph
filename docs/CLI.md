# CLI reference

The CLI opens the index on demand, runs one command, and closes the database. It has no daemon and no shell integration.

```bash
python -m mneme_graph <command> [options]
# or, after `pip install .`
mneme <command> [options]
```

## Global options

```text
--root PATH     Repository root. Default: MNEME_ROOT, then the nearest parent
                containing .mneme/ or .git/, then the current directory.
--version       Print 1.0.0 and exit.
```

`--root` must appear **before** the subcommand:

```bash
mneme --root /path/to/repo pack "fix the cache key" --json
```

## Commands

### `index` / `sync`

```bash
mneme index [--force] [--json]
mneme sync [--json]
```

Builds or incrementally syncs the graph. `sync` is an alias. `--force` re-parses every file.

Human output:

```text
Indexed 3 file(s), 9 unchanged, removed 0 in 0.041s
Files 12 | symbols 140 | edges 550
```

JSON output:

```json
{
  "root": "/absolute/repo",
  "repo": "repo",
  "scanned": 12,
  "indexed": 3,
  "unchanged": 9,
  "removed": 0,
  "resolved_edges": 550,
  "errors": [],
  "seconds": 0.041,
  "counts": {
    "files": 12,
    "symbols": 140,
    "edges": 550,
    "call_edges": 480,
    "import_edges": 70,
    "memories": 0,
    "archived_memories": 0
  }
}
```

Exit code: `0` on success, including syncs with per-file parser warnings.

### `pack`

```bash
mneme pack TASK... [--budget 1200] [--no-memory] [--json]
```

Joins all positional words into one task, auto-syncs if enabled, recalls memory, and builds a pack. The budget is clamped to 200–8,000.

```bash
mneme pack "Fix budget overflow in ContextPacker.pack" --budget 600
mneme pack "where are MCP tools registered" --no-memory --json
```

JSON shape:

```json
{
  "text": "# MnemeGraph context pack\n...",
  "tokens": 457,
  "budget": 600,
  "repo": "mneme-graph",
  "symbols": [
    {
      "id": 42,
      "name": "ContextPacker",
      "qualname": "ContextPacker",
      "kind": "class",
      "path": "mneme_graph/packer.py",
      "start_line": 15,
      "end_line": 191,
      "score": 30.0,
      "tokens": 310
    }
  ],
  "memories": [],
  "truncated": true
}
```

The final `tokens` value is measured after graph links and the footer are appended and is always `<= budget`.

Exit code: `0`. A missing index is handled by an automatic sync unless `MNEME_AUTO_SYNC=0`; if nothing matches, the pack contains a fallback instruction.

### `search`

```bash
mneme search QUERY [--limit 10] [--json]
```

Human output is one line per hit:

```text
mneme_graph/packer.py:15  ContextPacker (class, 30.0)
```

JSON is an array of symbol dictionaries. Common keys: `id`, `name`, `qualname`, `kind`, `start_line`, `end_line`, `signature`, `doc`, `code`, `is_public`, `lang`, `file_path`, `file_lang`, `score`, `snippet`.

Exit code: `0`, including zero hits.

### `impact`

```bash
mneme impact SYMBOL [--depth 2] [--json]
```

Resolves a symbol by name or qualified name, then walks call edges both directions. Depth is clamped to 1–4.

```text
Impact: ContextPacker (mneme_graph/packer.py:15)
Affected files: 3
- mneme_graph/graph.py
- mneme_graph/mcp_server.py
- mneme_graph/packer.py
Callers:
- Indexer.pack (mneme_graph/graph.py:239) depth 1
```

JSON shape:

```json
{
  "root": {
    "name": "ContextPacker",
    "qualname": "ContextPacker",
    "kind": "class",
    "path": "mneme_graph/packer.py",
    "line": 15
  },
  "callers": [
    {"id": 12, "name": "pack", "qualname": "Indexer.pack", "kind": "method",
     "path": "mneme_graph/graph.py", "line": 239, "depth": 1, "direction": "caller"}
  ],
  "callees": [],
  "affected_files": ["mneme_graph/graph.py", "mneme_graph/packer.py"],
  "depth": 2
}
```

Exit codes: `0` found, `2` symbol not found.

### `remember`

```bash
mneme remember --title TITLE --body BODY
  [--kind fact|episode|decision|pattern|sop|skill]
  [--layer L0|L1|L2|L3]
  [--tags tag1,tag2]
  [--confidence 0.8]
  [--source cli]
  [--supersedes mem_id]
  [--json]
```

Layer defaults from kind: `episode → L0`, `fact → L1`, `decision`/`pattern → L2`, `sop`/`skill → L3`. Confidence is clamped to 0–1.

An exact body-hash match merges tags, source, confidence, and the longer title/body. `--supersedes` archives the referenced memory after a successful create. JSON returns the full memory record.

Human output:

```text
created mem_4f2c1a9b7d31 (L2/decision)
```

Exit code: `0`.

### `recall`

```bash
mneme recall QUERY [--limit 8] [--layer L0|L1|L2|L3] [--json]
```

Human output is formatted Markdown with a 1,600-token cap. JSON returns an array of memory dictionaries with `score` and `tokens` added.

Exit code: `0`, including zero matches.

### `status`

```bash
mneme status [--json]
```

Both modes print indented JSON (the non-`--json` path is currently identical). The payload includes index counts, languages, database size, last sync age, FTS/auto-sync flags, and memory statistics.

```json
{
  "version": "1.0.0",
  "root": "/absolute/repo",
  "repo": "repo",
  "indexed": true,
  "counts": {"files": 12, "symbols": 140, "edges": 550, "call_edges": 480,
             "import_edges": 70, "memories": 3, "archived_memories": 0},
  "languages": {"python": 11, "markdown": 1},
  "db_bytes": 229376,
  "last_sync": 1765620000.0,
  "age_seconds": 12.4,
  "fts": true,
  "auto_sync": true,
  "memory": {"active": 3, "by_layer": {"L2": 2, "L1": 1},
             "by_kind": {"decision": 2, "fact": 1}, "bytes": 812}
}
```

### `consolidate`

```bash
mneme consolidate [--older-than-days 180] [--json]
```

Merges duplicate titles within the same layer and kind, archives the losers, then archives stale L1 facts.

```json
{
  "active_before": 9,
  "merged": 2,
  "archived_stale": 1,
  "active_after": 4,
  "archived_ids": ["mem_...", "mem_..."]
}
```

`active_after` is the number of non-archived memories after the operation. Exit code: `0`.

### `forget`

```bash
mneme forget ID
```

Sets `archived=1`. The record remains in exports.

Exit codes: `0` archived, `2` memory not found.

### `export`

```bash
mneme export [--output FILE]
```

Writes a JSON array of all memories, including archived records. Without `--output`, prints to stdout.

Exit code: `0`.

### `install`

```bash
mneme install --target TARGET
  [--scope user|project]
  [--path FILE]
  [--server-root REPO]
  [--dry-run]
  [--json]
```

Targets: `qoder`, `claude`, `cursor`, `gemini`, `vscode`, `opencode`, `codex`, `all`.

- `--scope user` (default) uses the home-directory config.
- `--scope project` uses the current working directory's local config.
- `--path` overrides both.
- `--server-root` adds `--root REPO` to the MCP server args, pinning it to one repository.
- `--dry-run` reports the action and generated entry without writing.
- `--target all` installs into clients whose config already exists; it skips absent clients. With `--dry-run`, every target is reported.

Human output:

```text
qoder: created -> C:\Users\you\.qoder\settings.json
backup: C:\Users\you\.qoder\settings.json.mneme-bak-20261213-120000
```

Exit code: `0` on success. Invalid targets are rejected by argparse (exit `2`). Malformed client JSON raises an error rather than overwriting the file.

### `uninstall`

```bash
mneme uninstall --target TARGET [--scope user|project] [--path FILE] [--dry-run] [--json]
```

Removes only the `mneme-graph` entry (or marked Codex block), creates a backup, and never removes the whole client file.

### `mcp`

```bash
mneme mcp [--no-auto-sync]
```

Runs the stdio server in the foreground. stdout is reserved for JSON-RPC frames; do not print logs there.

Exit code: `0` when stdin closes.

### `doctor`

```bash
mneme doctor [--scope user|project] [--json]
```

Prints index status, memory stats, client config detection, and the package path. The non-`--json` path prints the same JSON payload.

## Environment variables

| Variable | Effect |
| --- | --- |
| `MNEME_ROOT` | Repository root when `--root` is absent. |
| `MNEME_AUTO_SYNC` | `0`, `false`, `no`, or `off` disables automatic sync. Default enabled. |

## Exit codes

| Code | Meaning |
| ---: | --- |
| `0` | Success. |
| `2` | Symbol or memory id not found; argparse usage error. |
| `1` | Unexpected path reached in dispatch (should not occur for valid commands). |

Parser warnings do not change the exit code. A sync that skips a broken file still succeeds.

## Practical notes

- The CLI creates `.mneme/` on first use. Add it to backups or exclude it deliberately; it contains code fragments.
- Use `--json` when an agent or script needs a stable shape. Human output is for people and may change.
- `pack` and the MCP tool share the same packer. The only differences are transport and default formatting.
- The index is repository-local. Running from a subdirectory resolves to the nearest parent with `.mneme/` or `.git/`; use `--root` to override.
