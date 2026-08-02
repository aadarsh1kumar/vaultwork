from tests.helpers import auth_headers, fund_milestone, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Verification test project",
    "description": "Build a small internal tool with a dashboard and CSV export "
    "for the ops team to use daily.",
    "total_budget": "800.00",
    "currency": "INR",
}


def _setup_funded_project(client, monkeypatch, client_email, freelancer_email):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    monkeypatch.setattr("app.services.ai_verifier.settings.OPENAI_API_KEY", None)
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


def test_submit_auto_triggers_verification_and_advances_to_in_review(client, monkeypatch):
    _, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "verifyclient@example.com", "verifyfreelancer@example.com"
    )
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={
            "submission_notes": "x" * 150,
            "repo_url": "https://github.com/example/tool",
        },
        headers=auth_headers(freelancer_token),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "in_review"
    assert data["ai_progress_score"] is not None
    assert data["ai_recommendation"] in ("complete", "partial", "needs_revision")
    assert "no OPENAI_API_KEY" in data["ai_analysis_summary"]


def test_client_can_still_decide_after_ai_review(client, monkeypatch):
    client_token, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "decideclient@example.com", "decidefreelancer@example.com"
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "x" * 150, "repo_url": "https://github.com/example/tool"},
        headers=auth_headers(freelancer_token),
    )

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "approved"},
        headers=auth_headers(client_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


def test_resubmission_clears_stale_ai_analysis(client, monkeypatch):
    client_token, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "staleclient@example.com", "stalefreelancer@example.com"
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "x" * 150, "repo_url": "https://github.com/example/tool"},
        headers=auth_headers(freelancer_token),
    )
    client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "revision_requested", "notes": "please add tests"},
        headers=auth_headers(client_token),
    )

    resubmit = client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "y" * 150},
        headers=auth_headers(freelancer_token),
    )
    assert resubmit.status_code == 200
    # Fresh verification ran again (no repo_url this time, still has notes+no files -> some score)
    assert resubmit.json()["ai_analysis_summary"] is not None


def test_manual_verify_endpoint(client, monkeypatch):
    client_token, freelancer_token, _project, milestone = _setup_funded_project(
        client, monkeypatch, "manualclient@example.com", "manualfreelancer@example.com"
    )
    # Submit without notes long enough to auto-pass heuristics, then manually re-verify.
    client.post(
        f"/api/v1/milestones/{milestone['id']}/submit",
        json={"submission_notes": "short"},
        headers=auth_headers(freelancer_token),
    )
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/verify", headers=auth_headers(client_token)
    )
    assert resp.status_code == 200
    assert resp.json()["ai_progress_score"] is not None


def test_verify_requires_reviewable_status(client, monkeypatch):
    client_token, _freelancer_token, _project, milestone = _setup_funded_project(
        client,
        monkeypatch,
        "notreviewableclient@example.com",
        "notreviewablefreelancer@example.com",
    )
    # milestone is still 'funded' (not submitted yet)
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/verify", headers=auth_headers(client_token)
    )
    assert resp.status_code == 409
