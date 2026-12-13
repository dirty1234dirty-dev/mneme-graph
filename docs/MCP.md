# MCP server

MnemeGraph exposes its code graph and memory through a local **MCP stdio** server. Each client session starts one process; the process reads newline-delimited JSON-RPC 2.0 from stdin and writes newline-delimited JSON to stdout.

```bash
python scripts/mneme_mcp.py --root /path/to/repo
# installed package
mneme-mcp --root /path/to/repo
```

Options:

| Option | Meaning |
| --- | --- |
| `--root PATH` | Repository root. Default: `MNEME_ROOT`, nearest `.mneme/`/`.git/`, then cwd. |
| `--no-auto-sync` | Do not sync the index on tool access. |
| `--version` | Print `1.0.0` and exit. |

stdout is protocol-only. Diagnostics, if any, belong on stderr. The server does not use HTTP, SSE, WebSockets, or a network port.

## Protocol

- Transport: stdio, one JSON object per line.
- JSON-RPC version: `2.0`.
- Supported MCP versions: `2024-11-05`, `2025-03-26`, `2025-06-18`.
- Latest/preferred version: `2025-06-18`.
- Capabilities: `tools` with `listChanged: false`.
- Server name: `mneme-graph`.

On `initialize`, if the client's `protocolVersion` is one of the three supported values, the server echoes it. Otherwise it returns `2025-06-18`.

The server answers:

| Method | Behavior |
| --- | --- |
| `initialize` | Version negotiation, capabilities, server info, instructions. |
| `notifications/initialized` | Ignored notification. |
| `tools/list` | All nine tool schemas with annotations. |
| `tools/call` | Runs one tool; returns text content and structured content. |
| `ping` | Empty result. |
| `resources/list` | Empty list. |
| `prompts/list` | Empty list. |
| Unknown method with id | JSON-RPC error `-32601`. |

Malformed JSON produces error `-32700` with `id: null`. Notifications without an id are not answered.

## Initialize

Request:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"example","version":"1.0"}}}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {"tools": {"listChanged": false}},
    "serverInfo": {"name": "mneme-graph", "version": "1.0.0"},
    "instructions": "Call mneme_pack first for repository tasks. Use mneme_impact before refactors, and mneme_remember for durable decisions and project facts."
  }
}
```

## Tools

### `mneme_pack`

Build a ranked, token-budgeted pack. Call this before grepping or reading whole files.

| Input | Type | Default | Constraints |
| --- | --- | --- | --- |
| `task` | string | required | What you are trying to change or understand. |
| `budget` | integer | `1200` | 200–8,000. |
| `include_memory` | boolean | `true` | Include layered memory. |

Read-only, no open-world access.

### `mneme_search`

Search indexed symbols by name, docstring, code, or path. Returns compact hits with snippets.

| Input | Type | Default | Constraints |
| --- | --- | --- | --- |
| `query` | string | required | Search terms. |
| `limit` | integer | `10` | 1–50. |

Read-only.

### `mneme_impact`

Return callers, callees, and affected files for a symbol. Use before refactors and API changes.

| Input | Type | Default | Constraints |
| --- | --- | --- | --- |
| `symbol` | string | required | Name or qualified name. |
| `depth` | integer | `2` | 1–4. |

Read-only. A missing symbol returns text and `{"found": false}` rather than a tool error.

### `mneme_remember`

Persist a durable project fact, decision, pattern, or SOP. Duplicates merge by content hash. A decision can supersede an older memory.

| Input | Type | Default | Constraints |
| --- | --- | --- | --- |
| `title` | string | required | Short label. |
| `body` | string | required | Durable content. |
| `kind` | string | `fact` | `episode`, `fact`, `decision`, `pattern`, `sop`, `skill`. |
| `layer` | string | derived from kind | `L0`–`L3`. |
| `tags` | array of strings | `[]` | Normalized and deduped. |
| `confidence` | number | `0.8` | 0–1. |
| `source` | string | `agent` | Provenance label. |
| `supersedes` | string | `""` | Memory id to archive after create. |

Not read-only; non-destructive; idempotent by body hash.

### `mneme_recall`

Recall the most relevant memories, ordered by layer, relevance, confidence, recency, and use.

| Input | Type | Default | Constraints |
| --- | --- | --- | --- |
| `query` | string | required | Search terms. |
| `limit` | integer | `8` | 1–30. |
| `layer` | string | optional | `L0`–`L3`. |

Read-only.

### `mneme_status`

Show index size, languages, last sync, memory counts, and whether FTS and auto-sync are active. No inputs.

Read-only.

### `mneme_index`

Build or incrementally sync the graph. Normally unnecessary because tools auto-sync.

| Input | Type | Default |
| --- | --- | --- |
| `force` | boolean | `false` |

Not read-only; non-destructive; idempotent.

### `mneme_consolidate`

Merge duplicate memories and archive stale, unused, low-confidence L1 facts. No hard deletes.

| Input | Type | Default | Constraints |
| --- | --- | --- | --- |
| `older_than_days` | integer | `180` | 0–3,650. |

Not read-only; non-destructive; idempotent.

### `mneme_forget`

Archive a memory by id. The record remains available in exports.

| Input | Type | Required |
| --- | --- | --- |
| `id` | string | yes |

Not read-only; non-destructive; idempotent.

## Call example

Request:

```json
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"mneme_pack","arguments":{"task":"fix budget overflow","budget":600,"include_memory":true}}}
```

Response (abridged):

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [{"type": "text", "text": "# MnemeGraph context pack\n..."}],
    "structuredContent": {
      "text": "# MnemeGraph context pack\n...",
      "tokens": 457,
      "budget": 600,
      "repo": "repo",
      "symbols": [],
      "memories": [],
      "truncated": true
    },
    "isError": false
  }
}
```

A tool exception is reported as:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "result": {
    "content": [{"type": "text", "text": "ValueError: memory needs a title or body"}],
    "isError": true
  }
}
```

The server keeps running.

## Auto-sync

Unless disabled, the first graph operation in a session attempts an incremental sync. Subsequent operations are throttled to one sync check per second. `mneme_index` always syncs, and `force: true` re-parses every file.

Disable auto-sync when:

- the repository is on a slow or network filesystem,
- another process owns the index during a large operation,
- you want deterministic reads without any writes.

```bash
mneme-mcp --root /path/to/repo --no-auto-sync
MNEME_AUTO_SYNC=0 mneme-mcp --root /path/to/repo
```

## Client configuration

Minimal JSON shape:

```json
{
  "mcpServers": {
    "mneme-graph": {
      "command": "python",
      "args": ["/absolute/path/to/mneme-graph/scripts/mneme_mcp.py", "--root", "/absolute/path/to/repo"]
    }
  }
}
```

Installed package:

```json
{
  "mcpServers": {
    "mneme-graph": {
      "command": "python",
      "args": ["-m", "mneme_graph.mcp_server", "--root", "/absolute/path/to/repo"]
    }
  }
}
```

Use `mneme install --target ...` to generate the correct shape for each client. See [CLIENTS.md](CLIENTS.md).

## Security notes

- The transport is a local child process; there is no authentication layer beyond the client launching it.
- Any tool call from the connected client is trusted. Do not expose the stdio server through a wrapper that accepts untrusted remote input.
- The database contains code fragments and memory bodies. Protect `.mneme/mneme.db`.
- `mneme_remember` accepts arbitrary text and stores it; avoid storing secrets.
- The server has no network capability and no telemetry.
