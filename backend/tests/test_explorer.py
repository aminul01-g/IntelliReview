"""Tests for the knowledge explorer (Slice C)."""

import pytest

from backend.repo_intel.explorer import explore_repository, tokenize
from backend.repo_intel.graph import SourceFile

FILES = [
    SourceFile(path="app/api.py", content=(
        "from app.services import rank_items\n\n"
        "def handle_rank_request(request):\n"
        "    \"\"\"Rank items for a search request.\"\"\"\n"
        "    return rank_items(request)\n"
    )),
    SourceFile(path="app/services.py", content=(
        "def rank_items(request):\n"
        "    \"\"\"Score and order items.\"\"\"\n"
        "    return []\n\n"
        "class Ranker:\n"
        "    def score(self, item):\n"
        "        return 0\n"
    )),
    SourceFile(path="app/util.js", content=(
        "function formatLabel(value) { return String(value); }\n"
        "const helper = (x) => x + 1;\n"
    )),
]


def test_tokenize_splits_camel_snake_and_paths():
    assert tokenize("rankItems_now") == ["rank", "items", "now"]
    assert tokenize("app/services.py") == ["app", "services", "py"]


def test_explore_search_ranks_symbol_name_match_first():
    result = explore_repository(FILES, query="rank items")
    assert result["symbolResults"], "expected ranked symbol hits"
    top = result["symbolResults"][0]
    assert top["name"] == "rank_items"
    assert top["score"] >= 10
    assert top["matchedOn"]


def test_explore_outline_lists_symbols_per_file():
    result = explore_repository(FILES)
    outline = {entry["path"]: entry for entry in result["outline"]}
    api_names = {s["name"] for s in outline["app/api.py"]["symbols"]}
    assert "handle_rank_request" in api_names
    svc = {s["name"]: s["kind"] for s in outline["app/services.py"]["symbols"]}
    assert svc["Ranker"] == "class"
    assert svc["score"] == "method"
    js_names = {s["name"] for s in outline["app/util.js"]["symbols"]}
    assert "formatLabel" in js_names and "helper" in js_names
    assert result["summary"]["symbols"] >= 5


def test_explore_neighbors_use_import_graph():
    result = explore_repository(FILES, path="app/api.py")
    neighbors = result["neighbors"]
    assert "app/services.py" in neighbors["imports"]
    assert neighbors["fanOut"] >= 1


def test_explore_unknown_path_rejected():
    with pytest.raises(ValueError, match="not in snapshot"):
        explore_repository(FILES, path="app/missing.py")
