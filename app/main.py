from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import business
from .routers import auth, catalog, clients, orders, reports

app = FastAPI(title="Сервисный центр", version="1.0.0")

for module in (auth, orders, clients, catalog, reports):
    app.include_router(module.router)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok"}


@app.get("/api/meta", tags=["system"])
def meta():
    return {
        "student_id": business.STUDENT_ID,
        "discount_percent": float(business.DISCOUNT_PERCENT),
        "discount_threshold": float(business.DISCOUNT_THRESHOLD),
        "report_days": business.REPORT_DAYS,
        "filter_min": business.FILTER_MIN,
        "filter_max": business.FILTER_MAX,
        "statuses": list(business.STATUSES),
    }


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
