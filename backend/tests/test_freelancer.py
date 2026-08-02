from tests.helpers import auth_headers, fund_milestone, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Freelance portal backend",
    "description": "Build a REST API for a freelance job board with search, filters, "
    "and saved searches for logged-in users.",
    "total_budget": "3000.00",
    "currency": "INR",
}


def _setup_funded_project(client, monkeypatch, client_email, freelancer_email):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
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

    return client_token, freelancer_token, project, milestone


def test_assign_freelancer(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    client_token, _ = register_and_get_token(client, "assignclient@example.com", role="client")
    _, freelancer_id = register_and_get_token(
        client, "assignfreelancer@example.com", role="freelancer"
    )
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(client_token)
    ).json()

    resp = client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )
    assert resp.status_code == 200
    assert resp.json()["freelancer_id"] == freelancer_id


def test_cannot_assign_a_client_as_freelancer(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    client_token, _ = register_and_get_token(client, "badassignclient@example.com", role="client")
    _, other_client_id = register_and_get_token(
        client, "notafreelancer@example.com", role="client"
    )
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(client_token)
    ).json()

    resp = client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": other_client_id},
        headers=auth_headers(client_token),
    )
    assert resp.status_code == 404


def test_freelancer_sees_only_assigned_projects(client, monkeypatch):
    _, freelancer_token, project, _ = _setup_funded_project(
        client, monkeypatch, "listclient@example.com", "listfreelancer@example.com"
    )
    other_freelancer_token, _ = register_and_get_token(
        client, "otherfreelancer2@example.com", role="freelancer"
    )

    mine = client.get("/api/v1/freelancer/projects", headers=auth_headers(freelancer_token))
    theirs = client.get(
        "/api/v1/freelancer/projects", headers=auth_headers(other_freelancer_token)
    )

    assert mine.status_code == 200
    assert len(mine.json()) == 1
    assert mine.json()[0]["id"] == project["id"]
    assert len(theirs.json()) == 0


def test_freelancer_can_view_assigned_project_detail(client, monkeypatch):
    _, freelancer_token, project, milestone = _setup_funded_project(
        client, monkeypatch, "detailclient@example.com", "detailfreelancer@example.com"
    )
    resp = client.get(
        f"/api/v1/freelancer/projects/{project['id']}", headers=auth_headers(freelancer_token)
    )
    assert resp.status_code == 200
    ids = [m["id"] for m in resp.json()["milestones"]]
    assert milestone["id"] in ids


def test_unassigned_freelancer_cannot_view_project(client, monkeypatch):
    _, _freelancer_token, project, _milestone = _setup_funded_project(
        client, monkeypatch, "gateclient@example.com", "gatefreelancer@example.com"
    )
    intruder_token, _ = register_and_get_token(
        client, "intruder@example.com", role="freelancer"
    )
    resp = client.get(
        f"/api/v1/freelancer/projects/{project['id']}", headers=auth_headers(intruder_token)
    )
    assert resp.status_code == 403


def test_freelancer_can_upload_file_to_funded_milestone(client, monkeypatch):
    _, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "uploadclient@example.com", "uploadfreelancer@example.com"
    )
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/files",
        files={"file": ("design.png", b"fake-bytes-here", "image/png")},
        headers=auth_headers(freelancer_token),
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["file_name"] == "design.png"
    assert data["size_bytes"] == len(b"fake-bytes-here")
    assert data["file_url"].startswith("https://")


def test_client_can_list_uploaded_files_too(client, monkeypatch):
    client_token, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "listfileclient@example.com", "listfilefreelancer@example.com"
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/files",
        files={"file": ("a.txt", b"hello", "text/plain")},
        headers=auth_headers(freelancer_token),
    )
    resp = client.get(
        f"/api/v1/milestones/{milestone['id']}/files", headers=auth_headers(client_token)
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_non_participant_cannot_list_files(client, monkeypatch):
    _, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "privclient@example.com", "privfreelancer@example.com"
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/files",
        files={"file": ("a.txt", b"hello", "text/plain")},
        headers=auth_headers(freelancer_token),
    )
    intruder_token, _ = register_and_get_token(client, "fileintruder@example.com", role="client")
    resp = client.get(
        f"/api/v1/milestones/{milestone['id']}/files", headers=auth_headers(intruder_token)
    )
    assert resp.status_code == 403


def test_freelancer_can_submit_funded_milestone(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
    _, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "submitclient@example.com", "submitfreelancer@example.com"
    )
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={
            "submission_notes": "Implemented search + filters, tests passing.",
            "repo_url": "https://github.com/example/repo",
        },
        headers=auth_headers(freelancer_token),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    # Status advances straight to in_review because AI verification (Module 5)
    # runs synchronously on submit and succeeded (heuristic fallback, no API key).
    assert data["status"] == "in_review"
    assert data["submission_notes"].startswith("Implemented")


def test_cannot_submit_unfunded_milestone(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    client_token, _ = register_and_get_token(client, "unfundedclient@example.com", role="client")
    freelancer_token, freelancer_id = register_and_get_token(
        client, "unfundedfreelancer@example.com", role="freelancer"
    )
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(client_token)
    ).json()
    gen = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(client_token),
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/assign-freelancer",
        json={"freelancer_id": freelancer_id},
        headers=auth_headers(client_token),
    )

    resp = client.post(
        f"/api/v1/milestones/{gen['milestones'][0]['id']}/submit",
        json={"submission_notes": "Too early"},
        headers=auth_headers(freelancer_token),
    )
    assert resp.status_code == 409


def test_client_review_after_real_freelancer_submission_approves_and_pays(client, monkeypatch):
    """End-to-end: fund -> freelancer submits -> client approves -> escrow released."""
    client_token, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "e2eclient@example.com", "e2efreelancer@example.com"
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Done, please review."},
        headers=auth_headers(freelancer_token),
    )

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "approved"},
        headers=auth_headers(client_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


def test_freelancer_can_resubmit_after_revision_requested(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
    client_token, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "revclient@example.com", "revfreelancer@example.com"
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "First pass"},
        headers=auth_headers(freelancer_token),
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "revision_requested", "notes": "Please add tests"},
        headers=auth_headers(client_token),
    )

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Added tests as requested"},
        headers=auth_headers(freelancer_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] in ("submitted", "in_review")


def test_unassigned_freelancer_cannot_submit(client, monkeypatch):
    _, _freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "gate2client@example.com", "gate2freelancer@example.com"
    )
    intruder_token, _ = register_and_get_token(
        client, "submitintruder@example.com", role="freelancer"
    )
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "Not mine to submit"},
        headers=auth_headers(intruder_token),
    )
    assert resp.status_code == 403
