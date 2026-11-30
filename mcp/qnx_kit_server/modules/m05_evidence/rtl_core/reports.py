"""
Standalone SVG histogram and HTML summary report generation for Module M5.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import html
from typing import Any, Dict, List, Optional, Sequence

from .model import TraceSummary


def generate_svg_histogram(
    values: Sequence[float],
    title: str = "Latency Distribution",
    unit: str = "us",
    bins: int = 15,
    width: int = 640,
    height: int = 280,
) -> str:
    """Generate a standalone SVG histogram string for a sequence of numeric values."""
    pad_l, pad_r, pad_t, pad_b = 52, 20, 36, 42
    plot_w = max(100, width - pad_l - pad_r)
    plot_h = max(60, height - pad_t - pad_b)

    if not values:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
            f'<rect width="100%" height="100%" fill="#0f172a" rx="6"/>'
            f'<text x="{width // 2}" y="{height // 2}" fill="#94a3b8" '
            f'font-family="sans-serif" font-size="14" text-anchor="middle">'
            f'{html.escape(title)} (no samples)</text></svg>'
        )

    vals = sorted(float(v) for v in values)
    lo, hi = vals[0], vals[-1]
    span = hi - lo if hi > lo else 1.0
    n_bins = max(1, bins)
    bin_w = span / n_bins
    counts = [0] * n_bins
    for v in vals:
        idx = min(n_bins - 1, int((v - lo) / bin_w))
        counts[idx] += 1

    max_count = max(counts) or 1
    bar_w = plot_w / n_bins

    bars_svg: List[str] = []
    for i, c in enumerate(counts):
        bh = (c / max_count) * plot_h
        bx = pad_l + i * bar_w
        by = pad_t + plot_h - bh
        bars_svg.append(
            f'<rect x="{bx + 1:.1f}" y="{by:.1f}" width="{max(1.0, bar_w - 2):.1f}" '
            f'height="{bh:.1f}" fill="#38bdf8" rx="2"/>'
        )

    esc_title = html.escape(title)
    esc_unit = html.escape(unit)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<rect width="100%" height="100%" fill="#0f172a" rx="6"/>'
        f'<text x="{pad_l}" y="22" fill="#f8fafc" font-family="sans-serif" '
        f'font-size="14" font-weight="bold">{esc_title} (n={len(vals)})</text>'
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" '
        f'stroke="#475569" stroke-width="1"/>'
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="#475569" stroke-width="1"/>'
        + "".join(bars_svg)
        + f'<text x="{pad_l}" y="{height - 12}" fill="#94a3b8" font-family="monospace" font-size="11">'
        f'{lo:.2f} {esc_unit}</text>'
        f'<text x="{pad_l + plot_w}" y="{height - 12}" fill="#94a3b8" font-family="monospace" '
        f'font-size="11" text-anchor="end">{hi:.2f} {esc_unit}</text>'
        f'<text x="{pad_l - 6}" y="{pad_t + 10}" fill="#94a3b8" font-family="monospace" '
        f'font-size="11" text-anchor="end">{max_count}</text>'
        f'</svg>'
    )


def generate_html_report(
    summary: TraceSummary,
    analyses: Optional[Dict[str, Any]] = None,
    rta_result: Optional[Dict[str, Any]] = None,
    budget_result: Optional[Dict[str, Any]] = None,
    title: str = "QNX Real-Time Evidence Report",
) -> str:
    """Generate a standalone HTML5 summary report with embedded SVG histogram(s)."""
    all_latencies: List[float] = []
    for t in summary.tasks:
        if t.latencies_us:
            all_latencies.extend(t.latencies_us)
        elif t.wcet_us > 0:
            all_latencies.append(t.wcet_us)

    svg_hist = generate_svg_histogram(all_latencies, title="Task Execution / Latency Distribution")

    caveat_html = ""
    if summary.timing_caveat:
        caveat_html = (
            f'<div class="caveat"><strong>Timing Grade {html.escape(summary.timing_grade)} Caveat:</strong> '
            f'{html.escape(summary.timing_caveat)}</div>'
        )

    task_rows = "".join(
        f"<tr><td>{t.tid}</td><td>{html.escape(t.name)}</td><td>{t.priority}</td>"
        f"<td>{t.period_us:.2f}</td><td>{t.wcet_us:.2f}</td><td>{t.p95_us:.2f}</td>"
        f"<td>{t.p99_us:.2f}</td><td>{t.jitter_us:.2f}</td>"
        f"<td>{t.utilization * 100:.2f}%</td><td>{t.misses}</td></tr>"
        for t in summary.tasks
    )

    rta_html = ""
    if rta_result:
        status_cls = "pass" if rta_result.get("schedulable") else "fail"
        status_txt = "SCHEDULABLE" if rta_result.get("schedulable") else "UNSCHEDULABLE"
        rta_rows = "".join(
            f"<tr><td>{html.escape(str(r.get('name')))}</td><td>{r.get('priority')}</td>"
            f"<td>{r.get('wcet_us')}</td><td>{r.get('deadline_us')}</td>"
            f"<td>{r.get('response_time_us')}</td><td>{r.get('slack_us')}</td>"
            f"<td>{'PASS' if r.get('schedulable') else 'FAIL'}</td></tr>"
            for r in rta_result.get("tasks", [])
        )
        rta_html = (
            f'<section><h2>Response Time Analysis (RTA) — '
            f'<span class="{status_cls}">{status_txt}</span></h2>'
            f'<p>Total Utilization: {rta_result.get("total_utilization", 0.0):.4f} | '
            f'Liu &amp; Layland Bound: {rta_result.get("liu_layland_bound", 0.0):.4f}</p>'
            f'<table><thead><tr><th>Task</th><th>Prio</th><th>WCET (us)</th>'
            f'<th>Deadline (us)</th><th>R_i (us)</th><th>Slack (us)</th><th>Status</th></tr></thead>'
            f'<tbody>{rta_rows}</tbody></table></section>'
        )

    budget_html = ""
    if budget_result:
        b_cls = "pass" if budget_result.get("passed") else "fail"
        b_txt = "PASS" if budget_result.get("passed") else "FAIL"
        b_rows = "".join(
            f"<tr><td>{html.escape(str(c.get('task')))}</td><td>{html.escape(str(c.get('metric')))}</td>"
            f"<td>{c.get('actual')}</td><td>{c.get('limit')}</td>"
            f"<td>{'PASS' if c.get('passed') else 'FAIL'}</td></tr>"
            for c in budget_result.get("checks", [])
        )
        budget_html = (
            f'<section><h2>Budget Compliance — <span class="{b_cls}">{b_txt}</span></h2>'
            f'<table><thead><tr><th>Task</th><th>Metric</th><th>Actual</th>'
            f'<th>Limit</th><th>Status</th></tr></thead>'
            f'<tbody>{b_rows}</tbody></table></section>'
        )

    analyses_html = ""
    if analyses:
        items = "".join(
            f"<li><strong>{html.escape(k)}</strong>: {html.escape(str({kk: vv for kk, vv in v.items() if kk not in ('histogram', 'miss_events', 'inversions', 'events')}))}</li>"
            for k, v in analyses.items()
            if isinstance(v, dict)
        )
        analyses_html = f"<section><h2>Trace Analyses</h2><ul>{items}</ul></section>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0b1120; color: #e2e8f0; margin: 24px; }}
  h1, h2 {{ color: #f8fafc; }}
  .meta {{ color: #94a3b8; margin-bottom: 16px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; background: #1e293b; color: #38bdf8; font-weight: 600; }}
  .caveat {{ background: #451a03; border-left: 4px solid #f59e0b; padding: 10px 14px; margin: 12px 0; color: #fde68a; }}
  .pass {{ color: #4ade80; }}
  .fail {{ color: #f87171; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0 24px 0; font-size: 13px; }}
  th, td {{ border: 1px solid #1e293b; padding: 6px 10px; text-align: left; }}
  th {{ background: #1e293b; color: #cbd5e1; }}
  footer {{ margin-top: 32px; font-size: 12px; color: #64748b; }}
</style>
</head>
<body>
  <h1>{html.escape(title)}</h1>
  <div class="meta">
    Events: <strong>{summary.total_events}</strong> |
    Duration: <strong>{summary.duration_us:.2f} us</strong> |
    CPUs: <strong>{html.escape(str(summary.cpus))}</strong> |
    Timing Grade: <span class="badge">Grade {html.escape(summary.timing_grade)}</span>
  </div>
  {caveat_html}
  <section>
    <h2>Latency Histogram</h2>
    {svg_hist}
  </section>
  <section>
    <h2>Task Profiles</h2>
    <table>
      <thead><tr><th>TID</th><th>Name</th><th>Prio</th><th>Period (us)</th><th>WCET (us)</th><th>p95 (us)</th><th>p99 (us)</th><th>Jitter (us)</th><th>Util</th><th>Misses</th></tr></thead>
      <tbody>{task_rows}</tbody>
    </table>
  </section>
  {rta_html}
  {budget_html}
  {analyses_html}
  <footer>QNX is a descriptor only. Not affiliated with BlackBerry/QNX.</footer>
</body>
</html>
"""
