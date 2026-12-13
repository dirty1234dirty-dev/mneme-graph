# Contributing to MnemeGraph

Thanks for taking the time to improve the project. MnemeGraph prefers small, inspectable changes with tests over broad rewrites.

## Before you start

- Read [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and [SECURITY.md](SECURITY.md).
- For a large feature, open an issue first so the design can be discussed.
- Do not include code copied from another project unless its license is compatible with AGPL-3.0 and the provenance is documented.
- Do not commit secrets, personal data, `.mneme/` databases, or `*.mneme-bak-*` backups.

## Development setup

Requirements: Python 3.9 or newer. MnemeGraph has no runtime dependencies.

```bash
git clone https://github.com/dirty1234dirty-dev/mneme-graph.git
cd mneme-graph
python -m unittest discover -s tests -v
```

Optional editable install:

```bash
python -m pip install -e .
mneme --version
```

The package must keep working from a plain checkout with `python -m mneme_graph` and `python scripts/mneme_mcp.py`.

## What to test

Run the full suite before opening a pull request:

```bash
python -m unittest discover -s tests -v
```

The suite covers:

- config/language/ignore behavior;
- Python, JavaScript/TypeScript, Go, Rust, Java, and Markdown parsing;
- incremental sync and deletion;
- search, pack budget enforcement, and memory inclusion;
- MCP handshake, tool calls, and errors;
- installer JSON/TOML shapes, backups, idempotency, dry-run, and uninstall;
- CLI end-to-end commands and exit codes.

Add a regression test for every bug fix. Prefer a minimal fixture over a large repository.

## Compatibility rules

- Support Python **3.9+**. Avoid syntax or standard-library APIs that require 3.10+ at runtime.
- Keep the runtime dependency list empty.
- Keep the MCP server stdio-only. Do not add a required network service.
- Preserve the `estimate_tokens` rule (`ceil(chars / 4)`) unless a benchmark and documentation update accompany the change.
- Preserve the final pack invariant: `result.tokens <= result.budget`.
- Preserve archive-only memory semantics. Do not add a hard-delete path without an explicit design discussion.

## Parser changes

For a new language or a parser edge case:

1. Add the suffix to `LANG_BY_SUFFIX` if needed.
2. Add declaration/import/call patterns.
3. Add a fixture under `tests/` using `tests.support.Repo`.
4. Assert symbol names, kinds, line ranges, imports, and at least one call edge.
5. Run the full suite.

Heuristic parsers should fail soft. A malformed file must not abort the index.

## Client adapter changes

For a new client or a changed config shape:

1. Add the target path for user and project scope.
2. Add the entry shape and parent key.
3. Implement install, uninstall, and status detection.
4. Add a test that writes, reads back, updates, and removes the entry.
5. Update [docs/CLIENTS.md](docs/CLIENTS.md) and the README client table.
6. State clearly whether the shape was validated only by a fixture or also by launching the client.

## Benchmark changes

If retrieval or packing changes:

```bash
python benchmarks/run_benchmark.py
python benchmarks/render_charts.py
```

Commit `benchmarks/results.json` when the measured numbers change. Explain the cause in the pull request. Do not tune the corpus only to improve the headline number.

If you add a corpus or task, document:

- the public commit or source;
- the budget;
- the token counting rule;
- whether the baseline reads full files or ranges;
- the number of calls.

## Documentation changes

- English is the primary README. Keep the Traditional and Simplified Chinese READMEs in sync when behavior changes.
- Commands and paths must be copy-pasteable.
- Do not claim a measured result that is not in `benchmarks/results.json`.
- Note limitations and security impact, not only benefits.
- Use relative links for repository files.

## Commit sign-off

This repository requires a Developer Certificate of Origin sign-off on web-based commits and asks for it on all commits.

Every commit must include:

```text
Signed-off-by: Your Name <your-email@example.com>
```

Use `git commit -s` to add it automatically. By signing off, you certify the [Developer Certificate of Origin 1.1](DCO).

Do not use `--no-verify` to bypass hooks or checks. Fix the underlying issue.

## Pull request checklist

- [ ] The change is focused and described in the PR.
- [ ] Tests pass on Python 3.9 and a current Python.
- [ ] New behavior has a regression test.
- [ ] No secrets, databases, or backups are included.
- [ ] Documentation is updated, including Chinese READMEs when user-facing behavior changes.
- [ ] The final pack budget invariant still holds.
- [ ] The commit has `Signed-off-by:`.
- [ ] Security implications are stated.

## Review expectations

Maintainers may ask for a smaller scope, a fixture, a benchmark update, or clearer documentation. Review is about keeping the local-first and zero-dependency guarantees intact, not about style preference.

## License

By contributing, you agree that your contribution is licensed under the GNU Affero General Public License v3.0 or later.
