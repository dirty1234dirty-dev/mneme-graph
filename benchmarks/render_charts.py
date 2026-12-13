#!/usr/bin/env python3
"""Render docs/assets/token-savings.svg from benchmarks/results.json."""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results.json"
OUTPUT = ROOT / "docs" / "assets" / "token-savings.svg"

BG = "#090f1e"
CARD = "#101a30"
GRID = "#22304d"
TEXT = "#eef4ff"
MUTED = "#8fa2c4"
TEAL = "#48e0bf"
AMBER = "#ffb86b"
VIOLET = "#9b8cff"
RED = "#ff7a90"


def fmt(value: int) -> str:
    return f"{value:,}"


def main() -> int:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    summary = data["summary"]
    repo_tokens = data["repo_tokens"]
    generated = data["generated_at"][:10]

    width, height = 1600, 980
    left, right, top = 420, 1400, 270
    row_h = 92
    xmin, xmax = 500.0, 40000.0

    def x_for(value: float) -> float:
        value = max(xmin, min(xmax, value))
        return left + (math.log10(value) - math.log10(xmin)) / (
            math.log10(xmax) - math.log10(xmin)
        ) * (right - left)

    rows = []
    for index, task in enumerate(tasks):
        y = top + index * row_h
        grep_x = x_for(task["grep_read_tokens"])
        pack_x = x_for(task["pack_tokens"])
        reduced = task["reduction_vs_grep_pct"]
        rows.append(
            f'<g>'
            f'<text x="70" y="{y + 4}" class="task">{escape(task["label"].title())}</text>'
            f'<text x="70" y="{y + 28}" class="query">{escape(task["query"])}</text>'
            f'<line x1="{grep_x:.1f}" y1="{y}" x2="{pack_x:.1f}" y2="{y}" class="link"/>'
            f'<circle cx="{grep_x:.1f}" cy="{y}" r="10" fill="{AMBER}" fill-opacity="0.16"/>'
            f'<circle cx="{grep_x:.1f}" cy="{y}" r="5.5" fill="{AMBER}"/>'
            f'<circle cx="{pack_x:.1f}" cy="{y}" r="5.5" fill="{TEAL}"/>'
            f'<text x="{grep_x:.1f}" y="{y - 18}" class="value amber" text-anchor="middle">{fmt(task["grep_read_tokens"])}</text>'
            f'<text x="{pack_x:.1f}" y="{y + 34}" class="value teal" text-anchor="middle">{fmt(task["pack_tokens"])}</text>'
            f'<rect x="1444" y="{y - 25}" width="104" height="50" rx="13" class="badge"/>'
            f'<text x="1496" y="{y + 4}" class="saved" text-anchor="middle">{reduced}%</text>'
            f'<text x="1496" y="{y + 20}" class="savednote" text-anchor="middle">fewer vs grep</text>'
            f'</g>'
        )

    ticks = []
    for tick in (1000, 2000, 5000, 10000, 20000):
        x = x_for(tick)
        ticks.append(
            f'<line x1="{x:.1f}" y1="{top - 50}" x2="{x:.1f}" y2="{top + len(tasks) * row_h - 30}" class="grid"/>'
            f'<text x="{x:.1f}" y="{top + len(tasks) * row_h + 4}" class="tick" text-anchor="middle">{fmt(tick)}</text>'
        )

    repo_x = x_for(repo_tokens)
    graph_top = top - 50
    graph_bottom = top + len(tasks) * row_h - 30

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Measured MnemeGraph token savings">
'''
    svg += f'''
<style>
  .title {{ font: 700 54px/1.1 Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {TEXT}; letter-spacing: -1.2px; }}
  .subtitle {{ font: 400 19px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {MUTED}; }}
  .eyebrow {{ font: 600 13px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {TEAL}; letter-spacing: 2.4px; }}
  .task {{ font: 600 20px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {TEXT}; }}
  .query {{ font: 400 12px ui-monospace, SFMono-Regular, Consolas, monospace; fill: {MUTED}; }}
  .value {{ font: 600 13px ui-monospace, SFMono-Regular, Consolas, monospace; }}
  .amber {{ fill: {AMBER}; }}
  .teal {{ fill: {TEAL}; }}
  .saved {{ font: 700 18px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {TEAL}; }}
  .savednote {{ font: 400 9px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {MUTED}; letter-spacing: .2px; }}
  .badge {{ fill: {TEAL}; fill-opacity: .10; stroke: {TEAL}; stroke-opacity: .35; }}
  .grid {{ stroke: {GRID}; stroke-width: 1; }}
  .tick {{ font: 500 12px ui-monospace, SFMono-Regular, Consolas, monospace; fill: {MUTED}; }}
  .link {{ stroke: {TEAL}; stroke-width: 2; stroke-opacity: .55; stroke-dasharray: 4 5; }}
  .legend {{ font: 500 14px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {MUTED}; }}
  .footer {{ font: 500 15px Inter, "Segoe UI", Helvetica, Arial, sans-serif; fill: {MUTED}; }}
  .footer b {{ fill: {TEXT}; }}
</style>
<rect width="{width}" height="{height}" fill="{BG}"/>
<defs>
  <radialGradient id="glow" cx="50%" cy="0%" r="80%">
    <stop offset="0" stop-color="#17325a" stop-opacity=".75"/>
    <stop offset="1" stop-color="{BG}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="accent" x1="0" x2="1">
    <stop offset="0" stop-color="{TEAL}"/>
    <stop offset="1" stop-color="{VIOLET}"/>
  </linearGradient>
</defs>
<rect width="{width}" height="{height}" fill="url(#glow)"/>
<rect x="48" y="42" width="{width - 96}" height="{height - 84}" rx="30" fill="{CARD}" stroke="#1d2c49"/>

<text x="78" y="112" class="eyebrow">MEASURED, NOT ESTIMATED</text>
<text x="78" y="172" class="title">Surgical context, {summary["aggregate_reduction_vs_grep_pct"]:.1f}% fewer tokens</text>
<text x="78" y="207" class="subtitle">One MnemeGraph pack versus grepping and reading every matched file in full.</text>

<g transform="translate(1010,100)">
  <circle cx="10" cy="0" r="6" fill="{AMBER}"/><text x="28" y="5" class="legend">grep + read</text>
  <circle cx="178" cy="0" r="6" fill="{TEAL}"/><text x="196" y="5" class="legend">MnemeGraph pack</text>
  <line x1="390" y1="0" x2="414" y2="0" stroke="{MUTED}" stroke-width="2" stroke-dasharray="4 4"/>
  <text x="426" y="5" class="legend">whole repo</text>
</g>

<rect x="78" y="228" width="306" height="34" rx="10" fill="#0d172b" stroke="#233657"/>
<text x="94" y="250" class="tick">corpus: {data["repo_files"]} files · {data["index"]["symbols"]} symbols</text>
<text x="1450" y="250" class="tick" text-anchor="end">log scale · tokens = ceil(chars / 4)</text>

{''.join(ticks)}
<line x1="{repo_x:.1f}" y1="{graph_top}" x2="{repo_x:.1f}" y2="{graph_bottom}" stroke="{MUTED}" stroke-width="2" stroke-dasharray="5 6" stroke-opacity=".7"/>
<rect x="{repo_x - 66:.1f}" y="{graph_top - 40}" width="132" height="27" rx="9" fill="#0d172b" stroke="#2a3b5c"/>
<text x="{repo_x:.1f}" y="{graph_top - 22}" class="tick" text-anchor="middle">repo {fmt(repo_tokens)}</text>

{''.join(rows)}

<text x="70" y="{top + len(tasks) * row_h + 4}" class="tick">tokens</text>
<line x1="78" y1="{height - 118}" x2="{width - 78}" y2="{height - 118}" stroke="{GRID}"/>
<text x="100" y="{height - 82}" class="footer">Aggregate: <tspan fill="{TEAL}" font-weight="700">{summary["aggregate_reduction_vs_grep_pct"]}% fewer tokens</tspan> and <tspan fill="{TEAL}" font-weight="700">{summary["call_reduction_pct"]}% fewer tool calls</tspan> ({summary["calls_pack"]} vs {summary["calls_grep"]}).</text>
<text x="100" y="{height - 56}" class="footer">Mean pack: <tspan fill="{TEXT}" font-weight="700">{fmt(int(round(summary["mean_pack_tokens"])))} tokens</tspan> · budget 1,200 · generated {generated} · Python {data["python"]} · <tspan fill="{TEAL}">github.com/dirty1234dirty-dev/mneme-graph</tspan></text>
<rect x="78" y="{height - 108}" width="6" height="56" rx="3" fill="url(#accent)"/>
</svg>
'''
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
