from sqlalchemy import func, select

from app import seed
from app.models import Order, OrderItem


def test_services_crud_for_admin(api, admin_h, user_h):
    body = {"name": "Новая услуга", "price": 5000}
    assert api.post("/api/services", json=body, headers=user_h).status_code == 403
    created = api.post("/api/services", json=body, headers=admin_h)
    assert created.status_code == 201
    sid = created.json()["id"]
    assert api.post("/api/services", json=body, headers=admin_h).status_code == 409
    upd = api.put(
        f"/api/services/{sid}", json={"name": "Новая услуга", "price": 7000}, headers=admin_h
    )
    assert upd.json()["price"] == 7000
    assert api.put("/api/services/999", json=body, headers=admin_h).status_code == 404
    listed = api.get("/api/services?only_active=true", headers=user_h)
    assert [s["id"] for s in listed.json()] == [sid]
    assert api.delete(f"/api/services/{sid}", headers=admin_h).status_code == 204


def test_service_in_use_cannot_be_deleted(api, admin_h, user_h, make_payload, catalog):
    api.post("/api/orders", json=make_payload(), headers=user_h)
    r = api.delete(f"/api/services/{catalog['cheap'].id}", headers=admin_h)
    assert r.status_code == 409


def test_technicians(api, admin_h, user_h):
    body = {"full_name": "Мастер Тестов", "specialization": "Электроника"}
    assert api.post("/api/technicians", json=body, headers=user_h).status_code == 403
    assert api.post("/api/technicians", json=body, headers=admin_h).status_code == 201
    assert len(api.get("/api/technicians", headers=user_h).json()) == 1


def test_clients_and_devices_flow(api, user_h, admin_h):
    created = api.post(
        "/api/clients",
        json={"full_name": "Тестов Тест", "phone": "+7 999 000-11-22"},
        headers=user_h,
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    dev = api.post(
        "/api/devices",
        json={"client_id": cid, "kind": "Станок", "brand": "Haas", "model": "VF2"},
        headers=user_h,
    )
    assert dev.status_code == 201
    assert dev.json()["title"] == "Станок Haas VF2"
    assert (
        api.post(
            "/api/devices",
            json={"client_id": 999, "kind": "Станок", "brand": "H", "model": "M"},
            headers=user_h,
        ).status_code
        == 404
    )
    assert len(api.get(f"/api/devices?client_id={cid}", headers=user_h).json()) == 1
    found = api.get("/api/clients?q=Тест", headers=user_h).json()
    assert found["total"] == 1
    assert api.get(f"/api/clients/{cid}", headers=user_h).status_code == 200
    assert api.get("/api/clients/999", headers=user_h).status_code == 404
    new = {"full_name": "Тестов Иван", "phone": "+7 999 000-11-22"}
    assert api.put(f"/api/clients/{cid}", json=new, headers=user_h).status_code == 403
    assert (
        api.put(f"/api/clients/{cid}", json=new, headers=admin_h).json()["full_name"]
        == "Тестов Иван"
    )
    assert api.delete(f"/api/clients/{cid}", headers=admin_h).status_code == 204


def test_client_with_orders_cannot_be_deleted(api, user_h, admin_h, make_payload, catalog):
    api.post("/api/orders", json=make_payload(), headers=user_h)
    r = api.delete(f"/api/clients/{catalog['client'].id}", headers=admin_h)
    assert r.status_code == 409


def test_seed_creates_data_and_is_idempotent(db, api):
    seed.run(count=300, clients_count=40)
    assert db.scalar(select(func.count(Order.id))) == 300
    assert db.scalar(select(func.count(OrderItem.id))) >= 300
    seed.run(count=300, clients_count=40)
    assert db.scalar(select(func.count(Order.id))) == 300
    login = api.post(
        "/api/auth/login", json={"email": "admin@service.local", "password": "Admin123!"}
    )
    assert login.status_code == 200
