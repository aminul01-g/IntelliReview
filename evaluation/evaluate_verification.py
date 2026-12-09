"""Effectiveness study for the dataflow-lite verifier (experimental I11).

For every labelled case, obtain a finding (from the live scanner when it
fires, otherwise a synthetic direct call) and compare the verifier's status
against the expected status. Reports:

- status agreement overall and per expected status,
- the false-positive-reduction proxy: share of *scanner-fired* verifiable
  findings stamped ``sanitized``/``unconfirmed`` (i.e. pattern matches the
  flow check does not support) — a policy *could* demote these, but no such
  policy ships in the analyze pipeline today; this study measures the signal,
  it does not claim a deployed reduction,
- verifier latency over the corpus,
- agreement grouped by the verdict's categorical ``evidence_strength``
  (presentation label only — with 11 checks this is a grouping, not a
  calibration estimate; no ECE is computed or claimed).

Usage:  .venv/bin/python evaluation/evaluate_verification.py
Writes: evaluation/verification_results.json
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.analyzer.detectors.scanners import SecurityScanner
from backend.analyzer.detectors.verification import verify_finding


def main() -> int:
    ground = json.loads((ROOT / "evaluation" / "verification_ground_truth.json").read_text())
    scanner = SecurityScanner()
    details = []
    total = 0
    agreed = 0
    per_status: dict[str, dict[str, int]] = {}
    per_strength: dict[str, dict[str, int]] = {}
    scanner_fired = 0
    scanner_unsupported = 0  # sanitized or unconfirmed among scanner findings
    started = time.perf_counter()

    for case in ground["cases"]:
        path = ROOT / "evaluation" / "cases" / case["file"]
        code = path.read_text()
        scanned = scanner.scan(code, case["file"], case["language"])
        for expected in case["expected"]:
            total += 1
            via = case["via"]
            if via == "scanner":
                match = next(
                    (f for f in scanned if f["type"] == expected["type"] and f["line"] == expected["line"]),
                    None,
                )
                if match is None:
                    verdict = {"status": "scanner-missed", "explanation": "Scanner did not fire on labelled line"}
                else:
                    scanner_fired += 1
                    verdict = verify_finding(code, case["language"], match) or {"status": "none"}
                    if verdict["status"] in {"sanitized", "unconfirmed"}:
                        scanner_unsupported += 1
            else:
                verdict = verify_finding(
                    code, case["language"], {"type": expected["type"], "line": expected["line"]}
                ) or {"status": "none"}
            got = verdict.get("status")
            is_agree = got == expected["status"]
            agreed += 1 if is_agree else 0
            bucket = per_status.setdefault(expected["status"], {"expected": 0, "agreed": 0})
            bucket["expected"] += 1
            bucket["agreed"] += 1 if is_agree else 0
            strength = verdict.get("evidence_strength") or "none"
            strength_bucket = per_strength.setdefault(strength, {"checks": 0, "agreed": 0})
            strength_bucket["checks"] += 1
            strength_bucket["agreed"] += 1 if is_agree else 0
            details.append({
                "file": case["file"], "type": expected["type"], "line": expected["line"],
                "via": via, "expectedStatus": expected["status"], "gotStatus": got,
                "evidenceStrength": strength,
                "agree": is_agree, "explanation": verdict.get("explanation"),
            })

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    results = {
        "method": "verify_finding status vs hand-labelled expectation; scanner-fired subset reported separately",
        "corpus_cases": len(ground["cases"]),
        "checks": total,
        "agreement": round(agreed / total, 3) if total else 0.0,
        "per_expected_status": per_status,
        "per_evidence_strength": per_strength,
        "evidence_strength_note": (
            "Categorical method-strength label, not a calibrated probability; "
            "corpus is too small for calibration (ECE) estimation."
        ),
        "scanner_fired_checks": scanner_fired,
        "scanner_findings_without_flow_support": scanner_unsupported,
        "scanner_unsupported_share": round(scanner_unsupported / scanner_fired, 3) if scanner_fired else 0.0,
        "verifier_wall_time_ms_for_corpus": elapsed_ms,
        "details": details,
    }
    out = ROOT / "evaluation" / "verification_results.json"
    out.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
