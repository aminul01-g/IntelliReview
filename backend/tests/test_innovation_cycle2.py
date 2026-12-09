"""Tests for innovation cycle-2 slices: onboarding/orphans, API surface,
attack surface, reviewer routing, manifest hygiene, changelog draft."""

import pytest

from backend.config.settings import settings
from backend.repo_intel.api_surface import compare_api_surface
from backend.repo_intel.attack_surface import analyze_attack_surface
from backend.repo_intel.changelog import draft_changelog
from backend.repo_intel.git_history import suggest_reviewers
from backend.repo_intel.graph import SourceFile
from backend.repo_intel.manifests import analyze_manifest
from backend.repo_intel.onboarding import analyze_onboarding

API_PREFIX = settings.API_PREFIX

BRIEF_FILES = [
    SourceFile(path="app/main.py", content=(
        "from app.core import config\n"
        "def main():\n    return config.VALUE\n"
        "if __name__ == '__main__':\n    main()\n"
    )),
    SourceFile(path="app/core/config.py", content="VALUE = 1\n"),
    SourceFile(path="app/core/__init__.py", content=""),
    SourceFile(path="app/legacy.py", content="def old_thing():\n    return 1\n"),
    SourceFile(path="tests/test_config.py", content="from app.core import config\n\ndef test_value():\n    assert config.VALUE == 1\n"),
    SourceFile(path="app/a.py", content="from app.b import y\n"),
    SourceFile(path="app/b.py", content="from app.a import x\n"),
]


def test_onboarding_brief_entry_hubs_cycles_testmap():
    brief = analyze_onboarding(BRIEF_FILES)
    assert brief["summary"]["files"] == 7
    assert brief["summary"]["cycles"] == 1
    entries = {e["path"]: e for e in brief["entryPoints"]}
    assert "app/main.py" in entries  # entry filename + __main__ guard
    assert entries["app/main.py"]["publicSymbols"] == ["main"]
    assert "app/a.py" not in entries  # cycle members are not entry points
    assert any(h["path"] == "app/core/config.py" and h["fanIn"] >= 2 for h in brief["hubs"])
    test_map = {t["testFile"]: t["imports"] for t in brief["testMap"]}
    assert "app/core/config.py" in test_map["tests/test_config.py"]


def test_orphan_classification_exempts_entry_test_and_init():
    brief = analyze_onboarding(BRIEF_FILES)
    orphans = {o["path"] for o in brief["orphanCandidates"]}
    assert orphans == {"app/legacy.py"}
    legacy = next(o for o in brief["orphanCandidates"] if o["path"] == "app/legacy.py")
    assert "framework-discovered" in legacy["caveat"]
    assert "app/core/__init__.py" not in orphans
    assert "tests/test_config.py" not in orphans


BEFORE = (
    "def greet(name, greeting='hi'):\n    return greeting + name\n"
    "def legacy(x):\n    return x\n"
    "class Worker:\n    def run(self, job, retries=1):\n        return job\n"
)
AFTER = (
    "def greet(name, greeting='hi', punct='!'):\n    return greeting + name + punct\n"
    "class Worker:\n    def run(self, job, timeout):\n        return job\n"
    "def fresh():\n    return 0\n"
)


def test_api_surface_breaking_and_nonbreaking_classified():
    report = compare_api_surface("app/api.py", BEFORE, AFTER)
    by_symbol = {c["symbol"]: c for c in report["changes"]}
    assert by_symbol["legacy"]["change"] == "removed" and by_symbol["legacy"]["breaking"] is True
    assert by_symbol["fresh"]["change"] == "added" and by_symbol["fresh"]["breaking"] is False
    greet = by_symbol["greet"]
    assert greet["breaking"] is False  # optional param added only
    assert any("optional parameter 'punct' added" in r for r in greet["reasons"])
    run = by_symbol["Worker.run"]
    reasons = " ".join(run["reasons"])
    assert run["breaking"] is True
    assert "retries" in reasons and "timeout" in reasons  # removed + required-added


def test_api_surface_callers_from_snapshot_and_parse_errors():
    files = [
        SourceFile(path="app/api.py", content=AFTER),
        SourceFile(path="app/use.py", content="from app.api import legacy\n"),
    ]
    report = compare_api_surface("app/api.py", BEFORE, AFTER, files)
    removed = next(c for c in report["changes"] if c["symbol"] == "legacy")
    assert removed["callers"] == ["app/use.py"]

    broken = compare_api_surface("app/api.py", "def broken(:\n", AFTER)
    assert broken["parseErrors"]["before"] is not None
    assert broken["summary"]["beforeSymbols"] == 0


def test_attack_surface_routes_sources_and_sinks():
    files = [
        SourceFile(path="app/routes.py", content=(
            "from flask import Flask, request\n"
            "app = Flask(__name__)\n"
            "@app.post('/items')\n"
            "def create():\n"
            "    name = request.form['name']\n"
            "    return name\n"
        )),
        SourceFile(path="web/server.js", content=(
            "app.get('/health', (req, res) => { res.send('ok'); });\n"
            "const id = req.params.id;\n"
        )),
    ]
    surface = analyze_attack_surface(files)
    assert surface["summary"]["routeHandlers"] == 2
    by_path = {f["path"]: f for f in surface["files"]}
    assert by_path["app/routes.py"]["routes"][0]["verb"] == "post"
    assert any(s["kind"] == "request.form" for s in by_path["app/routes.py"]["inputSources"])
    assert any(s["kind"] == "req.params" for s in by_path["web/server.js"]["inputSources"])


GIT_LOG = (
    "COMMIT\taaaa\tAda\tada@x.com\t2026-01-01T00:00:00+00:00\tone\n\n2\t1\tapp/core.py\n"
    "COMMIT\tbbbb\tAda\tada@x.com\t2026-02-01T00:00:00+00:00\ttwo\n\n1\t0\tapp/core.py\n"
    "COMMIT\tcccc\tGrace\tgrace@x.com\t2026-02-02T00:00:00+00:00\tthree\n\n9\t9\tapp/other.py\n"
)


def test_reviewer_routing_ranks_changed_file_author_first():
    result = suggest_reviewers(GIT_LOG, ["app/core.py"])
    assert result["suggestions"][0]["email"] == "ada@x.com"
    assert result["suggestions"][0]["changedFileCommits"] == 2
    assert result["unknownChangedPaths"] == []


def test_reviewer_routing_empty_changes_explains():
    result = suggest_reviewers(GIT_LOG, [])
    assert result["suggestions"] == []
    assert "No changed paths" in result["notes"]


def test_manifest_requirements_hygiene():
    content = (
        "flask==3.0.0\n"
        "requests>=2.31\n"
        "numpy\n"
        "git+https://github.com/x/y@main\n"
        "Flask==3.0.1  # duplicate, different pin\n"
        "-e ./local-pkg\n"
    )
    report = analyze_manifest("requirements.txt", content)
    assert report["scope"] == "hygiene-only-not-cve"
    by_class = report["summary"]["bySpecifierClass"]
    assert by_class["pinned"] == 2 and by_class["range"] == 1 and by_class["unpinned"] == 1
    kinds = {f["kind"] for f in report["findings"]}
    assert "duplicate" in kinds and "editable" in kinds


def test_manifest_package_json_and_unsupported():
    report = analyze_manifest("package.json", '{"dependencies": {"react": "^18.2.0", "left-pad": "*"}, "devDependencies": {"react": "^18.2.0"}}')
    assert report["summary"]["bySpecifierClass"]["caret-or-tilde-range"] == 2
    assert report["summary"]["bySpecifierClass"]["unpinned"] == 1
    assert any(f["kind"] == "duplicate" for f in report["findings"])
    with pytest.raises(ValueError, match="unsupported manifest"):
        analyze_manifest("Pipfile", "x")


def test_changelog_draft_traces_symbols_and_handles_garbage():
    diff = (
        "diff --git a/app/api.py b/app/api.py\n--- a/app/api.py\n+++ b/app/api.py\n"
        "@@ -1,2 +1,3 @@\n-def legacy():\n+def fresh():\n+    return 1\n def kept():\n"
    )
    draft = draft_changelog(diff)
    assert draft["unparseable"] is False
    symbols = {(e["symbol"], e["change"]) for e in draft["entries"]}
    assert ("fresh", "added") in symbols
    assert ("legacy", "removed") in symbols
    assert "app/api.py" in draft["markdown"]

    garbage = draft_changelog("not a diff")
    assert garbage["unparseable"] is True
    assert "nothing to draft" in garbage["markdown"].lower() or "could be parsed" in garbage["markdown"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_cycle2_endpoints_auth_and_smoke(client):
    files = [{"path": f.path, "content": f.content} for f in BRIEF_FILES]
    for endpoint, body in (
        ("/repo-intel/onboarding-brief", {"files": files}),
        ("/repo-intel/attack-surface", {"files": files}),
        ("/repo-intel/api-surface", {"path": "app/api.py", "before": BEFORE, "after": AFTER}),
        ("/repo-intel/reviewer-suggestions", {"log": GIT_LOG, "changed_paths": ["app/core.py"]}),
        ("/repo-intel/manifest", {"filename": "requirements.txt", "content": "flask==3.0.0\n"}),
        ("/repo-intel/changelog", {"diff": "x"}),
    ):
        response = client.post(f"{API_PREFIX}{endpoint}", json=body)
        assert response.status_code in (401, 403), endpoint

    register = client.post(f"{API_PREFIX}/auth/register", json={"email": "cycle2@example.com", "password": "StrongPass123!"})
    assert register.status_code == 201
    headers = _auth(register.json()["access_token"])

    brief = client.post(f"{API_PREFIX}/repo-intel/onboarding-brief", json={"files": files}, headers=headers)
    assert brief.status_code == 200 and brief.json()["summary"]["probableOrphans"] == 1

    surface = client.post(f"{API_PREFIX}/repo-intel/api-surface", json={"path": "app/api.py", "before": BEFORE, "after": AFTER}, headers=headers)
    assert surface.status_code == 200 and surface.json()["summary"]["breakingChanges"] >= 2

    routing = client.post(f"{API_PREFIX}/repo-intel/reviewer-suggestions", json={"log": GIT_LOG, "changed_paths": ["app/core.py"]}, headers=headers)
    assert routing.status_code == 200 and routing.json()["suggestions"][0]["email"] == "ada@x.com"

    manifest = client.post(f"{API_PREFIX}/repo-intel/manifest", json={"filename": "requirements.txt", "content": "flask==3.0.0\n"}, headers=headers)
    assert manifest.status_code == 200 and manifest.json()["scope"] == "hygiene-only-not-cve"

    changelog = client.post(f"{API_PREFIX}/repo-intel/changelog", json={"diff": "garbage"}, headers=headers)
    assert changelog.status_code == 200 and changelog.json()["unparseable"] is True
