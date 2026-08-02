from tests.helpers import auth_headers, fund_milestone, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Admin test project",
    "description": "Build a data export tool with scheduled reports for finance team.",
    "total_budget": "1000.00",
    "currency": "INR",
}


def _setup_disputed_milestone(client, monkeypatch, client_email, freelancer_email):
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
        json={"submission_notes": "Export tool implemented."},
        headers=auth_headers(freelancer_token),
    )
    dispute = client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Scheduled reports feature is missing entirely.",
        },
        headers=auth_headers(client_token),
    ).json()
    return client_token, freelancer_token, project, milestone, dispute


def _get_admin_token(client, monkeypatch, email="admin@example.com"):
    return register_and_get_token(client, email, role="admin")[0]


def test_non_admin_cannot_access_admin_routes(client, monkeypatch):
    client_token, _ = register_and_get_token(client, "notadmin@example.com", role="client")
    resp = client.get("/api/v1/admin/users", headers=auth_headers(client_token))
    assert resp.status_code == 403


def test_admin_can_list_users(client, monkeypatch):
    register_and_get_token(client, "someclient@example.com", role="client")
    admin_token = _get_admin_token(client, monkeypatch)
    resp = client.get("/api/v1/admin/users", headers=auth_headers(admin_token))
    assert resp.status_code == 200
    emails = [u["email"] for u in resp.json()]
    assert "someclient@example.com" in emails
    assert "admin@example.com" in emails


def test_admin_can_filter_users_by_role(client, monkeypatch):
    register_and_get_token(client, "filterclient@example.com", role="client")
    register_and_get_token(client, "filterfreelancer@example.com", role="freelancer")
    admin_token = _get_admin_token(client, monkeypatch, "filteradmin@example.com")

    resp = client.get(
        "/api/v1/admin/users", params={"role": "freelancer"}, headers=auth_headers(admin_token)
    )
    assert resp.status_code == 200
    assert all(u["role"] == "freelancer" for u in resp.json())


def test_admin_can_deactivate_a_user(client, monkeypatch):
    _, user_id = register_and_get_token(client, "deactivateme@example.com", role="client")
    admin_token = _get_admin_token(client, monkeypatch, "deactivateadmin@example.com")

    resp = client.patch(
        f"/api/v1/admin/users/{user_id}/active-status",
        json={"is_active": False},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False

    # Deactivated user can no longer log in
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "deactivateme@example.com", "password": "SuperSecret123"},
    )
    assert login.status_code == 403


def test_admin_cannot_deactivate_admin_account(client, monkeypatch):
    admin_token = _get_admin_token(client, monkeypatch, "selfadmin@example.com")
    _, other_admin_id = register_and_get_token(
        client, "otheradmin@example.com", role="admin"
    )
    resp = client.patch(
        f"/api/v1/admin/users/{other_admin_id}/active-status",
        json={"is_active": False},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 400


def test_admin_can_list_all_projects(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    client_token, _ = register_and_get_token(client, "projlistclient@example.com", role="client")
    client.post("/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(client_token))
    admin_token = _get_admin_token(client, monkeypatch, "projlistadmin@example.com")

    resp = client.get("/api/v1/admin/projects", headers=auth_headers(admin_token))
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_admin_can_list_and_view_disputes(client, monkeypatch):
    _, _, _project, _milestone, dispute = _setup_disputed_milestone(
        client, monkeypatch, "listdisputeclient@example.com", "listdisputefreelancer@example.com"
    )
    admin_token = _get_admin_token(client, monkeypatch, "listdisputeadmin@example.com")

    listed = client.get("/api/v1/admin/disputes", headers=auth_headers(admin_token))
    assert listed.status_code == 200
    assert any(d["id"] == dispute["id"] for d in listed.json())

    detail = client.get(
        f"/api/v1/admin/disputes/{dispute['id']}", headers=auth_headers(admin_token)
    )
    assert detail.status_code == 200
    assert detail.json()["ai_dispute_summary"] is not None


def test_admin_resolve_release_to_freelancer_pays_out_and_releases_escrow(client, monkeypatch):
    client_token, _, project, milestone, dispute = _setup_disputed_milestone(
        client, monkeypatch, "releaseclient@example.com", "releasefreelancer@example.com"
    )
    admin_token = _get_admin_token(client, monkeypatch, "releaseadmin@example.com")

    resp = client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={
            "resolution": "release_to_freelancer",
            "admin_resolution_notes": "Reviewed the repo, feature was present.",
        },
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "resolved_freelancer"

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(client_token))
    resolved_milestone = next(
        m for m in detail.json()["milestones"] if m["id"] == milestone["id"]
    )
    assert resolved_milestone["status"] == "approved"


def test_admin_resolve_refund_to_client(client, monkeypatch):
    client_token, _, project, milestone, dispute = _setup_disputed_milestone(
        client, monkeypatch, "refundclient@example.com", "refundfreelancer@example.com"
    )
    admin_token = _get_admin_token(client, monkeypatch, "refundadmin@example.com")

    resp = client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={
            "resolution": "refund_to_client",
            "admin_resolution_notes": "Feature genuinely missing, refunding client.",
        },
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved_client"

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(client_token))
    resolved_milestone = next(
        m for m in detail.json()["milestones"] if m["id"] == milestone["id"]
    )
    assert resolved_milestone["status"] == "rejected"


def test_admin_resolve_dismissed_moves_no_money(client, monkeypatch):
    client_token, _, project, milestone, dispute = _setup_disputed_milestone(
        client, monkeypatch, "dismissclient@example.com", "dismissfreelancer@example.com"
    )
    admin_token = _get_admin_token(client, monkeypatch, "dismissadmin@example.com")

    resp = client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={"resolution": "dismissed", "admin_resolution_notes": "Insufficient grounds."},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "closed"

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(client_token))
    resolved_milestone = next(
        m for m in detail.json()["milestones"] if m["id"] == milestone["id"]
    )
    # Back to submitted (was submitted before the dispute), not money-settled.
    assert resolved_milestone["status"] == "submitted"


def test_cannot_resolve_already_resolved_dispute(client, monkeypatch):
    _, _, _project, _milestone, dispute = _setup_disputed_milestone(
        client,
        monkeypatch,
        "doubleresolveclient@example.com",
        "doubleresolvefreelancer@example.com",
    )
    admin_token = _get_admin_token(client, monkeypatch, "doubleresolveadmin@example.com")
    client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={"resolution": "dismissed", "admin_resolution_notes": "First resolution."},
        headers=auth_headers(admin_token),
    )
    resp = client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={"resolution": "dismissed", "admin_resolution_notes": "Second attempt."},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 409


def test_cannot_release_money_on_project_level_dispute(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    monkeypatch.setattr("app.services.ai_dispute_assistant.settings.OPENAI_API_KEY", None)
    client_token, _ = register_and_get_token(
        client, "projectlevelclient@example.com", role="client"
    )
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(client_token)
    ).json()
    dispute = client.post(
        "/api/v1/disputes",
        json={"project_id": project["id"], "reason": "General disagreement, no milestone yet."},
        headers=auth_headers(client_token),
    ).json()
    admin_token = _get_admin_token(client, monkeypatch, "projectleveladmin@example.com")

    resp = client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={
            "resolution": "release_to_freelancer",
            "admin_resolution_notes": "Not applicable here.",
        },
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 409
