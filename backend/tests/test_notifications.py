from tests.helpers import auth_headers, fund_milestone, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Notification test project",
    "description": "Build a shared calendar sync tool for two connected teams.",
    "total_budget": "900.00",
    "currency": "INR",
}


def _setup(client, monkeypatch, client_email, freelancer_email):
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
    return client_token, freelancer_token, freelancer_id, project, milestone


def test_assigning_freelancer_notifies_them(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, _milestone = _setup(
        client,
        monkeypatch,
        "notifyassignclient@example.com",
        "notifyassignfreelancer@example.com",
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )

    resp = client.get("/api/v1/notifications", headers=auth_headers(freelancer_token))
    assert resp.status_code == 200
    notifications = resp.json()
    assert any(n["type"] == "freelancer_assigned" for n in notifications)


def test_submitting_milestone_notifies_client(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, milestone = _setup(
        client,
        monkeypatch,
        "notifysubmitclient@example.com",
        "notifysubmitfreelancer@example.com",
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    fund_milestone(client, client_token, milestone["id"])
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Calendar sync works both ways now."},
        headers=auth_headers(freelancer_token),
    )

    resp = client.get("/api/v1/notifications", headers=auth_headers(client_token))
    assert any(n["type"] == "milestone_submitted" for n in resp.json())


def test_approving_milestone_notifies_freelancer_of_approval_and_payment(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, milestone = _setup(
        client,
        monkeypatch,
        "notifyapproveclient@example.com",
        "notifyapprovefreelancer@example.com",
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    fund_milestone(client, client_token, milestone["id"])
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Done."},
        headers=auth_headers(freelancer_token),
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "approved"},
        headers=auth_headers(client_token),
    )

    resp = client.get("/api/v1/notifications", headers=auth_headers(freelancer_token))
    types = [n["type"] for n in resp.json()]
    assert "milestone_approved" in types
    assert "payment_released" in types


def test_revision_requested_notifies_freelancer(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, milestone = _setup(
        client, monkeypatch, "notifyrevclient@example.com", "notifyrevfreelancer@example.com"
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    fund_milestone(client, client_token, milestone["id"])
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "First pass."},
        headers=auth_headers(freelancer_token),
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "revision_requested", "notes": "Please fix sync direction."},
        headers=auth_headers(client_token),
    )

    resp = client.get("/api/v1/notifications", headers=auth_headers(freelancer_token))
    assert any(n["type"] == "revision_requested" for n in resp.json())


def test_dispute_opened_notifies_other_party(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, milestone = _setup(
        client,
        monkeypatch,
        "notifydisputeclient@example.com",
        "notifydisputefreelancer@example.com",
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    fund_milestone(client, client_token, milestone["id"])
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Done."},
        headers=auth_headers(freelancer_token),
    )
    client.post(
        "/api/v1/disputes",
        json={
            "project_id": project["id"],
            "milestone_id": milestone["id"],
            "reason": "Sync direction is backwards from what we agreed.",
        },
        headers=auth_headers(client_token),
    )

    resp = client.get("/api/v1/notifications", headers=auth_headers(freelancer_token))
    assert any(n["type"] == "dispute_opened" for n in resp.json())


def test_unread_count_and_mark_read(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, _milestone = _setup(
        client, monkeypatch, "notifyreadclient@example.com", "notifyreadfreelancer@example.com"
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )

    count_resp = client.get(
        "/api/v1/notifications/unread-count", headers=auth_headers(freelancer_token)
    )
    assert count_resp.json()["unread_count"] == 1

    notifications = client.get(
        "/api/v1/notifications", headers=auth_headers(freelancer_token)
    ).json()
    notif_id = notifications[0]["id"]

    mark_resp = client.patch(
        f"/api/v1/notifications/{notif_id}/read", headers=auth_headers(freelancer_token)
    )
    assert mark_resp.status_code == 200
    assert mark_resp.json()["is_read"] is True

    count_after = client.get(
        "/api/v1/notifications/unread-count", headers=auth_headers(freelancer_token)
    )
    assert count_after.json()["unread_count"] == 0


def test_mark_all_read(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, milestone = _setup(
        client,
        monkeypatch,
        "notifymarkallclient@example.com",
        "notifymarkallfreelancer@example.com",
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    fund_milestone(client, client_token, milestone["id"])
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Done."},
        headers=auth_headers(freelancer_token),
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "approved"},
        headers=auth_headers(client_token),
    )

    resp = client.post(
        "/api/v1/notifications/mark-all-read", headers=auth_headers(freelancer_token)
    )
    assert resp.status_code == 200
    assert resp.json()["unread_count"] == 0

    listed = client.get(
        "/api/v1/notifications",
        params={"unread_only": True},
        headers=auth_headers(freelancer_token),
    )
    assert listed.json() == []


def test_notifications_are_private_to_the_user(client, monkeypatch):
    client_token, _freelancer_token, freelancer_id, project, _milestone = _setup(
        client, monkeypatch, "notifyprivclient@example.com", "notifyprivfreelancer@example.com"
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )

    client_notifs = client.get(
        "/api/v1/notifications", headers=auth_headers(client_token)
    ).json()
    # The client didn't get a "freelancer_assigned" notification - that went
    # to the freelancer.
    assert not any(n["type"] == "freelancer_assigned" for n in client_notifs)


def test_cannot_mark_someone_elses_notification_read(client, monkeypatch):
    client_token, freelancer_token, freelancer_id, project, _milestone = _setup(
        client,
        monkeypatch,
        "notifyforbidclient@example.com",
        "notifyforbidfreelancer@example.com",
    )
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    notif = client.get("/api/v1/notifications", headers=auth_headers(freelancer_token)).json()[0]

    resp = client.patch(
        f"/api/v1/notifications/{notif['id']}/read", headers=auth_headers(client_token)
    )
    assert resp.status_code == 403
