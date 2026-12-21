def test_register_returns_token_and_user_role(api):
    r = api.post(
        "/api/auth/register",
        json={"email": "New@Test.local", "password": "secret1", "full_name": "Новый"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["role"] == "user"
    assert body["user"]["email"] == "new@test.local"
    assert body["access_token"]


def test_register_duplicate_email(api, user):
    r = api.post(
        "/api/auth/register",
        json={"email": user.email, "password": "secret1", "full_name": "Дубль"},
    )
    assert r.status_code == 409


def test_register_validates_input(api):
    r = api.post("/api/auth/register", json={"email": "bad", "password": "1", "full_name": "x"})
    assert r.status_code == 422


def test_login_success(api, user):
    r = api.post("/api/auth/login", json={"email": user.email, "password": "Secret123"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = api.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == user.email


def test_login_wrong_password(api, user):
    r = api.post("/api/auth/login", json={"email": user.email, "password": "wrong"})
    assert r.status_code == 401


def test_protected_route_requires_token(api):
    assert api.get("/api/orders").status_code == 401
    bad = api.get("/api/orders", headers={"Authorization": "Bearer garbage"})
    assert bad.status_code == 401


def test_health_and_meta_are_public(api):
    assert api.get("/api/health").json() == {"status": "ok"}
    meta = api.get("/api/meta").json()
    assert meta["discount_percent"] == 6
    assert meta["filter_min"] == 205800
