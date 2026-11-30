#!/usr/bin/env python3
"""W1 Seeded-Fault Recall Benchmark Runner for qnx_rt_lint (R03/R07/R08).

Evaluates precision and recall against bench/seeded_faults/w1/truth.json
and optionally against all 18 rules fixtures in m03_lint/fixtures/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

W1_DIR = Path(__file__).resolve().parent
KIT_ROOT = W1_DIR.parent.parent.parent
MCP_DIR = KIT_ROOT / "mcp"
if str(MCP_DIR) not in sys.path:
    sys.path.insert(0, str(MCP_DIR))

from qnx_kit_server.modules.m03_lint.tools import qnx_rt_lint  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run W1 RT seeded-fault recall benchmark")
    parser.add_argument("--include-fixtures", action="store_true", help="Also verify all 18 m03_lint fixtures")
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args()

    truth = json.loads((W1_DIR / "truth.json").read_text(encoding="utf-8"))
    tp = fp = fn = 0
    details = []

    for case in truth["cases"]:
        fpath = W1_DIR / case["path"]
        src = fpath.read_text(encoding="utf-8")
        res = qnx_rt_lint(source_code=src)
        found_rules = sorted({f["rule_id"] for f in res.get("findings", [])})
        expected = sorted(case["expected_rules"])

        if case["expect_clean"]:
            if found_rules:
                fp += len(found_rules)
                status = "FAIL_FP"
            else:
                status = "PASS"
        else:
            missing = [r for r in expected if r not in found_rules]
            tp += len(expected) - len(missing)
            fn += len(missing)
            status = "PASS" if not missing else f"FAIL_FN({missing})"

        details.append({"path": case["path"], "expected": expected, "found": found_rules, "status": status})

    if args.include_fixtures:
        fix_dir = MCP_DIR / "qnx_kit_server" / "modules" / "m03_lint" / "fixtures"
        for rule_idx in range(1, 10):
            rid = f"R0{rule_idx}"
            bad_f = fix_dir / f"r0{rule_idx}_bad.c"
            good_f = fix_dir / f"r0{rule_idx}_good.c"
            bad_rules = {f["rule_id"] for f in qnx_rt_lint(source_code=bad_f.read_text(encoding="utf-8")).get("findings", [])}
            good_rules = {f["rule_id"] for f in qnx_rt_lint(source_code=good_f.read_text(encoding="utf-8")).get("findings", [])}
            if rid in bad_rules:
                tp += 1
            else:
                fn += 1
            if rid in good_rules:
                fp += 1
            details.append({
                "path": f"fixtures/{rid}",
                "expected": [rid],
                "found_bad": sorted(bad_rules),
                "found_good": sorted(good_rules),
                "status": "PASS" if (rid in bad_rules and rid not in good_rules) else "FAIL",
            })

    recall = tp / (tp + fn) if (tp + fn) else 1.0
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    summary = {
        "benchmark": truth["benchmark"],
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "details": details,
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for d in details:
            print(f"[{d['status']}] {d['path']} expected={d['expected']} found={d.get('found', d.get('found_bad'))}")
        print(f"[W1] precision={precision:.3f} recall={recall:.3f} f1={f1:.3f} (tp={tp}, fp={fp}, fn={fn})")

    all_ok = all(d["status"] == "PASS" for d in details)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
