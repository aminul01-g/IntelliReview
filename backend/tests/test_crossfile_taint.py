"""Tests for cross-file taint verification (Slice E / N28)."""

from backend.analyzer.detectors.scanners import SecurityScanner
from backend.config.settings import settings
from backend.repo_intel.crossfile_taint import (
    verify_crossfile,
    verify_crossfile_findings,
)
from backend.repo_intel.diff_intel import analyze_diff
from backend.repo_intel.graph import SourceFile

API_PREFIX = settings.API_PREFIX

API_FILE = SourceFile(path="app/api.py", content=(
    "from app.services import get_user\n"
    "def handler(name, db):\n"
    "    return get_user(db, name)\n"
))
SERVICES_FILE = SourceFile(path="app/services.py", content=(
    "def get_user(db, user_id):\n"
    "    return db.execute(f\"SELECT * FROM t WHERE id = '{user_id}'\")\n"
))


def test_caller_parameter_traced_into_sink_across_files():
    verdict = verify_crossfile([API_FILE, SERVICES_FILE], "app/services.py", "CWE-89", 2)
    assert verdict is not None
    assert verdict["status"] == "confirmed"
    assert verdict["method"] == "crossfile-taint"
    assert any("handler" in hop and "get_user" in hop for hop in verdict["evidence_chain"])


def test_module_alias_call_resolves():
    files = [
        SourceFile(path="app/main.py", content=(
            "import app.queries as q\n"
            "def handler(name, db):\n"
            "    return q.run_query(db, name)\n"
        )),
        SourceFile(path="app/queries.py", content=(
            "def run_query(db, user_id):\n"
            "    cursor = db.cursor()\n"
            "    cursor.execute(f\"SELECT * FROM t WHERE id = '{user_id}'\")\n"
        )),
    ]
    verdict = verify_crossfile(files, "app/queries.py", "CWE-89", 3)
    assert verdict is not None and verdict["status"] == "confirmed"


def test_sanitised_caller_argument_breaks_the_chain():
    files = [
        SourceFile(path="app/api.py", content=(
            "from app.services import get_user\n"
            "def handler(name, db):\n"
            "    return get_user(db, int(name))\n"
        )),
        SERVICES_FILE,
    ]
    assert verify_crossfile(files, "app/services.py", "CWE-89", 2) is None


def test_literal_caller_argument_is_not_confirmed_crossfile():
    files = [
        SourceFile(path="app/api.py", content=(
            "from app.services import get_user\n"
            "def handler(db):\n"
            "    return get_user(db, 'fixed-id')\n"
        )),
        SERVICES_FILE,
    ]
    assert verify_crossfile(files, "app/services.py", "CWE-89", 2) is None


def test_verify_crossfile_findings_upgrades_scanner_finding():
    findings = SecurityScanner().scan(SERVICES_FILE.content, "app/services.py", "python")
    enriched = verify_crossfile_findings([API_FILE, SERVICES_FILE], "app/services.py", findings)
    sqli = next(f for f in enriched if f["type"] == "CWE-89")
    assert sqli["verification"]["method"] == "crossfile-taint"
    assert sqli["verification"]["status"] == "confirmed"


def test_diff_review_uses_crossfile_evidence():
    diff = (
        "diff --git a/app/services.py b/app/services.py\n"
        "--- a/app/services.py\n"
        "+++ b/app/services.py\n"
        "@@ -1,2 +1,2 @@\n"
        " def get_user(db, user_id):\n"
        "-    return db.execute(\"SELECT * FROM t\")\n"
        "+    return db.execute(f\"SELECT * FROM t WHERE id = '{user_id}'\")\n"
    )
    files = [
        API_FILE,
        SourceFile(path="app/services.py", content=(
            "def get_user(db, user_id):\n"
            "    return db.execute(f\"SELECT * FROM t WHERE id = '{user_id}'\")\n"
        )),
    ]
    report = analyze_diff(files, diff)
    finding = report["files"][0]["findings"][0]
    assert finding["verification"]["method"] == "crossfile-taint"
    assert report["verdict"] == "block"


def test_crossfile_endpoint_contract(client):
    response = client.post(
        f"{API_PREFIX}/auth/register",
        json={"email": "xfile@example.com", "password": "StrongPass123!"},
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    payload = {
        "files": [
            {"path": API_FILE.path, "content": API_FILE.content},
            {"path": SERVICES_FILE.path, "content": SERVICES_FILE.content},
        ],
        "path": "app/services.py",
    }
    result = client.post(
        f"{API_PREFIX}/repo-intel/crossfile-verify",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert result.status_code == 200
    body = result.json()
    assert body["verification_summary"]["confirmed"] == 1
    sqli = next(f for f in body["findings"] if f["type"] == "CWE-89")
    assert sqli["verification"]["method"] == "crossfile-taint"

    missing = client.post(
        f"{API_PREFIX}/repo-intel/crossfile-verify",
        json={**payload, "path": "app/nope.py"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert missing.status_code == 400
