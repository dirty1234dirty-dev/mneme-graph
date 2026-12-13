# Benchmarks

The benchmark is intentionally small, reproducible, and conservative. It measures one thing: **how many estimated tokens an agent must consume to start a task**, comparing a MnemeGraph pack against reading matched files in full.

<div align="center">
  <img src="assets/token-savings.png" alt="Measured token savings versus grep plus read" width="100%">
</div>

## Result

Corpus: the shipped `mneme_graph` package.

| Property | Value |
| --- | ---: |
| Files | 12 |
| Symbols | 140 |
| Edges | 550 |
| Whole-repository tokens | 28,203 |
| Default budget | 1,200 |
| Mean pack tokens | 1,120.3 |
| Aggregate pack tokens | 6,722 |
| Aggregate grep+read tokens | 89,880 |
| Aggregate token reduction | **92.5%** |
| Tool calls (pack / grep+read) | **6 / 35** |
| Call reduction | **82.9%** |

Per task:

| Task | Query | Pack | grep+read | Saved vs grep | Saved vs repo | Calls (pack / grep) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Context pack | `context pack token budget memory` | 1,114 | 13,429 | 91.7% | 96.1% | 1 / 7 |
| Index sync | `incremental sync changed files hash` | 1,170 | 15,110 | 92.3% | 95.9% | 1 / 6 |
| Layered memory | `layered memory dedupe consolidate layer` | 1,040 | 14,129 | 92.6% | 96.3% | 1 / 5 |
| Client install | `install MCP client config backup` | 1,086 | 8,808 | 87.7% | 96.1% | 1 / 4 |
| Impact analysis | `impact callers callees affected files` | 1,141 | 16,241 | 93.0% | 96.0% | 1 / 6 |
| Symbol search | `FTS5 search symbols fallback LIKE` | 1,171 | 22,163 | 94.7% | 95.8% | 1 / 7 |

All packs report `truncated: true`: the budget was the binding constraint, as intended. The packer dropped or trimmed candidates to stay within 1,200 tokens after links and footer.

Environment recorded in `benchmarks/results.json`:

```text
generated_at: 2026-12-13T12:34:34+00:00
python:       3.12.10
platform:     Windows-11-10.0.26200-SP0
elapsed:      0.21 s
```

## Method

The benchmark uses a temporary SQLite database and the shipped package as the corpus. It seeds six real design facts into the throwaway memory store so memory-augmented results do not depend on a developer's local database.

For each task:

1. Build one pack with `indexer.pack(query, budget=1200, include_memory=True)`.
2. Count the pack's final estimated tokens.
3. Run the same query through symbol search with `limit=14`.
4. Collect every unique file path in the hits.
5. Sum the estimated tokens of those files read **in full**. This is the grep+read proxy.
6. Cap the baseline at the whole-repository token count.
7. Count one pack call versus `1 + number_of_files` calls for search plus full reads.

The whole-repository baseline is simply the sum of every indexed file's token estimate.

### Token estimator

```python
estimate_tokens(text) = max(1, ceil(len(text) / 4))
```

This is the same rule used by the packer. It approximates English/code at roughly four characters per token. It is **not** a model-specific tokenizer count. For exact accounting, run the resulting strings through your model's tokenizer.

### Why the baseline is conservative

- The baseline reads every matched file in full, not the relevant ranges.
- A capable agent may read fewer files or use its own retrieval.
- Symbol search is used as the grep proxy, so the matched set may differ from a real `grep`/`rg` invocation.
- The corpus is small and written by the same project. Larger, messier repositories can produce different ratios.

The numbers demonstrate the mechanism and provide a reproducible regression test. They are not a universal claim.

## Reproduce

```bash
python benchmarks/run_benchmark.py
python benchmarks/render_charts.py
python benchmarks/check_results.py
```

The first command writes `benchmarks/results.json`. The second reads that file and writes `docs/assets/token-savings.svg`. The third validates the checked-in numbers and fails CI if a pack exceeds the budget or the summary no longer matches the per-task values. The checked-in PNG is rendered separately with headless Chrome:

```bash
chrome --headless=new --disable-gpu --hide-scrollbars \
  --window-size=1600,980 \
  --screenshot=docs/assets/token-savings.png \
  file:///absolute/path/to/docs/assets/token-savings.svg
```

Benchmark another repository:

```bash
python benchmarks/run_benchmark.py \
  --root /path/to/repo \
  --budget 1200 \
  --output benchmarks/my-results.json
```

`render_charts.py` always reads `benchmarks/results.json`; copy or rename a result file before rendering if you want a custom chart.

## What is measured, and what is not

Measured:

- estimated tokens of the final pack, including memory, links, and footer;
- estimated tokens of full-file reads for the matched file set;
- estimated tool calls;
- index counts and wall-clock time for the run.

Not measured:

- model answer quality;
- latency of the client, network, or model;
- tokenizer-specific counts;
- memory quality or recall precision over time;
- cost in dollars;
- performance on very large monorepos or generated code.

## Why not compare against other tools?

A head-to-head benchmark requires identical corpora, budgets, tokenizers, and task definitions. Different tools also retrieve different evidence. A misleading comparison would weaken the claim. The included benchmark isolates MnemeGraph's own mechanism and publishes the raw JSON so anyone can inspect or extend it.

If you publish a comparison, include:

- the exact corpus commit;
- the tokenizer and counting rules;
- the task prompts;
- whether the baseline reads full files or ranges;
- the number of calls;
- the budget and whether it was enforced;
- the raw outputs.

## Regression use

The benchmark is deterministic for a fixed corpus, budget, and Python tokenizer. It is suitable as a regression check for:

- pack budget enforcement (`tokens <= budget`);
- accidental whole-file inclusion;
- retrieval changes that move mean pack size abruptly;
- memory formatting changes that consume too much of the budget.

`benchmarks/results.json` is checked in for transparency. Re-running on a different Python version can update the `python` and `generated_at` fields but should not change token counts for the same corpus.
