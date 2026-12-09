"""Tests for diff parsing and change intelligence (Slice B)."""

import pytest

from backend.repo_intel.diff_intel import analyze_diff, parse_unified_diff
from backend.repo_intel.graph import SourceFile

SAMPLE_DIFF = """\
diff --git a/app/api.py b/app/api.py
--- a/app/api.py
+++ b/app/api.py
@@ -1,2 +1,4 @@
 import sqlite3
+def find(conn, user_id):
+    return conn.execute(f"SELECT * FROM t WHERE id = '{user_id}'")
 def unused():
     return 1
diff --git a/app/new_secret.py b/app/new_secret.py
--- /dev/null
+++ b/app/new_secret.py
@@ -0,0 +1 @@
+api_key = "sk-live-9f8e7d6c5b4a39281706"
diff --git a/app/old.py b/app/old.py
--- a/app/old.py
+++ /dev/null
@@ -1 +0,0 @@
-legacy = True
"""


def test_parse_multiple_files_statuses_and_hunks():
    parsed = parse_unified_diff(SAMPLE_DIFF)
    by_path = {f.path: f for f in parsed.files}
    assert by_path["app/api.py"].status == "modified"
    assert by_path["app/new_secret.py"].status == "added"
    assert by_path["app/old.py"].status == "deleted"
    assert by_path["app/api.py"].added_line_numbers == {2, 3}
    assert by_path["app/new_secret.py"].additions == 1
    assert by_path["app/old.py"].deletions == 1
    assert parsed.skipped == []


def test_traversal_path_in_diff_is_skipped_not_followed():
    diff = SAMPLE_DIFF.replace("b/app/api.py", "b/../etc/passwd").replace("a/app/api.py", "a/../etc/passwd")
    parsed = parse_unified_diff(diff)
    assert parsed.skipped, "traversal path should be reported as skipped"
    assert all(".." not in f.path for f in parsed.files)


def test_snapshot_findings_limited_to_added_lines():
    files = [
        SourceFile(path="app/api.py", content=(
            "import sqlite3\n"
            "def find(conn, user_id):\n"
            "    return conn.execute(f\"SELECT * FROM t WHERE id = '{user_id}'\")\n"
            "def unused():\n"
            "    return 1\n"
        )),
        SourceFile(path="app/new_secret.py", content='api_key = "sk-live-9f8e7d6c5b4a39281706"\n'),
        SourceFile(path="app/old.py", content="legacy = True\n"),
    ]
    report = analyze_diff(files, SAMPLE_DIFF)
    by_path = {f["path"]: f for f in report["files"]}
    # The SELECT 1 line is context (unchanged) -> no finding attributed there;
    # the added f-string line carries the CWE-89 heuristic.
    api_types = {f["type"] for f in by_path["app/api.py"]["findings"]}
    assert "CWE-89" in api_types
    assert {f["type"] for f in by_path["app/new_secret.py"]["findings"]} == {"CWE-798"}
    assert by_path["app/old.py"]["findings"] == []
    assert report["verdict"] == "block"  # critical hardcoded secret on an added line
    assert report["impact"] is not None


def test_no_snapshot_maps_hunk_line_numbers():
    report = analyze_diff([], SAMPLE_DIFF)
    by_path = {f["path"]: f for f in report["files"]}
    secret_findings = by_path["app/new_secret.py"]["findings"]
    assert secret_findings and secret_findings[0]["line"] == 1
    assert report["impact"] is None


def test_clean_diff_passes():
    diff = (
        "diff --git a/app/util.py b/app/util.py\n"
        "--- a/app/util.py\n"
        "+++ b/app/util.py\n"
        "@@ -1,1 +1,2 @@\n"
        " x = 1\n"
        "+y = x + 1\n"
    )
    report = analyze_diff([SourceFile(path="app/util.py", content="x = 1\ny = x + 1\n")], diff)
    assert report["verdict"] == "pass"
    assert report["summary"]["findingsBySeverity"] == {}


def test_snapshot_lagging_diff_falls_back_to_hunk_scan():
    # Regression (found in live UI testing): the snapshot file is a
    # pre-change stub without the added line, so snapshot-only scanning
    # missed the critical secret and the verdict wrongly passed.
    files = [SourceFile(path="app/core/config.py", content='SECRET = "demo"\n')]
    diff = (
        "diff --git a/app/core/config.py b/app/core/config.py\n"
        "--- a/app/core/config.py\n"
        "+++ b/app/core/config.py\n"
        "@@ -1 +1,2 @@\n"
        " SECRET = \"demo\"\n"
        "+api_key = \"sk-live-9f8e7d6c5b4a39281706\"\n"
    )
    report = analyze_diff(files, diff)
    assert report["verdict"] == "block"
    findings = report["files"][0]["findings"]
    assert findings and findings[0]["type"] == "CWE-798" and findings[0]["line"] == 2


def test_oversized_diff_rejected():
    with pytest.raises(ValueError, match="exceeds"):
        parse_unified_diff("x" * 1_000_001)


def test_unparseable_diff_warns_instead_of_passing():
    # Regression for the documented wart: non-empty garbage must not report
    # a clean pass when nothing was actually reviewed.
    report = analyze_diff([], "not a diff at all")
    assert report["verdict"] == "warn"
    assert report["summary"]["unparseable"] is True
    assert report["summary"]["emptyInput"] is False
    assert report["summary"]["filesChanged"] == 0
    assert any("nothing was verified" in reason for reason in report["reasons"])


def test_empty_diff_passes_with_nothing_to_review():
    for empty in ("", "   \n\t\n"):
        report = analyze_diff([], empty)
        assert report["verdict"] == "pass"
        assert report["summary"]["emptyInput"] is True
        assert report["summary"]["unparseable"] is False


def test_diff_with_only_rejected_paths_warns():
    diff = (
        "diff --git a/../etc/passwd b/../etc/passwd\n"
        "--- a/../etc/passwd\n"
        "+++ b/../etc/passwd\n"
        "@@ -1 +1 @@\n"
        "+x = 1\n"
    )
    report = analyze_diff([], diff)
    assert report["verdict"] == "warn"
    assert report["summary"]["unparseable"] is True
    assert report["summary"]["filesChanged"] == 0
    assert report["skippedPaths"]
