from decimal import Decimal

from tests.helpers import auth_headers, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Landing page redesign",
    "description": "Redesign our marketing landing page with a new hero section, "
    "pricing table, and testimonials carousel.",
    "total_budget": "1200.00",
    "currency": "INR",
}


def test_create_project_as_client(client):
    token, _ = register_and_get_token(client, "client1@example.com", role="client")
    resp = client.post("/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token))

    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["title"] == PROJECT_PAYLOAD["title"]
    assert data["status"] == "draft"
    assert Decimal(data["total_budget"]) == Decimal("1200.00")


def test_freelancer_cannot_create_project(client):
    token, _ = register_and_get_token(client, "free1@example.com", role="freelancer")
    resp = client.post("/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token))

    assert resp.status_code == 403


def test_create_project_requires_auth(client):
    resp = client.post("/api/v1/projects", json=PROJECT_PAYLOAD)
    assert resp.status_code == 401


def test_list_projects_only_shows_own(client):
    token_a, _ = register_and_get_token(client, "clienta@example.com", role="client")
    token_b, _ = register_and_get_token(client, "clientb@example.com", role="client")

    client.post("/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token_a))

    resp_a = client.get("/api/v1/projects", headers=auth_headers(token_a))
    resp_b = client.get("/api/v1/projects", headers=auth_headers(token_b))

    assert len(resp_a.json()) == 1
    assert len(resp_b.json()) == 0


def test_get_project_forbidden_for_non_owner(client):
    token_a, _ = register_and_get_token(client, "ownera@example.com", role="client")
    token_b, _ = register_and_get_token(client, "ownerb@example.com", role="client")

    created = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token_a)
    ).json()

    resp = client.get(f"/api/v1/projects/{created['id']}", headers=auth_headers(token_b))
    assert resp.status_code == 403


def test_generate_milestones_uses_fallback_without_openai_key(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    token, _ = register_and_get_token(client, "gen1@example.com", role="client")
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token)
    ).json()

    resp = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(token),
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ai_generated"] is False
    assert len(data["milestones"]) == 4
    total = sum(Decimal(m["amount"]) for m in data["milestones"])
    assert total == Decimal("1200.00")
    for m in data["milestones"]:
        assert m["status"] == "pending"


def test_generate_milestones_replaces_previous_draft(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    token, _ = register_and_get_token(client, "gen2@example.com", role="client")
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token)
    ).json()

    client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(token),
    )
    second = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(token),
    )

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(token)).json()
    assert len(detail["milestones"]) == len(second.json()["milestones"]) == 4


def test_cannot_generate_milestones_for_someone_elses_project(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    token_a, _ = register_and_get_token(client, "genownera@example.com", role="client")
    token_b, _ = register_and_get_token(client, "genownerb@example.com", role="client")
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token_a)
    ).json()

    resp = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(token_b),
    )
    assert resp.status_code == 403
