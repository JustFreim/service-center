import os

# Тесты никогда не трогают рабочую базу: используется отдельная переменная
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "sqlite:///./test.db")
os.environ["BCRYPT_ROUNDS"] = "4"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Client, Device, Service, Technician, User  # noqa: E402
from app.security import create_token, hash_password  # noqa: E402


@pytest.fixture(autouse=True)
def schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def api():
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def _make_user(db, email, role):
    user = User(email=email, password_hash=hash_password("Secret123"), full_name=email, role=role)
    db.add(user)
    db.commit()
    return user


def headers_for(user):
    return {"Authorization": f"Bearer {create_token(user.id, user.role)}"}


@pytest.fixture
def admin(db):
    return _make_user(db, "admin@test.local", "admin")


@pytest.fixture
def user(db):
    return _make_user(db, "user@test.local", "user")


@pytest.fixture
def other_user(db):
    return _make_user(db, "other@test.local", "user")


@pytest.fixture
def admin_h(admin):
    return headers_for(admin)


@pytest.fixture
def user_h(user):
    return headers_for(user)


@pytest.fixture
def other_h(other_user):
    return headers_for(other_user)


@pytest.fixture
def catalog(db):
    cheap = Service(name="Диагностика", price=10000)
    pricey = Service(name="Замена шпинделя", price=150000)
    off = Service(name="Снятая с продажи", price=5000, is_active=False)
    tech = Technician(full_name="Орлов Илья", specialization="Станки с ЧПУ")
    client = Client(full_name="Иванов Иван Иванович", phone="+7 900 111-22-33")
    db.add_all([cheap, pricey, off, tech, client])
    db.commit()
    device = Device(client_id=client.id, kind="Станок", brand="Haas", model="X100")
    stranger = Client(full_name="Чужой Клиент", phone="+7 900 000-00-00")
    db.add_all([device, stranger])
    db.commit()
    foreign_device = Device(client_id=stranger.id, kind="Сервер", brand="Dell", model="R740")
    db.add(foreign_device)
    db.commit()
    return {
        "cheap": cheap,
        "pricey": pricey,
        "off": off,
        "tech": tech,
        "client": client,
        "device": device,
        "foreign_device": foreign_device,
    }


@pytest.fixture
def make_payload(catalog):
    def build(items=None, **extra):
        payload = {
            "client_id": catalog["client"].id,
            "device_id": catalog["device"].id,
            "description": "Не включается",
            "items": items
            if items is not None
            else [{"service_id": catalog["cheap"].id, "quantity": 1}],
        }
        payload.update(extra)
        return payload

    return build


@pytest.fixture
def big_items(catalog):
    """3 × 150 000 = 450 000, больше порога 411 600"""
    return [{"service_id": catalog["pricey"].id, "quantity": 3}]
