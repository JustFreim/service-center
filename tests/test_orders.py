def create(api, headers, payload):
    return api.post("/api/orders", json=payload, headers=headers)


def test_user_creates_order_without_discount(api, user_h, make_payload):
    r = create(api, user_h, make_payload())
    assert r.status_code == 201
    body = r.json()
    assert body["number"].startswith("SC-")
    assert body["status"] == "new"
    assert body["total"] == 10000
    assert body["discount_percent"] == 0
    assert body["final_total"] == 10000
    assert body["can_edit"] is True and body["can_delete"] is False


def test_discount_applied_above_threshold(api, user_h, make_payload, big_items):
    body = create(api, user_h, make_payload(items=big_items)).json()
    assert body["total"] == 450000
    assert body["discount_percent"] == 6
    assert body["discount_amount"] == 27000
    assert body["final_total"] == 423000


def test_calculate_endpoint(api, user_h, catalog, big_items):
    r = api.post("/api/orders/calculate", json={"items": big_items}, headers=user_h)
    assert r.status_code == 200
    body = r.json()
    assert body["discount_applied"] is True
    assert body["final_total"] == 423000
    assert body["threshold"] == 411600


def test_create_validation_errors(api, user_h, make_payload, catalog):
    assert create(api, user_h, make_payload(items=[])).status_code == 422
    foreign = make_payload(device_id=catalog["foreign_device"].id)
    assert create(api, user_h, foreign).status_code == 400
    inactive = make_payload(items=[{"service_id": catalog["off"].id, "quantity": 1}])
    assert create(api, user_h, inactive).status_code == 400
    missing = make_payload(items=[{"service_id": 9999, "quantity": 1}])
    assert create(api, user_h, missing).status_code == 400
    assert create(api, user_h, make_payload(client_id=9999)).status_code == 404


def test_user_cannot_assign_technician_admin_can(api, user_h, admin_h, make_payload, catalog):
    payload = make_payload(technician_id=catalog["tech"].id)
    assert create(api, user_h, payload).status_code == 403
    r = create(api, admin_h, payload)
    assert r.status_code == 201
    assert r.json()["technician_name"] == "Орлов Илья"


def test_user_sees_only_own_orders(api, user_h, other_h, admin_h, make_payload):
    mine = create(api, user_h, make_payload()).json()
    create(api, other_h, make_payload())
    assert api.get("/api/orders", headers=user_h).json()["total"] == 1
    assert api.get("/api/orders", headers=admin_h).json()["total"] == 2
    assert api.get(f"/api/orders/{mine['id']}", headers=other_h).status_code == 404


def test_pagination(api, user_h, make_payload):
    for _ in range(5):
        create(api, user_h, make_payload())
    page = api.get("/api/orders?page=2&size=2", headers=user_h).json()
    assert page["total"] == 5 and page["pages"] == 3 and len(page["items"]) == 2
    last = api.get("/api/orders?page=3&size=2", headers=user_h).json()
    assert len(last["items"]) == 1


def test_filter_by_amount_range(api, user_h, make_payload, catalog):
    create(api, user_h, make_payload())  # 10 000
    mid = [{"service_id": catalog["pricey"].id, "quantity": 2}]  # 300 000
    create(api, user_h, make_payload(items=mid))
    r = api.get("/api/orders?min_total=205800&max_total=617400", headers=user_h).json()
    assert r["total"] == 1
    assert r["items"][0]["total"] == 300000


def test_filter_rejects_inverted_range(api, user_h):
    r = api.get("/api/orders?min_total=500&max_total=100", headers=user_h)
    assert r.status_code == 400


def test_filter_by_status_and_number(api, user_h, admin_h, make_payload):
    order = create(api, user_h, make_payload()).json()
    api.patch(f"/api/orders/{order['id']}/status", json={"status": "ready"}, headers=admin_h)
    assert api.get("/api/orders?status=ready", headers=user_h).json()["total"] == 1
    assert api.get("/api/orders?status=closed", headers=user_h).json()["total"] == 0
    assert api.get(f"/api/orders?q={order['number']}", headers=user_h).json()["total"] == 1


def test_user_edits_own_new_order(api, user_h, make_payload, big_items):
    order = create(api, user_h, make_payload()).json()
    r = api.put(
        f"/api/orders/{order['id']}",
        json=make_payload(items=big_items, description="Обновлено"),
        headers=user_h,
    )
    assert r.status_code == 200
    assert r.json()["final_total"] == 423000
    assert r.json()["description"] == "Обновлено"


def test_user_cannot_edit_order_after_work_started(api, user_h, admin_h, make_payload):
    order = create(api, user_h, make_payload()).json()
    api.patch(f"/api/orders/{order['id']}/status", json={"status": "in_progress"}, headers=admin_h)
    r = api.put(f"/api/orders/{order['id']}", json=make_payload(), headers=user_h)
    assert r.status_code == 403


def test_user_cannot_edit_foreign_order(api, user_h, other_h, make_payload):
    order = create(api, user_h, make_payload()).json()
    r = api.put(f"/api/orders/{order['id']}", json=make_payload(), headers=other_h)
    assert r.status_code == 404


def test_admin_edits_any_order(api, user_h, admin_h, make_payload, catalog):
    order = create(api, user_h, make_payload()).json()
    api.patch(f"/api/orders/{order['id']}/status", json={"status": "ready"}, headers=admin_h)
    payload = make_payload(technician_id=catalog["tech"].id)
    assert api.put(f"/api/orders/{order['id']}", json=payload, headers=admin_h).status_code == 200


def test_status_and_delete_are_admin_only(api, user_h, admin_h, make_payload):
    order = create(api, user_h, make_payload()).json()
    url = f"/api/orders/{order['id']}"
    assert api.patch(f"{url}/status", json={"status": "ready"}, headers=user_h).status_code == 403
    assert api.patch(f"{url}/status", json={"status": "bogus"}, headers=admin_h).status_code == 422
    assert api.delete(url, headers=user_h).status_code == 403
    assert api.delete(url, headers=admin_h).status_code == 204
    assert api.get(url, headers=admin_h).status_code == 404
