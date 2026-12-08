"""Tests for historical-finding awareness (Slice F / N19)."""

from datetime import UTC, datetime

from backend.analyzer.feedback.finding_history import (
    annotate_repeats,
    finding_history_key,
)
from backend.config.settings import settings

API_PREFIX = settings.API_PREFIX

SQLI_CODE = (
    "def find_user(name, conn):\n"
    "    cursor = conn.cursor()\n"
    "    cursor.execute(f\"SELECT * FROM users WHERE name = '{name}'\")\n"
)


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register(client, email: str) -> str:
    response = client.post(f"{API_PREFIX}/auth/register", json={"email": email, "password": "StrongPass123!"})
    assert response.status_code == 201
    return response.json()["access_token"]


def _analyze(client, token: str, code: str = SQLI_CODE, file_path: str = "q.py", options=None) -> dict:
    payload = {"code": code, "language": "python", "file_path": file_path}
    if options is not None:
        payload["options"] = options
    response = client.post(f"{API_PREFIX}/review/analyze", json=payload, headers=_auth(token))
    assert response.status_code == 200
    return response.json()


def test_key_ignores_line_but_requires_same_evidence():
    base = {"type": "CWE-89", "source": "heuristic", "line": 3, "evidence": "cursor.execute(f\"...\")", "message": "x"}
    moved = {**base, "line": 9}
    changed = {**base, "evidence": "cursor.execute(other)"}
    assert finding_history_key(base) == finding_history_key(moved)
    assert finding_history_key(base) != finding_history_key(changed)
    assert finding_history_key({**base, "source": "ai"}) is None
    assert finding_history_key({**base, "source": "demo"}) is None


def test_annotate_marks_repeat_and_new():
    previous = [(7, datetime(2026, 1, 1, tzinfo=UTC), [
        {"type": "CWE-89", "source": "heuristic", "line": 3, "evidence": "cursor.execute(f\"...\")"},
    ])]
    findings = [
        {"type": "CWE-89", "source": "heuristic", "line": 12, "evidence": "cursor.execute(f\"...\")"},
        {"type": "CWE-798", "source": "heuristic", "line": 1, "evidence": "api_key = \"sk-...\""},
        {"type": "ai_overview", "source": "demo", "line": 0, "message": "demo"},
    ]
    annotated, repeats = annotate_repeats(findings, previous)
    assert repeats == 1
    assert annotated[0]["history"]["status"] == "repeat"
    assert annotated[0]["history"]["previous_analysis_id"] == 7
    assert annotated[1]["history"]["status"] == "new"
    assert "history" not in annotated[2]


def test_second_scan_marks_repeat_first_marks_new(client):
    token = _register(client, "hist-a@example.com")
    first = _analyze(client, token)
    first_sqli = next(i for i in first["issues"] if i["type"] == "CWE-89")
    assert first_sqli["history"]["status"] == "new"

    second = _analyze(client, token)
    second_sqli = next(i for i in second["issues"] if i["type"] == "CWE-89")
    assert second_sqli["history"]["status"] == "repeat"
    assert second_sqli["history"]["previous_analysis_id"] == first["analysis_id"]
    assert second["suppressed_repeats"] == 0


def test_suppress_repeats_option_removes_and_counts(client):
    token = _register(client, "hist-b@example.com")
    _analyze(client, token)
    suppressed = _analyze(client, token, options={"suppress_repeats": True})
    assert all(i["type"] != "CWE-89" for i in suppressed["issues"])
    assert suppressed["suppressed_repeats"] >= 1


def test_history_is_scoped_per_user_and_file(client):
    token_a = _register(client, "hist-c@example.com")
    token_b = _register(client, "hist-d@example.com")
    _analyze(client, token_a)
    # Different user: no history bleed.
    other = _analyze(client, token_b)
    assert next(i for i in other["issues"] if i["type"] == "CWE-89")["history"]["status"] == "new"
    # Same user, different file path: treated as a different file's history.
    renamed = _analyze(client, token_a, file_path="renamed.py")
    assert next(i for i in renamed["issues"] if i["type"] == "CWE-89")["history"]["status"] == "new"
