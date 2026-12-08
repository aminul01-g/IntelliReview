"""Deterministic/heuristic evaluation against the labelled corpus.

Runs the live SecurityScanner (the same code the API uses, minus AI and
custom rules) over evaluation/cases/* and scores findings by exact
(type, line, source) match against evaluation/ground_truth.json.

AI findings are NOT evaluated here: no provider key is available in this
environment, and demo output must never be scored as analysis. Metrics
are reported per evidence tier, never blended into one accuracy number.

Usage:  .venv/bin/python evaluation/evaluate.py
Writes: evaluation/results.json
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.analyzer.detectors.scanners import SecurityScanner  # noqa: E402


def main() -> int:
    ground = json.loads((ROOT / "evaluation" / "ground_truth.json").read_text())
    scanner = SecurityScanner()
    per_tier: dict[str, dict[str, int]] = {}
    details = []

    for case in ground["cases"]:
        path = ROOT / "evaluation" / "cases" / case["file"]
        code = path.read_text()
        found = scanner.scan(code, case["file"], case["language"])
        expected_keys = {(e["type"], e["line"], e["source"]) for e in case["expected"]}
        matched_keys = set()
        case_details = []
        for f in found:
            key = (f["type"], f["line"], f.get("source", "heuristic"))
            tier = f.get("source", "heuristic")
            stats = per_tier.setdefault(tier, {"tp": 0, "fp": 0, "fn": 0})
            if key in expected_keys and key not in matched_keys:
                stats["tp"] += 1
                matched_keys.add(key)
                case_details.append({"finding": f"{key[0]}@{key[1]}", "result": "TP"})
            else:
                stats["fp"] += 1
                case_details.append({"finding": f"{key[0]}@{key[1]}", "result": "FP"})
        for e in case["expected"]:
            key = (e["type"], e["line"], e["source"])
            if key not in matched_keys:
                per_tier.setdefault(e["source"], {"tp": 0, "fp": 0, "fn": 0})["fn"] += 1
                case_details.append({"finding": f"{key[0]}@{key[1]}", "result": "FN"})
        details.append({"file": case["file"], "language": case["language"], "details": case_details})

    summary = {}
    for tier, s in sorted(per_tier.items()):
        tp, fp, fn = s["tp"], s["fp"], s["fn"]
        precision = tp / (tp + fp) if (tp + fp) else 1.0
        recall = tp / (tp + fn) if (tp + fn) else 1.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        summary[tier] = {**s, "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}

    results = {
        "method": "SecurityScanner over labelled corpus; exact (type,line,source) match; AI excluded (no provider key; demo output unscored)",
        "corpus_cases": len(ground["cases"]),
        "per_tier": summary,
        "cases": details,
    }
    out = ROOT / "evaluation" / "results.json"
    out.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
