import hashlib
import hmac
import json

from tests.helpers import auth_headers, register_and_get_token

PROJECT_PAYLOAD = {
    "title": "Webhook test project",
    "description": "Build a simple webhook receiver and event log viewer for our team.",
    "total_budget": "600.00",
    "currency": "INR",
}

WEBHOOK_SECRET = "test-webhook-secret"


def _sign_body(body: bytes, secret: str = WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _create_pending_order(client, monkeypatch):
    monkeypatch.setattr("app.services.ai_planner.settings.OPENAI_API_KEY", None)
    token, _ = register_and_get_token(client, "webhookclient@example.com", role="client")
    project = client.post(
        "/api/v1/projects", json=PROJECT_PAYLOAD, headers=auth_headers(token)
    ).json()
    gen = client.post(
        f"/api/v1/projects/{project['id']}/milestones/generate",
        json={},
        headers=auth_headers(token),
    ).json()
    milestone = gen["milestones"][0]
    order = client.post(
        f"/api/v1/milestones/{milestone['id']}/fund", headers=auth_headers(token)
    ).json()
    return token, project, milestone, order


def test_webhook_requires_configured_secret(client, monkeypatch):
    monkeypatch.setattr("app.services.payment_gateway.settings.RAZORPAY_WEBHOOK_SECRET", None)
    body = json.dumps({"event": "payment.captured", "payload": {}}).encode()
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": "irrelevant", "Content-Type": "application/json"},
    )
    assert resp.status_code == 400


def test_webhook_rejects_bad_signature(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.payment_gateway.settings.RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )
    body = json.dumps({"event": "payment.captured", "payload": {}}).encode()
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": "wrong-signature", "Content-Type": "application/json"},
    )
    assert resp.status_code == 400


def test_webhook_confirms_escrow_funding(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.payment_gateway.settings.RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )
    token, project, milestone, order = _create_pending_order(client, monkeypatch)

    body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {"id": "pay_webhook_test", "order_id": order["order_id"]}
                }
            },
        }
    ).encode()
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={
            "X-Razorpay-Signature": _sign_body(body),
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(token)).json()
    m = next(x for x in detail["milestones"] if x["id"] == milestone["id"])
    assert m["status"] == "funded"


def test_webhook_is_idempotent(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.payment_gateway.settings.RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )
    token, project, milestone, order = _create_pending_order(client, monkeypatch)

    body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {"id": "pay_webhook_dup", "order_id": order["order_id"]}
                }
            },
        }
    ).encode()
    headers = {"X-Razorpay-Signature": _sign_body(body), "Content-Type": "application/json"}

    first = client.post("/api/v1/payments/webhook", content=body, headers=headers)
    second = client.post("/api/v1/payments/webhook", content=body, headers=headers)
    assert first.status_code == 200
    assert second.status_code == 200  # doesn't error on a duplicate delivery

    detail = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers(token)).json()
    m = next(x for x in detail["milestones"] if x["id"] == milestone["id"])
    assert m["status"] == "funded"  # not double-funded / no duplicate escrow


def test_webhook_marks_failed_payment(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.payment_gateway.settings.RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )
    _token, _project, _milestone, order = _create_pending_order(client, monkeypatch)

    body = json.dumps(
        {
            "event": "payment.failed",
            "payload": {
                "payment": {
                    "entity": {"id": "pay_webhook_fail", "order_id": order["order_id"]}
                }
            },
        }
    ).encode()
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": _sign_body(body), "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "marked_failed"


def test_webhook_unknown_order_acked_but_ignored(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.payment_gateway.settings.RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )
    body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {"entity": {"id": "pay_x", "order_id": "order_never_existed"}}
            },
        }
    ).encode()
    resp = client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": _sign_body(body), "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "unknown_order"
