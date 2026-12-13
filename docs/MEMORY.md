# Memory model

MnemeGraph keeps a project memory next to its code graph. The goal is not to store every message; it is to keep durable evidence that changes how the next task is approached.

<div align="center">
  <img src="assets/memory-layers.png" alt="Four memory layers and lifecycle" width="100%">
</div>

## Layers and kinds

| Layer | Kind(s) | Weight | Intended content |
| --- | --- | ---: | --- |
| `L3` | `sop`, `skill` | 4.0 | A procedure the agent should execute the same way every time. |
| `L2` | `decision`, `pattern` | 3.2 | Why the codebase is the way it is: tradeoffs, conventions, architecture choices. |
| `L1` | `fact` | 2.0 | Durable truths: paths, versions, invariants, owners, external constraints. |
| `L0` | `episode` | 1.0 | A compressed event with enough evidence to drill back down. |

When `layer` is omitted, it is derived from `kind`:

```text
episode             -> L0
fact                -> L1
decision, pattern   -> L2
sop, skill          -> L3
```

An explicit layer is allowed but should remain consistent with the kind.

## Record fields

| Field | Meaning |
| --- | --- |
| `id` | `mem_<first 12 hex chars of sha256(normalized body)>`. Stable and content-derived. |
| `layer` | `L0`–`L3`. |
| `kind` | `episode`, `fact`, `decision`, `pattern`, `sop`, `skill`. |
| `title` | Human label, trimmed to 240 characters. Falls back to the first line of the body. |
| `body` | Full durable content. |
| `tags` | Comma-separated normalized tags, deduped in insertion order. |
| `confidence` | Clamped to 0–1. Default 0.8. |
| `source` | Provenance, e.g. `agent`, `cli`, `review`, or a file reference. |
| `repo` | Repository label at write time. |
| `created_at`, `updated_at` | Unix timestamps. |
| `last_used`, `uses` | Updated when a memory is included in a pack. |
| `archived` | `0` active, `1` archived. |
| `hash` | SHA-256 of the normalized body (or title when body is empty). Unique. |
| `supersedes` | Optional id that this record replaces. |

The id and hash are derived from the **normalized body** (whitespace collapsed, trimmed, lowercased), not the title. Two records with the same body but different titles merge.

## Remember flow

```
title/body trim
  → require at least one
  → derive title from body if missing
  → normalize kind and layer
  → clamp confidence
  → digest = sha256(normalize(body or title))
  → existing row with same digest?
       yes: merge tags, longer title/body, max confidence, union source,
            clear archived, update layer/kind/time
       no:  insert mem_<hash12>
  → if supersedes: archive that id with a reason in source
```

Merging is intentionally simple:

- tags are unioned and normalized;
- the longer title and body win;
- confidence becomes the maximum;
- sources are joined without duplicates;
- the record is un-archived if it had been forgotten;
- `updated_at` is refreshed.

An exact duplicate is therefore idempotent. It does not create a second row, and it does not over-count uses.

## Recall scoring

Recall loads active memories (optionally filtered by layer), extracts terms with `[A-Za-z0-9_$\u4e00-\u9fff]+`, and scores each record:

```text
score = layer_weight
      + confidence * 2
      + 9 * (term in title)
      + 6 * (term in tags)
      + 2 * (term in body)
      + 12 if normalized query == normalized title
      + max(0, 2.5 - age_days / 45)
      + min(2.5, log(1 + uses))
      + layer_weight again if the query has no terms
```

Ties sort by newer `updated_at`. The top N are returned with `score` and an estimated `tokens` value.

Consequences:

- Higher layers outrank lower ones at equal relevance.
- A title match is much stronger than a body match.
- Recency decays over roughly 45 days and then contributes zero.
- Use count has diminishing returns and caps at +2.5.
- A term-less query still works; it falls back to layer weight and recency.

`recall` does not increment `uses`. A memory is touched only when it is actually included in a pack.

## Memory inside a pack

When memory is enabled:

```text
memory_budget = min(360, max(120, budget // 4))
```

For the default 1,200-token budget this is 300 tokens. `format_memories` adds each memory title and up to 500 characters of body, stopping when the memory budget would be exceeded. Memories that are formatted into the pack are touched (`uses += 1`, `last_used = now`).

The code packer reserves a further 140 tokens for graph links and the footer, so the final pack remains under the requested budget.

## Consolidation

`consolidate(older_than_days=180)` performs two operations.

### 1. Merge duplicate titles

Group by `(layer, kind, normalized title)`. For each group with two or more records:

- sort by confidence, uses, body length, then update time;
- keep the strongest record;
- concatenate unique bodies with `\n\n---\n\n`, capped at 8,000 characters;
- union tags and sources;
- take the maximum confidence;
- archive the other records with a reason in `source`.

This catches duplicates that have different bodies and therefore different hashes.

### 2. Archive stale facts

An active record becomes archived when **all** apply:

- layer is `L1`;
- `uses == 0`;
- `confidence < 0.7`;
- age since `updated_at` is greater than `older_than_days` (default 180).

`older_than_days=0` disables the stale pass. Merging still runs.

The result reports `active_before`, `merged`, `archived_stale`, `active_after`, and the ids archived by merging.

## Archive, never hard-delete

`forget(id)` sets `archived=1` and appends `| <reason>` to `source`. The record is excluded from recall, stats, and counts, but `export` includes it.

This is deliberate:

- a bad automation can be inspected rather than silently destroying knowledge;
- superseded decisions remain auditable;
- exports remain a complete history.

If you need physical erasure, delete `.mneme/mneme.db` or run your own SQL against the `memories` table. There is no CLI command that hard-deletes a single record.

## Stats and export

`stats()` returns:

```json
{
  "active": 4,
  "by_layer": {"L2": 2, "L1": 2},
  "by_kind": {"decision": 1, "pattern": 1, "fact": 2},
  "bytes": 1204
}
```

`export()` returns every record, including archived ones, as a JSON array. Fields are the record fields above.

## Privacy

- Memory bodies are stored verbatim in SQLite.
- `.mneme/` is gitignored, but it is not encrypted.
- Do not store credentials, personal data, or customer material in memory.
- Backups created by the client installer are separate from the database and may contain secrets from the client's existing config.
- `forget` is archival, not cryptographic erasure.

## Limits

- Recall is lexical, not semantic. Paraphrases without shared terms may be missed.
- CJK and ASCII terms are tokenized by the simple regex above; there is no stemming, synonym expansion, or language model.
- Consolidation is title-based. Two differently titled records that say the same thing will not merge automatically.
- Memory is scoped by repository root only. There is no per-user or per-client namespace.
- There is no automatic promotion from L0 to L1/L2/L3. Promotion is an explicit `remember` decision, which keeps the model predictable.
