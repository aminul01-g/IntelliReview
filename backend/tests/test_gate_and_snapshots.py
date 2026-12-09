"""Tests for the CI gate + snapshot persistence (Slice D) and the new
repo-intel endpoints' contracts (auth, validation, tenancy)."""

from backend.config.settings import settings
from backend.repo_intel.gate import evaluate_gate
from backend.repo_intel.graph import SourceFile
from backend.repo_intel.service import analyze_repository

API_PREFIX = settings.API_PREFIX

CLEAN_FILES = [
    SourceFile(path="app/main.py", content="from app.core import config\n"),
    SourceFile(path="app/core.py", content="VALUE = 1\n"),
]

RISKY_FILES = [
    SourceFile(path="app/a.py", content="from app.b import x\n"),
    SourceFile(path="app/b.py", content="from app.a import y\n"),
]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register(client, email: str) -> str:
    response = client.post(f"{API_PREFIX}/auth/register", json={"email": email, "password": "StrongPass123!"})
    assert response.status_code == 201
    return response.json()["access_token"]


def test_gate_passes_on_clean_repo_with_lenient_thresholds():
    report = analyze_repository(CLEAN_FILES, changed_paths=["app/core.py"]).to_dict()
    gate = evaluate_gate(report, {"max_cycles": 5, "max_risk_score": 100})
    assert gate["passed"] is True
    assert all(check["passed"] for check in gate["checks"])


def test_gate_fails_on_cycle_with_default_thresholds():
    report = analyze_repository(RISKY_FILES).to_dict()
    gate = evaluate_gate(report)
    assert gate["passed"] is False
    cycle_check = next(c for c in gate["checks"] if c["name"] == "max_cycles")
    assert cycle_check["passed"] is False
    assert cycle_check["actual"] == 1


def test_gate_blocks_critical_diff_findings():
    report = analyze_repository(CLEAN_FILES).to_dict()
    diff_report = {"summary": {"findingsBySeverity": {"critical": 1}}}
    gate = evaluate_gate(report, {"max_cycles": 9, "fail_on_critical_findings": True}, diff_report)
    assert gate["passed"] is False
    crit = next(c for c in gate["checks"] if c["name"] == "no_critical_findings_on_added_lines")
    assert crit["actual"] == 1


def test_new_endpoints_require_auth(client):
    payload = {"files": [{"path": "a.py", "content": "x = 1\n"}]}
    for endpoint in ("/repo-intel/explore", "/repo-intel/test-suggestions", "/repo-intel/gate", "/repo-intel/diff-review"):
        body = payload if endpoint != "/repo-intel/diff-review" else {"diff": "x", **payload}
        if endpoint == "/repo-intel/test-suggestions":
            body = {**payload, "path": "a.py"}
        response = client.post(f"{API_PREFIX}{endpoint}", json=body)
        assert response.status_code in (401, 403), endpoint


def test_explore_and_suggest_and_gate_and_diff_endpoints(client):
    token = _register(client, "gateuser@example.com")
    files = [{"path": f.path, "content": f.content} for f in CLEAN_FILES]

    explore = client.post(f"{API_PREFIX}/repo-intel/explore", json={"files": files, "query": "config"}, headers=_auth(token))
    assert explore.status_code == 200
    assert explore.json()["summary"]["files"] == 2

    gate = client.post(
        f"{API_PREFIX}/repo-intel/gate",
        json={"files": files, "changed_paths": ["app/core.py"], "thresholds": {"max_cycles": 3}},
        headers=_auth(token),
    )
    assert gate.status_code == 200
    assert gate.json()["gate"]["passed"] is True

    diff = (
        "diff --git a/app/core.py b/app/core.py\n--- a/app/core.py\n+++ b/app/core.py\n"
        "@@ -1 +1,2 @@\n VALUE = 1\n+OTHER = 2\n"
    )
    review = client.post(f"{API_PREFIX}/repo-intel/diff-review", json={"files": files, "diff": diff}, headers=_auth(token))
    assert review.status_code == 200
    assert review.json()["verdict"] == "pass"

    bad = client.post(f"{API_PREFIX}/repo-intel/diff-review", json={"files": files, "diff": "x"}, headers=_auth(token))
    assert bad.status_code == 200  # unparseable diff -> warn report, not a 500
    assert bad.json()["summary"]["filesChanged"] == 0
    assert bad.json()["verdict"] == "warn"
    assert bad.json()["summary"]["unparseable"] is True

    gate_bad_diff = client.post(
        f"{API_PREFIX}/repo-intel/gate",
        json={"files": files, "diff": "not a diff", "thresholds": {"max_cycles": 3}},
        headers=_auth(token),
    )
    assert gate_bad_diff.status_code == 200
    assert gate_bad_diff.json()["gate"]["passed"] is False
    assert gate_bad_diff.json()["diffVerdict"] == "warn"


def test_snapshot_persistence_trend_and_tenancy(client):
    token_a = _register(client, "snap-a@example.com")
    token_b = _register(client, "snap-b@example.com")
    files = [{"path": f.path, "content": f.content} for f in CLEAN_FILES]

    first = client.post(f"{API_PREFIX}/repo-intel/snapshots", json={"files": files, "label": "v1"}, headers=_auth(token_a))
    assert first.status_code == 201
    first_id = first.json()["id"]

    second = client.post(f"{API_PREFIX}/repo-intel/snapshots", json={"files": files, "label": "v2"}, headers=_auth(token_a))
    assert second.status_code == 201

    listing = client.get(f"{API_PREFIX}/repo-intel/snapshots", headers=_auth(token_a))
    assert listing.status_code == 200
    rows = listing.json()
    assert [r["label"] for r in rows] == ["v1", "v2"]
    assert rows[1]["averageDebtDelta"] is not None

    # Other user sees none of A's snapshots and cannot delete them.
    other = client.get(f"{API_PREFIX}/repo-intel/snapshots", headers=_auth(token_b))
    assert other.json() == []
    delete = client.delete(f"{API_PREFIX}/repo-intel/snapshots/{first_id}", headers=_auth(token_b))
    assert delete.status_code == 200  # silently no-ops for non-owner (scoped delete)
    still_there = client.get(f"{API_PREFIX}/repo-intel/snapshots", headers=_auth(token_a))
    assert len(still_there.json()) == 2

    own_delete = client.delete(f"{API_PREFIX}/repo-intel/snapshots/{first_id}", headers=_auth(token_a))
    assert own_delete.status_code == 200
    after = client.get(f"{API_PREFIX}/repo-intel/snapshots", headers=_auth(token_a))
    assert [r["label"] for r in after.json()] == ["v2"]


def test_verify_endpoint_returns_verdicts(client):
    token = _register(client, "verifyuser@example.com")
    code = (
        "def find_user(name, conn):\n"
        "    cursor = conn.cursor()\n"
        "    cursor.execute(f\"SELECT * FROM users WHERE name = '{name}'\")\n"
    )
    response = client.post(
        f"{API_PREFIX}/review/verify",
        json={"code": code, "language": "python", "file_path": "x.py"},
        headers=_auth(token),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["verification_summary"]["confirmed"] == 1
    sqli = next(f for f in payload["findings"] if f["type"] == "CWE-89")
    assert sqli["verification"]["status"] == "confirmed"


def test_analyze_pipeline_enriches_findings_with_verification(client):
    token = _register(client, "pipelineverify@example.com")
    code = (
        "def find_user(name, conn):\n"
        "    cursor = conn.cursor()\n"
        "    cursor.execute(f\"SELECT * FROM users WHERE name = '{name}'\")\n"
    )
    response = client.post(
        f"{API_PREFIX}/review/analyze",
        json={"code": code, "language": "python", "file_path": "x.py"},
        headers=_auth(token),
    )
    assert response.status_code == 200
    sqli = next((f for f in response.json()["issues"] if f["type"] == "CWE-89"), None)
    assert sqli is not None
    assert sqli["verification"]["status"] == "confirmed"
