# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project adheres to [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-13

GitHub Marketplace release: the repository now ships a composite GitHub Action that wraps the CLI, so workflows can index a repository and emit token-budgeted context packs without a separate install.

### Added

- **Composite GitHub Action** (`action.yml` at the repository root) with `command`, `query`, `budget`, `depth`, `limit`, `working-directory`, and `python-version` inputs, plus `command`, `result`, `tokens`, and `budget` outputs. Commands: `pack`, `index`, `search`, `impact`, `status`.
- **Action entry point** (`scripts/action_entry.py`) that validates inputs, rejects `working-directory` escapes, runs the CLI in-process, writes `GITHUB_OUTPUT`, and renders a Markdown job summary with the pack text or result table.
- **Action tests** (`tests/test_action_entry.py`) covering pack outputs, index/search/status/impact, validation failures, and CLI exit-code propagation, and a `Composite action self-test` CI job that runs the action twice with `uses: ./`.
- **README section** "Use as a GitHub Action" in English, Traditional Chinese, and Simplified Chinese.

### Changed

- Version bumped to 1.1.0.

## [1.0.0] - 2026-12-13

First public release of MnemeGraph: a local-first code graph, layered memory, and token-budgeted context packs for coding agents.

### Added

- **Code graph indexing** for Python (via `ast`) and heuristic parsers for JavaScript/TypeScript, Go, Rust, Java, Kotlin, C#, C/C++, Swift, Dart, Ruby, PHP, Lua, Elixir, Scala, and Shell, plus Markdown heading sections.
- **Incremental sync** based on file size and modification time, with SHA-256 hashing only when a file changes; deleted files are removed and import/call edges are re-resolved.
- **SQLite storage** at `.mneme/mneme.db` with WAL mode and FTS5 search, including a `LIKE` fallback when FTS5 is unavailable.
- **Token-budgeted context packs** that combine search hits, one-hop callers/callees, and recalled memory, and enforce `tokens <= budget` after all sections and footer are counted.
- **Layered memory** (L0 episode, L1 fact, L2 decision/pattern, L3 SOP/skill) with body-hash deduplication, recall scoring, consolidation, and archive-only `forget`.
- **MCP stdio server** with nine tools, JSON-RPC 2.0 framing, and protocol negotiation for `2024-11-05`, `2025-03-26`, and `2025-06-18`.
- **Multi-client installer** for Qoder, Claude Code, Cursor, Gemini CLI, VS Code, OpenCode, and Codex, with dry-run, backups, atomic writes, idempotency, and uninstall. Installs from a checkout use `scripts/mneme_mcp.py`; installed packages fall back to `python -m mneme_graph.mcp_server`.
- **CLI** with `index`/`sync`, `pack`, `search`, `impact`, `remember`, `recall`, `status`, `consolidate`, `forget`, `export`, `install`, `uninstall`, `mcp`, and `doctor`.
- **Benchmarks** comparing context packs against whole-file and grep+read baselines over six tasks, with reproducible results and generated charts. The aggregate measured reduction is 92.5% fewer tokens and 6 calls instead of 35.
- **Documentation**: English primary README, full Traditional and Simplified Chinese READMEs, architecture, CLI, MCP, memory, client, and benchmark guides, plus six diagrams (hero, architecture, context flow, memory layers, client integration, token savings).
- **Community files**: AGPL-3.0 license, contributing guide, Developer Certificate of Origin, Code of Conduct, security policy, issue forms, pull request template, funding metadata, and CI.

### Security

- No network calls, API keys, telemetry, or runtime dependencies.
- The installer writes only the `mneme-graph` entry (or the marked Codex block) and backs up touched configs first.
- `forget` archives records; it does not erase database bytes.

[1.1.0]: https://github.com/dirty1234dirty-dev/mneme-graph/releases/tag/v1.1.0
[1.0.0]: https://github.com/dirty1234dirty-dev/mneme-graph/releases/tag/v1.0.0
