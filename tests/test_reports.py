from datetime import timedelta

from app.database import utcnow
from app.models import Order


def make_orders(api, headers, make_payload, big_items, n_small=2):
    for _ in range(n_small):
        api.post("/api/orders", json=make_payload(), headers=headers)
    api.post("/api/orders", json=make_payload(items=big_items), headers=headers)


def test_period_report_totals(api, user_h, make_payload, big_items):
    make_orders(api, user_h, make_payload, big_items)
    r = api.get("/api/reports/period", headers=user_h)
    assert r.status_code == 200
    body = r.json()
    assert body["days"] == 4116
    assert body["orders"] == 3
    assert body["total"] == 470000
    assert body["discount_amount"] == 27000
    assert body["final_total"] == 443000
    assert body["discounted_orders"] == 1
    assert body["average_check"] == round(443000 / 3, 2)
    assert body["by_status"][0]["status"] == "new"
    assert body["by_technician"][0]["technician"] == "Не назначен"
    assert body["top_services"][0]["service"] == "Замена шпинделя"


def test_period_report_excludes_old_orders(api, user_h, make_payload, big_items, db):
    make_orders(api, user_h, make_payload, big_items)
    order = db.query(Order).first()
    order.created_at = utcnow() - timedelta(days=5000)
    db.commit()
    assert api.get("/api/reports/period", headers=user_h).json()["orders"] == 2
    assert api.get("/api/reports/period?days=10", headers=user_h).json()["orders"] == 2
    assert api.get("/api/reports/period?days=6000", headers=user_h).json()["orders"] == 3


def test_report_scope_and_empty(api, user_h, other_h, admin_h, make_payload, big_items):
    make_orders(api, user_h, make_payload, big_items, n_small=0)
    assert api.get("/api/reports/period", headers=other_h).json()["orders"] == 0
    assert api.get("/api/reports/period", headers=admin_h).json()["orders"] == 1
    empty = api.get("/api/reports/period", headers=other_h).json()
    assert empty["average_check"] == 0 and empty["by_status"] == []


def test_report_rejects_bad_days(api, user_h):
    assert api.get("/api/reports/period?days=0", headers=user_h).status_code == 422
