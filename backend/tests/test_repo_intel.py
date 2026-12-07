import pytest

from backend.config.settings import settings
from backend.repo_intel import SourceFile, analyze_repository, build_graph
from backend.repo_intel.architecture import analyze_architecture, find_cycles
from backend.repo_intel.debt import analyze_debt
from backend.repo_intel.graph import normalize_repo_path
from backend.repo_intel.impact import analyze_impact, is_test_path
from backend.repo_intel.service import MAX_FILES

API_PREFIX = settings.API_PREFIX

SNAPSHOT = [
    SourceFile("app/main.py", "from app.service import run\nimport app.utils\n"),
    SourceFile("app/service.py", "from app.repository import load\n"),
    SourceFile("app/repository.py", "import app.models\n"),
    SourceFile("app/models.py", "VALUE = 1\n"),
    SourceFile("app/utils.py", "OTHER = 2\n"),
    SourceFile("tests/test_service.py", "from app.service import run\n"),
]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_and_get_token(client, email: str = "repo@example.com") -> str:
    response = client.post(f"{API_PREFIX}/auth/register", json={"email": email, "password": "StrongPass123!"})
    assert response.status_code == 201
    return response.json()["access_token"]


# --- path safety -----------------------------------------------------------

@pytest.mark.parametrize("bad", ["/etc/passwd", "../secret.py", "a/../../b.py", "C:/windows/x.py", ""])
def test_normalize_rejects_unsafe_paths(bad):
    with pytest.raises(ValueError):
        normalize_repo_path(bad)


def test_normalize_cleans_safe_paths():
    assert normalize_repo_path("a/./b//c.py") == "a/b/c.py"
    assert normalize_repo_path("a\\b\\c.py") == "a/b/c.py"


# --- graph ----------------------------------------------------------------

def test_python_absolute_imports_become_edges():
    graph = build_graph(SNAPSHOT)
    assert "app/service.py" in graph.imports_of("app/main.py")
    assert "app/utils.py" in graph.imports_of("app/main.py")
    assert graph.importers_of("app/models.py") == {"app/repository.py"}


def test_python_relative_imports_resolve():
    files = [
        SourceFile("pkg/core/base.py", "X = 1\n"),
        SourceFile("pkg/sub/mod.py", "from ..core.base import X\n"),
        SourceFile("pkg/sub/other.py", "from . import mod\n"),
    ]
    graph = build_graph(files)
    assert "pkg/core/base.py" in graph.imports_of("pkg/sub/mod.py")
    assert "pkg/sub/mod.py" in graph.imports_of("pkg/sub/other.py")


def test_js_relative_imports_resolve_with_extensions():
    files = [
        SourceFile("web/src/a.ts", "import { b } from './b';\n"),
        SourceFile("web/src/b.ts", "export const b = 1;\n"),
        SourceFile("web/src/c.js", "const d = require('./d');\n"),
        SourceFile("web/src/d.js", "module.exports = {};\n"),
    ]
    graph = build_graph(files)
    assert graph.imports_of("web/src/a.ts") == {"web/src/b.ts"}
    assert graph.imports_of("web/src/c.js") == {"web/src/d.js"}


def test_external_imports_are_recorded_as_unresolved():
    graph = build_graph([SourceFile("a.py", "import requests\nfrom fastapi import FastAPI\n")])
    assert graph.unresolved["a.py"] == {"requests", "fastapi"}


def test_duplicate_paths_are_rejected():
    with pytest.raises(ValueError):
        build_graph([SourceFile("a.py", "x=1\n"), SourceFile("a.py", "y=2\n")])


def test_cycle_detection():
    files = [
        SourceFile("a.py", "import b\n"),
        SourceFile("b.py", "import c\n"),
        SourceFile("c.py", "import a\n"),
    ]
    graph = build_graph(files)
    cycles = graph.cycles()
    assert cycles and set(cycles[0]) == {"a.py", "b.py", "c.py"}
    assert graph.cycle_members() == {"a.py", "b.py", "c.py"}


# --- impact ---------------------------------------------------------------

def test_is_test_path_recognises_common_layouts():
    assert is_test_path("tests/test_service.py")
    assert is_test_path("backend/tests/conftest.py")
    assert is_test_path("web/src/a.test.ts")
    assert not is_test_path("app/service.py")


def test_impact_closure_and_risk():
    graph = build_graph(SNAPSHOT)
    report = analyze_impact(graph, ["app/models.py"])
    assert "app/repository.py" in report.impacted_modules
    assert "app/service.py" in report.impacted_modules
    assert "app/main.py" in report.impacted_modules
    assert "tests/test_service.py" in report.impacted_tests
    assert report.risk_score > 0
    assert report.risk_band in ("low", "medium", "high")
    assert report.risk_factors


def test_impact_without_changes_is_empty():
    report = analyze_impact(build_graph(SNAPSHOT), [])
    assert report.risk_score == 0 and report.impacted_modules == []


def test_impact_penalises_untested_blast_radius():
    files = [SourceFile("a.py", "import b\n"), SourceFile("b.py", "x=1\n")]
    report = analyze_impact(build_graph(files), ["b.py"])
    assert any("No affected tests" in factor for factor in report.risk_factors)


def test_impact_unknown_paths_are_reported_not_ignored():
    report = analyze_impact(build_graph(SNAPSHOT), ["not/in/repo.py"])
    assert report.unknown_changed == ["not/in/repo.py"]


# --- architecture ---------------------------------------------------------

def test_architecture_reports_cycle_and_orphan():
    files = [
        SourceFile("a.py", "import b\n"),
        SourceFile("b.py", "import a\n"),
        SourceFile("lonely.py", "x=1\n"),
    ]
    findings = analyze_architecture(build_graph(files), files)
    kinds = {finding.kind for finding in findings}
    assert "circular_dependency" in kinds
    assert "orphan_module" in kinds


def test_layer_violation_is_high_severity():
    files = [
        SourceFile("api/routes.py", "from analyzer import core\n"),
        SourceFile("analyzer/core.py", "x=1\n"),
    ]
    findings = analyze_architecture(build_graph(files), files, [("api", "analyzer")])
    violations = [finding for finding in findings if finding.kind == "layer_violation"]
    assert violations and violations[0].severity == "high"


def test_stable_module_depending_on_unstable_module_is_flagged():
    files = [
        SourceFile("hub.py", "import fragile\n"),
        SourceFile("fragile.py", "import dep1\nimport dep2\n"),
        SourceFile("dep1.py", "x=1\n"),
        SourceFile("dep2.py", "y=2\n"),
        SourceFile("user1.py", "import hub\n"),
        SourceFile("user2.py", "import hub\n"),
    ]
    findings = find_cycles(build_graph(files))
    assert findings == []
    all_findings = analyze_architecture(build_graph(files), files)
    assert any(finding.kind == "unstable_dependency" for finding in all_findings)


# --- debt -----------------------------------------------------------------

def test_debt_scores_duplication_and_cycle_membership():
    duplicated = "\n".join(f"value_{i} = compute_{i}(input_{i})" for i in range(40))
    files = [
        SourceFile("one.py", duplicated),
        SourceFile("two.py", duplicated),
        SourceFile("a.py", "import b\n"),
        SourceFile("b.py", "import a\n"),
    ]
    report = analyze_debt(build_graph(files), files)
    by_path = {item.path: item for item in report.files}
    assert by_path["one.py"].duplicate_group == by_path["two.py"].duplicate_group
    assert by_path["one.py"].debt_score >= 20
    assert by_path["a.py"].in_cycle
    assert report.duplicate_groups == 1


# --- service --------------------------------------------------------------

def test_service_summary_and_shape():
    report = analyze_repository(SNAPSHOT, ["app/models.py"])
    payload = report.to_dict()
    assert payload["summary"]["files"] == 6
    assert payload["summary"]["importEdges"] >= 4
    assert payload["impact"]["changed"] == ["app/models.py"]
    assert "debt" in payload and "architecture" in payload


def test_service_rejects_empty_and_binary_payloads():
    with pytest.raises(ValueError):
        analyze_repository([])
    with pytest.raises(ValueError):
        analyze_repository([SourceFile("a.py", "x\x00y")])


def test_service_rejects_oversized_file_count():
    files = [SourceFile(f"f{i}.py", "x=1\n") for i in range(MAX_FILES + 1)]
    with pytest.raises(ValueError):
        analyze_repository(files)


# --- API ------------------------------------------------------------------

def test_repo_intel_requires_authentication(client):
    response = client.post(
        f"{API_PREFIX}/repo-intel/analyze",
        json={"files": [{"path": "a.py", "content": "x=1\n"}]},
    )
    assert response.status_code == 401


def test_repo_intel_endpoint_returns_report(client):
    token = register_and_get_token(client)
    response = client.post(
        f"{API_PREFIX}/repo-intel/analyze",
        headers=auth_header(token),
        json={
            "files": [
                {"path": "app/main.py", "content": "from app.service import run\n"},
                {"path": "app/service.py", "content": "VALUE = 1\n"},
                {"path": "tests/test_service.py", "content": "from app.service import run\n"},
            ],
            "changed_paths": ["app/service.py"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["impact"]["changed"] == ["app/service.py"]
    assert body["summary"]["files"] == 3


def test_repo_intel_endpoint_rejects_traversal_path(client):
    token = register_and_get_token(client)
    response = client.post(
        f"{API_PREFIX}/repo-intel/analyze",
        headers=auth_header(token),
        json={"files": [{"path": "../secret.py", "content": "x=1\n"}]},
    )
    assert response.status_code == 400
