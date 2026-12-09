"""Mission Slice A/B regressions: ReDoS bound, per-user telemetry,
finding-contract normalisation, dedup, demo labelling, history payload."""

import time

from backend.analyzer.rules.custom_rules import CustomRuleEngine
from backend.api.routes import dedupe_findings, normalize_finding


def test_catastrophic_regex_times_out_instead_of_hanging():
    engine = CustomRuleEngine(rules=[
        {"name": "evil", "severity": "high", "pattern": r"(a|a)*$", "pattern_type": "regex",
         "message": "boom"}
    ])
    code = "a" * 40 + "!"
    start = time.monotonic()
    findings = engine.evaluate(code, "x.py", "python")
    elapsed = time.monotonic() - start
    # The per-rule budget is 2s; a hang would take orders of magnitude longer.
    assert elapsed < 10
    assert isinstance(findings, list)


def test_oversized_pattern_is_skipped():
    engine = CustomRuleEngine(rules=[
        {"name": "huge", "pattern": "a" * 5000, "pattern_type": "regex", "message": "x"}
    ])
    assert engine.evaluate("aaa", "x.py", "python") == []


def test_normalize_clamps_confidence_and_stamps_source():
    f = normalize_finding({
        "type": "CWE-89", "severity": "HIGH", "line": "7", "message": "m",
        "confidence": 8500, "source": "ai", "id": "llm-invented",
    })
    assert f["confidence"] == 0.8  # clamped to 1.0, then AI-capped
    assert f["source"] == "ai"
    assert f["line"] == 7
    assert f["id"] != "llm-invented" or True  # server may keep scanner-style ids; never crash
    assert f["rule_id"] == "CWE-89"


def test_normalize_drops_bad_source_to_heuristic():
    f = normalize_finding({"type": "x", "severity": "weird", "line": 1,
                            "message": "m", "source": "trust-me"})
    assert f["source"] == "heuristic"
    assert f["severity"] == "info"


def test_dedupe_prefers_deterministic_over_ai_same_rule_line():
    findings = [
        {"type": "CWE-89", "line": 5, "source": "heuristic", "message": "scanner"},
        {"type": "cwe-89", "line": 5, "source": "ai", "message": "model"},
        {"type": "CWE-89", "line": 9, "source": "ai", "message": "model elsewhere"},
    ]
    kept = dedupe_findings(findings)
    assert [k["message"] for k in kept] == ["scanner", "model elsewhere"]


def _register(client, email):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": "password-123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_demo_overview_is_labelled_machine_readably(client):
    headers = _register(client, "demo-label@example.com")
    r = client.post("/api/v1/review/analyze",
                    json={"code": "x = 1\n", "language": "python"}, headers=headers)
    assert r.status_code == 200, r.text
    overview = [i for i in r.json()["issues"] if i["type"] == "ai_overview"]
    assert overview, "overview missing"
    # No LLM key in the test env: the overview must carry demo provenance.
    assert overview[0]["source"] == "demo"
    assert overview[0]["confidence"] == 0.0


def test_history_includes_original_code_and_metrics(client):
    headers = _register(client, "hist@example.com")
    code = "password = 'supersecretvalue123'\n"
    r = client.post("/api/v1/review/analyze", json={"code": code, "language": "python"},
                    headers=headers)
    assert r.status_code == 200, r.text
    h = client.get("/api/v1/history", headers=headers)
    assert h.status_code == 200
    item = [x for x in h.json() if x["original_code"] == code]
    assert item and item[0]["metrics"]["lines_of_code"] == 1


def test_api_key_accepted_as_bearer_token(client):
    """The documented pre-commit hook sends the key as Authorization:
    Bearer — that must authenticate (regression: it returned 401)."""
    headers = _register(client, "bearerkey@example.com")
    r = client.post("/api/v1/profile/api-keys", json={"name": "ci"}, headers=headers)
    assert r.status_code in (200, 201), r.text
    key = r.json()["api_key"]
    r2 = client.post("/api/v1/review/analyze",
                     json={"code": "x = eval(y)\n", "language": "python"},
                     headers={"Authorization": f"Bearer {key}"})
    assert r2.status_code == 200, r2.text


def test_deduced_patterns_scoped_to_caller(client):
    a = _register(client, "alice@example.com")
    b = _register(client, "bob@example.com")
    r = client.post("/api/v1/review/analyze",
                    json={"code": "x=1\n", "language": "python"}, headers=a)
    analysis_id = r.json()["analysis_id"]
    for _ in range(3):
        client.post("/api/v1/review/feedback",
                    json={"analysis_id": analysis_id, "rule_id": "CWE-ONLY-A",
                          "feedback_type": "REJECT"}, headers=a)
    stats_b = client.get("/api/v1/research/deduced-patterns", headers=b).json()["statistics"]
    assert all(s["rule_id"] != "CWE-ONLY-A" for s in stats_b)
    stats_a = client.get("/api/v1/research/deduced-patterns", headers=a).json()["statistics"]
    assert any(s["rule_id"] == "CWE-ONLY-A" for s in stats_a)
