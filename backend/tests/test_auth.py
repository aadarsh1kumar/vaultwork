def test_register_creates_user_and_returns_tokens(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Aadarsh Kumar",
            "email": "aadarsh@example.com",
            "password": "SuperSecret123",
            "role": "client",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == "aadarsh@example.com"
    assert data["user"]["role"] == "client"


def test_register_duplicate_email_fails(client):
    payload = {
        "full_name": "First User",
        "email": "dup@example.com",
        "password": "SuperSecret123",
        "role": "freelancer",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


def test_register_rejects_short_password(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak Pass",
            "email": "weak@example.com",
            "password": "short",
            "role": "client",
        },
    )
    assert resp.status_code == 422


def test_login_success(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Login User",
            "email": "login@example.com",
            "password": "SuperSecret123",
            "role": "client",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "SuperSecret123"},
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_login_wrong_password_fails(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Login User",
            "email": "login2@example.com",
            "password": "SuperSecret123",
            "role": "client",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "login2@example.com", "password": "WrongPassword"},
    )
    assert resp.status_code == 401


def test_login_nonexistent_user_fails(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@example.com", "password": "whatever123"},
    )
    assert resp.status_code == 401


def test_get_me_requires_auth(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_get_me_with_valid_token(client):
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Me User",
            "email": "me@example.com",
            "password": "SuperSecret123",
            "role": "freelancer",
        },
    )
    token = register_resp.json()["access_token"]

    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@example.com"


def test_refresh_token_flow(client):
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Refresh User",
            "email": "refresh@example.com",
            "password": "SuperSecret123",
            "role": "client",
        },
    )
    refresh_token = register_resp.json()["refresh_token"]

    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_refresh_with_access_token_fails(client):
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Refresh User 2",
            "email": "refresh2@example.com",
            "password": "SuperSecret123",
            "role": "client",
        },
    )
    access_token = register_resp.json()["access_token"]

    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
    assert resp.status_code == 401


def test_health_check(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
