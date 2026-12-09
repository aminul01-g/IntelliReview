"""Tests for git-history churn ingestion from pasted ``git log`` text (N24)."""

import pytest

from backend.config.settings import settings
from backend.repo_intel.git_history import analyze_git_history

API_PREFIX = settings.API_PREFIX

SAMPLE_LOG = (
    "COMMIT\taaaa111\tAda Lovelace\tada@example.com\t2026-01-05T10:00:00+01:00\tadd matcher\n"
    "\n"
    "12\t3\tapp/services/matcher.py\n"
    "-\t-\tassets/logo.png\n"
    "COMMIT\tbbbb222\tAda Lovelace\tada@example.com\t2026-02-01T09:00:00+01:00\ttune ranking\n"
    "\n"
    "4\t1\tapp/services/matcher.py\n"
    "2\t0\tapp/{old_rank.py => ml.py}\n"
    "COMMIT\tcccc333\tGrace Hopper\tgrace@example.com\t2026-02-03T08:00:00+01:00\tfix\twith tab in subject\n"
    "\n"
    "1\t9\tapp/services/matcher.py\n"
    "5\t5\t../../etc/passwd\n"
)


def test_churn_hotspots_and_authors_aggregated():
    report = analyze_git_history(SAMPLE_LOG)
    summary = report["summary"]
    assert summary["commits"] == 3
    assert summary["additions"] == 12 + 4 + 2 + 1
    assert summary["deletions"] == 3 + 1 + 9
    assert summary["binaryTouches"] == 1
    assert summary["authors"] == 2
    assert summary["firstCommitAt"].startswith("2026-01-05")
    assert summary["lastCommitAt"].startswith("2026-02-03")

    by_path = {h["path"]: h for h in report["hotspots"]}
    matcher = by_path["app/services/matcher.py"]
    assert matcher["commits"] == 3
    assert matcher["churn"] == (12 + 3) + (4 + 1) + (1 + 9)
    assert matcher["authorCount"] == 2
    assert matcher["authors"] == ["Ada Lovelace", "Grace Hopper"]
    assert matcher["inSnapshot"] is None

    # Binary file: one touch, zero line churn, still a hotspot row.
    logo = by_path["assets/logo.png"]
    assert logo["churn"] == 0 and logo["binaryTouches"] == 1

    # Brace rename resolves to the new path only.
    assert by_path["app/ml.py"]["churn"] == 2
    assert "app/old_rank.py" not in by_path

    # Traversal path is reported and excluded, never counted.
    assert [s["path"] for s in report["skippedPaths"]] == ["../../etc/passwd"]

    ada = next(a for a in report["authors"] if a["email"] == "ada@example.com")
    assert ada["commits"] == 2
    assert ada["filesTouched"] == 3
    assert ada["commitSharePercent"] == pytest.approx(66.7)

    top = report["hotspots"][0]
    assert top["path"] == "app/services/matcher.py"  # highest churn first
    assert report["concentration"]["topAuthorCommitSharePercent"] == pytest.approx(66.7)
    assert report["concentration"]["singleAuthorFiles"] == 2  # logo + ml.py


def test_snapshot_annotation_is_opt_in():
    report = analyze_git_history(SAMPLE_LOG, snapshot_paths=["app/services/matcher.py", "../bad.py"])
    by_path = {h["path"]: h for h in report["hotspots"]}
    assert by_path["app/services/matcher.py"]["inSnapshot"] is True
    assert by_path["app/ml.py"]["inSnapshot"] is False
    assert report["summary"]["snapshotProvided"] is True
    assert report["summary"]["snapshotFilesPresent"] == 1


def test_empty_log_is_zeroed_not_an_error():
    report = analyze_git_history("")
    assert report["summary"]["commits"] == 0
    assert report["hotspots"] == []
    assert report["concentration"]["topFiveFilesChurnSharePercent"] == 0.0


def test_oversized_log_and_commit_cap_rejected():
    with pytest.raises(ValueError, match="exceeds"):
        analyze_git_history("x" * 1_000_001)
    many = "".join(
        f"COMMIT\t{i:040d}\tA\ta@x.com\t2026-01-01T00:00:00+00:00\ts{i}\n" for i in range(501)
    )
    with pytest.raises(ValueError, match="more than 500 commits"):
        analyze_git_history(many)


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_git_history_endpoint_requires_auth_and_works(client):
    unauthenticated = client.post(f"{API_PREFIX}/repo-intel/git-history", json={"log": SAMPLE_LOG})
    assert unauthenticated.status_code in (401, 403)

    register = client.post(
        f"{API_PREFIX}/auth/register",
        json={"email": "hist@example.com", "password": "StrongPass123!"},
    )
    assert register.status_code == 201
    headers = _auth(register.json()["access_token"])

    response = client.post(
        f"{API_PREFIX}/repo-intel/git-history",
        json={"log": SAMPLE_LOG, "files": [{"path": "app/ml.py", "content": "x = 1\n"}]},
        headers=headers,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["commits"] == 3
    assert payload["summary"]["snapshotFilesPresent"] == 1
