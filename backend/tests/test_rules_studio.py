"""Rules Studio evaluate must surface invalid definitions instead of a
false-clean "0 violations" (live bug found 2026-12-10)."""

from backend.config.settings import settings

API_PREFIX = settings.API_PREFIX


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register(client, email: str) -> str:
    response = client.post(f"{API_PREFIX}/auth/register", json={"email": email, "password": "StrongPass123!"})
    assert response.status_code == 201
    return response.json()["access_token"]


def _evaluate(client, headers, yaml_def: str):
    return client.post(
        f"{API_PREFIX}/rules-studio/evaluate",
        json={"yaml_definition": yaml_def, "code": "result = eval(x)\n", "language": "python"},
        headers=headers,
    )


def test_invalid_yaml_is_400_not_false_clean(client):
    headers = _auth(_register(client, "rules-bad@example.com"))
    response = _evaluate(client, headers, 'name: [unclosed\nseverity: bogus\npattern: "("\n')
    assert response.status_code == 400
    assert "Invalid rule YAML" in response.json()["detail"]


def test_bogus_severity_and_bad_regex_are_400(client):
    headers = _auth(_register(client, "rules-bad2@example.com"))
    bad_severity = _evaluate(client, headers, 'name: r1\nseverity: bogus\npattern: "eval"\nmessage: "m"\n')
    assert bad_severity.status_code == 400
    assert "invalid severity" in bad_severity.json()["detail"]

    bad_regex = _evaluate(client, headers, 'name: r2\nseverity: high\npattern: "("\nmessage: "m"\n')
    assert bad_regex.status_code == 400
    assert "invalid regex" in bad_regex.json()["detail"]

    no_pattern = _evaluate(client, headers, 'name: r3\nseverity: high\nmessage: "m"\n')
    assert no_pattern.status_code == 400
    assert "no pattern" in no_pattern.json()["detail"]


def test_valid_rule_still_evaluates(client):
    headers = _auth(_register(client, "rules-good@example.com"))
    response = _evaluate(
        client, headers,
        'name: no_eval\nseverity: critical\npattern: "eval\\\\(.*\\\\)"\nmessage: "no eval"\nsuggestion: "avoid"\n',
    )
    assert response.status_code == 200
    assert len(response.json()["findings"]) == 1


def test_create_rule_rejects_invalid_yaml(client):
    headers = _auth(_register(client, "rules-create@example.com"))
    project = client.post(
        f"{API_PREFIX}/projects",
        json={"name": "P1", "repository_url": "https://github.com/x/y", "description": "d"},
        headers=headers,
    )
    assert project.status_code in (200, 201), project.text
    project_id = project.json()["id"]
    bad = client.post(
        f"{API_PREFIX}/projects/{project_id}/custom-rules",
        json={"name": "broken", "definition_yaml": 'name: [unclosed\nseverity: bogus\npattern: "("\n'},
        headers=headers,
    )
    assert bad.status_code == 400
    assert "Invalid rule" in bad.json()["detail"]
    good = client.post(
        f"{API_PREFIX}/projects/{project_id}/custom-rules",
        json={"name": "ok", "definition_yaml": 'name: ok\nseverity: high\npattern: "eval"\nmessage: "m"\n'},
        headers=headers,
    )
    assert good.status_code in (200, 201), good.text


def test_empty_code_submission_rejected(client):
    headers = _auth(_register(client, "rules-empty@example.com"))
    for code in ("", "   \n\t\n"):
        response = client.post(
            f"{API_PREFIX}/review/analyze",
            json={"code": code, "language": "python", "file_path": "x.py"},
            headers=headers,
        )
        assert response.status_code == 400
        assert "Code is empty" in response.json()["detail"]
