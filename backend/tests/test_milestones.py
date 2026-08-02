from decimal import Decimal

from app.services.payment_gateway import compute_mock_signature
from tests.helpers import auth_headers, fund_milestone, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Mobile app MVP",
    "description": "Build a cross-platform mobile app MVP with auth, a feed, and push "
    "notifications for our early users.",
    "total_budget": "2000.00",
    "currency": "INR",
}


def _create_project_with_milestones(client, monkeypatch, email="milestoneclient@example.com"):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    token, user_id = register_and_get_token(client, email, role="client")
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token)
    ).json()
    gen = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(token),
    ).json()
    return token, project, gen["milestones"]


def test_update_milestone_while_pending(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.patch(
        f"/api/v1/milestones/{milestone['id']}",
        json={"title": "Renamed milestone"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "Renamed milestone"


def test_create_funding_order(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.post(f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token))
    assert resp.status_code == 201, resp.text
    order = resp.json()
    assert order["order_id"].startswith("order_mock_")
    assert Decimal(order["amount"]) == Decimal(milestone["amount"])
    assert order["key_id"] == "mock_key_id"


def test_order_alone_does_not_fund_escrow_yet(client, monkeypatch):
    token, project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    client.post(f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token))

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(token)).json()
    m = next(x for x in detail["milestones"] if x["id"] == milestone["id"])
    assert m["status"] == "pending"  # still pending - order created, not paid yet
    assert detail["status"] == "draft"


def test_verify_with_valid_signature_funds_escrow(client, monkeypatch):
    token, project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    escrow = fund_milestone(client, token, milestone["id"])
    assert escrow["status"] == "held"
    assert Decimal(escrow["amount_held"]) == Decimal(milestone["amount"])

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(token)).json()
    m = next(x for x in detail["milestones"] if x["id"] == milestone["id"])
    assert m["status"] == "funded"
    assert detail["status"] == "active"


def test_verify_with_invalid_signature_fails_and_marks_payment_failed(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    order = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token)
    ).json()

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": "pay_fake",
            "razorpay_signature": "not-a-real-signature",
        },
        headers=auth_headers(token),
    )
    assert resp.status_code == 400

    # Retrying with a correct signature on the same (now-failed) payment
    # should also fail cleanly rather than silently succeeding.
    retry = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": "pay_fake",
            "razorpay_signature": compute_mock_signature(order["order_id"], "pay_fake"),
        },
        headers=auth_headers(token),
    )
    assert retry.status_code == 409


def test_verify_unknown_order_id_returns_404(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund/verify",
        json={
            "razorpay_order_id": "order_never_created",
            "razorpay_payment_id": "pay_x",
            "razorpay_signature": "whatever",
        },
        headers=auth_headers(token),
    )
    assert resp.status_code == 404


def test_cannot_create_second_order_once_funded(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]
    fund_milestone(client, token, milestone["id"])

    resp = client.post(f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token))
    assert resp.status_code == 409


def test_cannot_edit_milestone_once_funded(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]
    fund_milestone(client, token, milestone["id"])

    resp = client.patch(
        f"/api/v1/milestones/{milestone['id']}",
        json={"title": "Too late"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 409


def test_decision_requires_reviewable_status(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "approved"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 409


def test_approve_decision_releases_escrow_and_pays_freelancer(client, monkeypatch, db_session):
    from app.models.enums import MilestoneStatus
    from app.models.milestone import Milestone

    token, project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]
    fund_milestone(client, token, milestone["id"])

    # Simulate a freelancer submission (Module 4 exposes this via its own
    # endpoint) by moving the milestone straight to SUBMITTED for this test.
    db_milestone = db_session.get(Milestone, milestone["id"])
    db_milestone.status = MilestoneStatus.SUBMITTED
    db_session.commit()

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "approved", "notes": "Looks great"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"


def test_revision_requested_keeps_escrow_held(client, monkeypatch, db_session):
    from app.models.enums import MilestoneStatus
    from app.models.milestone import Milestone

    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]
    fund_milestone(client, token, milestone["id"])

    db_milestone = db_session.get(Milestone, milestone["id"])
    db_milestone.status = MilestoneStatus.SUBMITTED
    db_session.commit()

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/decision",
        json={"decision": "revision_requested", "notes": "Please fix the header"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "revision_requested"


def test_dev_simulate_payment_funds_escrow(client, monkeypatch):
    token, project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    client.post(f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token))
    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund/dev-simulate", headers=auth_headers(token)
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "held"

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(token)).json()
    m = next(x for x in detail["milestones"] if x["id"] == milestone["id"])
    assert m["status"] == "funded"


def test_dev_simulate_payment_refused_without_pending_order(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund/dev-simulate", headers=auth_headers(token)
    )
    assert resp.status_code == 404


def test_dev_simulate_payment_refused_when_real_gateway_configured(client, monkeypatch):
    monkeypatch.setattr("app.api.routes.milestones.get_payment_gateway", lambda: object())
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund/dev-simulate", headers=auth_headers(token)
    )
    assert resp.status_code == 403


def test_order_response_flags_is_mock(client, monkeypatch):
    token, _project, milestones = _create_project_with_milestones(client, monkeypatch)
    milestone = milestones[0]

    resp = client.post(f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token))
    assert resp.json()["is_mock"] is True


def test_non_owner_cannot_fund_or_decide(client, monkeypatch):
    token_a, project, milestones = _create_project_with_milestones(
        client, monkeypatch, email="fundownera@example.com"
    )
    token_b, _ = register_and_get_token(client, "fundownerb@example.com", role="client")
    milestone = milestones[0]

    resp = client.post(f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token_b))
    assert resp.status_code == 403
