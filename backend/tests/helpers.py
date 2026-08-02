def register_and_get_token(client, email: str, role: str = "client", full_name: str = "Test User"):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "SuperSecret123",
            "role": role,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return body["access_token"], body["user"]["id"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def fund_milestone(client, token: str, milestone_id: str) -> dict:
    """Runs the full two-step (Module 7) funding flow against the mock
    gateway: create the order, then simulate a successful Razorpay Checkout
    callback by computing a valid mock signature and verifying it. Returns
    the confirmed Escrow response body."""
    from app.services.payment_gateway import compute_mock_signature

    order = client.post(
        f"/api/v1/milestones/{milestone_id}/fund", headers=auth_headers(token)
    ).json()
    fake_payment_id = f"pay_mock_{order['payment_id'][:16]}"
    signature = compute_mock_signature(order["order_id"], fake_payment_id)

    verify_resp = client.post(
        f"/api/v1/milestones/{milestone_id}/fund/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": fake_payment_id,
            "razorpay_signature": signature,
        },
        headers=auth_headers(token),
    )
    assert verify_resp.status_code == 200, verify_resp.text
    return verify_resp.json()
