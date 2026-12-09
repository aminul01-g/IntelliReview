from backend.config.settings import settings

API_PREFIX = settings.API_PREFIX


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_and_get_token(client, email: str, password: str) -> str:
    response = client.post(
        f"{API_PREFIX}/auth/register",
        json={"email": email, "password": password},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_register_login_refresh_get_me(client):
    email = "routeuser@example.com"
    password = "StrongPass123!"

    register_response = client.post(
        f"{API_PREFIX}/auth/register",
        json={"email": email, "password": password},
    )
    assert register_response.status_code == 201
    register_data = register_response.json()
    assert "access_token" in register_data
    assert "refresh_token" in register_data

    login_response = client.post(
        f"{API_PREFIX}/auth/login",
        json={"email": email, "password": password},
    )
    assert login_response.status_code == 200
    login_data = login_response.json()
    assert login_data["access_token"]
    assert login_data["refresh_token"]

    me_response = client.get(
        f"{API_PREFIX}/auth/me",
        headers=auth_header(login_data["access_token"]),
    )
    assert me_response.status_code == 200
    me_data = me_response.json()
    assert me_data["email"] == email

    refresh_response = client.post(
        f"{API_PREFIX}/auth/refresh",
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert refresh_response.status_code == 200
    refresh_data = refresh_response.json()
    assert refresh_data["access_token"]
    assert refresh_data["refresh_token"]


def test_register_duplicate_email_returns_400(client):
    payload = {"email": "duplicate@example.com", "password": "StrongPass123!"}
    first_response = client.post(f"{API_PREFIX}/auth/register", json=payload)
    assert first_response.status_code == 201

    second_response = client.post(f"{API_PREFIX}/auth/register", json=payload)
    assert second_response.status_code == 400
    assert second_response.json()["detail"] == "Email is already registered"


def test_project_crud_workflow(client):
    email = "projectuser@example.com"
    password = "StrongPass123!"

    register_response = client.post(
        f"{API_PREFIX}/auth/register",
        json={"email": email, "password": password},
    )
    assert register_response.status_code == 201
    token = register_response.json()["access_token"]

    project_payload = {
        "name": "Test Project",
        "description": "A test project.",
        "repository_url": "https://example.com/repo.git",
        "plan_md": "# My Plan\n- Test rule configuration",
    }

    create_response = client.post(
        f"{API_PREFIX}/projects",
        headers=auth_header(token),
        json=project_payload,
    )
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["name"] == project_payload["name"]
    assert created["repository_url"] == project_payload["repository_url"]

    list_response = client.get(f"{API_PREFIX}/projects", headers=auth_header(token))
    assert list_response.status_code == 200
    projects = list_response.json()
    assert len(projects) == 1
    project_id = projects[0]["id"]

    update_response = client.patch(
        f"{API_PREFIX}/projects/{project_id}",
        headers=auth_header(token),
        json={"name": "Updated Project Name"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated Project Name"

    delete_response = client.delete(
        f"{API_PREFIX}/projects/{project_id}",
        headers=auth_header(token),
    )
    assert delete_response.status_code == 200
    assert delete_response.json()["message"] == "Project deleted successfully"

    final_list_response = client.get(f"{API_PREFIX}/projects", headers=auth_header(token))
    assert final_list_response.status_code == 200
    assert final_list_response.json() == []


def test_project_custom_rules_can_be_created_and_listed(client):
    email = "ruleuser@example.com"
    password = "StrongPass123!"

    register_response = client.post(
        f"{API_PREFIX}/auth/register",
        json={"email": email, "password": password},
    )
    assert register_response.status_code == 201
    token = register_response.json()["access_token"]

    project_response = client.post(
        f"{API_PREFIX}/projects",
        headers=auth_header(token),
        json={"name": "Rule Project"},
    )
    assert project_response.status_code == 201
    project_id = project_response.json()["id"]

    custom_rule_payload = {
        "name": "No Print Statements",
        "definition_yaml": "rules:\n  - id: no_print\n    pattern: \"print\"\n    description: Avoid print statements in production code\n",
    }
    create_rule_response = client.post(
        f"{API_PREFIX}/projects/{project_id}/custom-rules",
        headers=auth_header(token),
        json=custom_rule_payload,
    )
    assert create_rule_response.status_code == 200
    assert create_rule_response.json()["name"] == custom_rule_payload["name"]

    list_rules_response = client.get(
        f"{API_PREFIX}/projects/{project_id}/custom-rules",
        headers=auth_header(token),
    )
    assert list_rules_response.status_code == 200
    rules = list_rules_response.json()
    assert len(rules) == 1
    assert rules[0]["definition_yaml"] == custom_rule_payload["definition_yaml"]


def test_review_analyze_and_feedback_workflow(client):
    token = register_and_get_token(client, "reviewuser@example.com", "StrongPass123!")
    code = """
user_input = input('id: ')
query = f\"SELECT * FROM users WHERE id = {user_input}\"
execute(query)
print('done')
"""

    analyze_response = client.post(
        f"{API_PREFIX}/review/analyze",
        headers=auth_header(token),
        json={"code": code, "language": "python", "file_path": "unsafe.py"},
    )
    assert analyze_response.status_code == 200
    analyze_data = analyze_response.json()
    assert analyze_data["status"] == "completed"
    assert analyze_data["language"] == "python"
    assert analyze_data["analysis_id"] > 0
    assert "metrics" in analyze_data
    assert "issues" in analyze_data

    # Record ignore pattern and feedback for the created analysis
    ignore_response = client.post(
        f"{API_PREFIX}/review/ignore-pattern",
        headers=auth_header(token),
        json={"project_id": None, "rule_id": "CWE-89"},
    )
    assert ignore_response.status_code == 200
    assert "ignored" in ignore_response.json()["message"]

    feedback_response = client.post(
        f"{API_PREFIX}/review/feedback",
        headers=auth_header(token),
        json={
            "analysis_id": analyze_data["analysis_id"],
            "rule_id": "CWE-89",
            "feedback_type": "ACCEPT",
            "suggested_fix": "Use parameterized queries instead of string interpolation.",
        },
    )
    assert feedback_response.status_code == 200
    assert feedback_response.json()["message"] == "Feedback recorded successfully."

    history_response = client.get(f"{API_PREFIX}/history", headers=auth_header(token))
    assert history_response.status_code == 200
    history = history_response.json()
    assert any(item["analysis_id"] == analyze_data["analysis_id"] for item in history)


def test_rules_studio_and_research_endpoints(client):
    token = register_and_get_token(client, "researchuser@example.com", "StrongPass123!")

    studio_response = client.post(
        f"{API_PREFIX}/rules-studio/evaluate",
        headers=auth_header(token),
        json={
            "yaml_definition": "rules:\n  - id: no_print\n    pattern: \"print\"\n    description: Avoid print statements in production code\n",
            "code": "print('hello world')",
            "language": "python",
        },
    )
    assert studio_response.status_code == 200
    studio_data = studio_response.json()
    assert "findings" in studio_data
    assert "matched_lines" in studio_data

    metrics_response = client.get(f"{API_PREFIX}/metrics/dashboard", headers=auth_header(token))
    assert metrics_response.status_code == 200
    metrics_data = metrics_response.json()
    assert metrics_data["total_scanned"] == 0
    assert metrics_data["total_issues"] == 0
    assert metrics_data["language_usage"] == {}

    threshold_response = client.get(f"{API_PREFIX}/research/threshold-sweep", headers=auth_header(token))
    assert threshold_response.status_code == 200
    threshold_data = threshold_response.json()
    assert len(threshold_data) == 11

    heatmap_response = client.get(f"{API_PREFIX}/research/heatmap", headers=auth_header(token))
    assert heatmap_response.status_code == 200
    heatmap_data = heatmap_response.json()
    assert isinstance(heatmap_data, list)

    deduced_response = client.get(f"{API_PREFIX}/research/deduced-patterns", headers=auth_header(token))
    assert deduced_response.status_code == 200
    deduced_data = deduced_response.json()
    assert "summary" in deduced_data
    assert "statistics" in deduced_data


def test_profile_api_key_and_password_management(client):
    token = register_and_get_token(client, "profileuser@example.com", "StrongPass123!")

    create_key_response = client.post(
        f"{API_PREFIX}/profile/api-keys",
        headers=auth_header(token),
        json={"name": "CI Token"},
    )
    assert create_key_response.status_code == 200
    key_data = create_key_response.json()
    assert key_data["api_key"].startswith("ir_")
    key_id = key_data["id"]

    list_keys_response = client.get(f"{API_PREFIX}/profile/api-keys", headers=auth_header(token))
    assert list_keys_response.status_code == 200
    keys = list_keys_response.json()
    assert any(k["id"] == key_id for k in keys)

    delete_key_response = client.delete(f"{API_PREFIX}/profile/api-keys/{key_id}", headers=auth_header(token))
    assert delete_key_response.status_code == 200
    assert delete_key_response.json()["message"] == "API key revoked successfully."

    list_keys_after_response = client.get(f"{API_PREFIX}/profile/api-keys", headers=auth_header(token))
    assert list_keys_after_response.status_code == 200
    assert list_keys_after_response.json() == []

    change_password_response = client.post(
        f"{API_PREFIX}/profile/change-password",
        headers=auth_header(token),
        json={"old_password": "StrongPass123!", "new_password": "NewStrongPass123!"},
    )
    assert change_password_response.status_code == 200
    assert change_password_response.json()["message"] == "Password changed successfully"
