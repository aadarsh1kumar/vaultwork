from tests.helpers import auth_headers, fund_milestone, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Dispute test project",
    "description": "Build a customer support ticketing widget with email notifications.",
    "total_budget": "1500.00",
    "currency": "INR",
}


def _setup_funded_and_submitted(client, monkeypatch, client_email, freelancer_email):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
    monkeypatch.setattr("app.services.ai_dispute_assistant.settings.OPENAI_API_KEY", None)

    client_token, _ = register_and_get_token(client, client_email, role="client")
    freelancer_token, freelancer_id = register_and_get_token(
        client, freelancer_email, role="freelancer"
    )
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(client_token)
    ).json()
    gen = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(client_token),
    ).json()
    milestone = gen["milestones"][0]
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    fund_milestone(client, client_token, milestone["id"])
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Ticketing widget done, notifications pending."},
        headers=auth_headers(freelancer_token),
    )
    return client_token, freelancer_token, project, milestone


def test_client_can_raise_dispute_on_milestone(client, monkeypatch):
    client_token, _freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient@example.com", "disputefreelancer@example.com"
    )
    resp = client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Email notifications were never implemented as agreed.",
        },
        headers=auth_headers(client_token),
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["status"] == "open"
    assert data["ai_dispute_summary"] is not None
    assert "no OPENAI_API_KEY" in data["ai_dispute_summary"]
    assert "notifications" in data["ai_dispute_summary"].lower()


def test_raising_dispute_marks_project_and_milestone_disputed(client, monkeypatch):
    client_token, _freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient2@example.com", "disputefreelancer2@example.com"
    )
    client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Work is incomplete and past deadline.",
        },
        headers=auth_headers(client_token),
    )
    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(client_token))
    assert detail.json()["status"] == "disputed"
    disputed_milestone = next(
        m for m in detail.json()["milestones"] if m["id"] == milestone["id"]
    )
    assert disputed_milestone["status"] == "disputed"


def test_freelancer_can_also_raise_dispute(client, monkeypatch):
    _client_token, freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient3@example.com", "disputefreelancer3@example.com"
    )
    resp = client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Client is refusing to review my submission for two weeks.",
        },
        headers=auth_headers(freelancer_token),
    )
    assert resp.status_code == 201


def test_non_participant_cannot_raise_dispute(client, monkeypatch):
    _client_token, _freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient4@example.com", "disputefreelancer4@example.com"
    )
    intruder_token, _ = register_and_get_token(
        client, "disputeintruder@example.com", role="client"
    )
    resp = client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "I have nothing to do with this project.",
        },
        headers=auth_headers(intruder_token),
    )
    assert resp.status_code == 403


def test_get_dispute_by_id(client, monkeypatch):
    client_token, _freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient5@example.com", "disputefreelancer5@example.com"
    )
    created = client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Quality does not match the agreed spec.",
        },
        headers=auth_headers(client_token),
    ).json()

    resp = client.get(f"/api/v1/disputes/{created['id']}", headers=auth_headers(client_token))
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_non_participant_cannot_view_dispute(client, monkeypatch):
    client_token, _freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient6@example.com", "disputefreelancer6@example.com"
    )
    created = client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Quality does not match the agreed spec.",
        },
        headers=auth_headers(client_token),
    ).json()
    intruder_token, _ = register_and_get_token(
        client, "disputeviewintruder@example.com", role="client"
    )
    resp = client.get(f"/api/v1/disputes/{created['id']}", headers=auth_headers(intruder_token))
    assert resp.status_code == 403


def test_list_disputes_by_project(client, monkeypatch):
    client_token, _freelancer_token, project, milestone = _setup_funded_and_submitted(
        client, monkeypatch, "disputeclient7@example.com", "disputefreelancer7@example.com"
    )
    client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "First reason for dispute here.",
        },
        headers=auth_headers(client_token),
    )
    resp = client.get(
        f"/api/v1/disputes/by-project/{project['id']}", headers=auth_headers(client_token)
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_dispute_without_milestone_covers_whole_project(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    monkeypatch.setattr("app.services.ai_dispute_assistant.settings.OPENAI_API_KEY", None)
    client_token, _ = register_and_get_token(
        client, "projectdisputeclient@example.com", role="client"
    )
    project = client.post(
        "/api/v1/projects",
        json={
            "title": "General dispute project",
            "description": "A project with a broader disagreement not tied to one milestone.",
            "total_budget": "500.00",
            "currency": "INR",
        },
        headers=auth_headers(client_token),
    ).json()

    resp = client.post(
        "/api/v1/disputes",
        json={"project_id": project["id"], "reason": "General disagreement about scope."},
        headers=auth_headers(client_token),
    )
    assert resp.status_code == 201
    assert resp.json()["milestone_id"] is None
