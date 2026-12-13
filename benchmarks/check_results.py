"""Validate committed benchmark results against the invariants CI relies on.

Exit 0 when every check passes, 1 on the first class of violation.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent / "results.json"


def fail(message: str) -> int:
    print(f"FAIL: {message}", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default=str(DEFAULT))
    args = parser.parse_args()

    try:
        data = json.loads(Path(args.path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return fail(f"cannot read results: {exc}")

    budget = data.get("budget")
    tasks = data.get("tasks") or []
    if not isinstance(budget, int) or budget <= 0:
        return fail("budget must be a positive integer")
    if not tasks:
        return fail("no tasks recorded")

    try:
        generated = dt.datetime.fromisoformat(data["generated_at"])
    except (KeyError, TypeError, ValueError):
        return fail("generated_at must be an ISO-8601 timestamp")
    if generated.tzinfo is None:
        return fail("generated_at must include a timezone")

    pack_sum = 0
    grep_sum = 0
    pack_calls = 0
    grep_calls = 0

    for task in tasks:
        label = task.get("label", "<unlabeled>")
        pack = task.get("pack_tokens")
        grep = task.get("grep_read_tokens")
        if not isinstance(pack, int) or pack <= 0:
            return fail(f"{label}: pack_tokens must be positive")
        if not isinstance(grep, int) or grep <= pack:
            return fail(f"{label}: grep baseline must exceed the pack")
        if pack > budget:
            return fail(f"{label}: pack {pack} exceeds budget {budget}")

        p_calls = task.get("pack_calls")
        g_calls = task.get("grep_read_calls")
        if not isinstance(p_calls, int) or p_calls < 1:
            return fail(f"{label}: pack_calls must be at least 1")
        if not isinstance(g_calls, int) or g_calls < p_calls:
            return fail(f"{label}: grep calls must not be fewer than pack calls")

        reported = task.get("reduction_vs_grep_pct")
        expected = (grep - pack) / grep * 100
        if not isinstance(reported, (int, float)) or abs(reported - expected) > 0.15:
            return fail(f"{label}: reduction {reported} does not match {expected:.1f}")

        pack_sum += pack
        grep_sum += grep
        pack_calls += p_calls
        grep_calls += g_calls

    summary = data.get("summary") or {}
    aggregate = (grep_sum - pack_sum) / grep_sum * 100
    if abs(summary.get("aggregate_reduction_vs_grep_pct", -1) - aggregate) > 0.15:
        return fail("aggregate reduction does not match the task sums")
    if summary.get("calls_pack") != pack_calls or summary.get("calls_grep") != grep_calls:
        return fail("summary call counts do not match the task sums")

    mean_pack = pack_sum / len(tasks)
    if abs(summary.get("mean_pack_tokens", -1) - mean_pack) > 0.15:
        return fail("mean pack tokens do not match the task values")

    for key in ("repo_tokens", "repo_files"):
        if not isinstance(data.get(key), int) or data[key] <= 0:
            return fail(f"{key} must be a positive integer")

    print(
        f"OK: {len(tasks)} tasks, pack {pack_sum} <= {budget * len(tasks)}, "
        f"{aggregate:.1f}% fewer tokens than grep+read"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
