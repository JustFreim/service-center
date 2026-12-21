"""Заполнение базы: по умолчанию K×10 = 41 160 заявок. Запуск: python -m app.seed"""

import random
from datetime import timedelta

from sqlalchemy import func, insert, select, text
from sqlalchemy.orm import Session

from .business import SEED_COUNT
from .database import engine, utcnow
from .models import Client, Device, Order, OrderItem, Service, Technician, User
from .security import hash_password

SURNAMES = [
    "Иванов",
    "Петров",
    "Сидоров",
    "Смирнов",
    "Кузнецов",
    "Попов",
    "Васильев",
    "Соколов",
    "Михайлов",
    "Новиков",
    "Фёдоров",
    "Морозов",
    "Волков",
    "Алексеев",
    "Лебедев",
    "Семёнов",
    "Егоров",
    "Павлов",
    "Козлов",
    "Степанов",
    "Николаев",
    "Орлов",
]
NAMES = [
    "Александр",
    "Дмитрий",
    "Максим",
    "Сергей",
    "Андрей",
    "Алексей",
    "Артём",
    "Илья",
    "Кирилл",
    "Михаил",
    "Никита",
    "Матвей",
    "Роман",
    "Егор",
    "Анна",
    "Мария",
    "Елена",
]
PATRONYMICS = [
    "Александрович",
    "Дмитриевич",
    "Сергеевич",
    "Андреевич",
    "Иванович",
    "Михайлович",
    "Николаевич",
    "Владимирович",
    "Олеговна",
    "Петровна",
]
DEVICES = {
    "Токарный станок ЧПУ": ["Haas", "DMG Mori", "Mazak"],
    "Промышленный сервер": ["Dell", "HPE", "Lenovo"],
    "Компрессор": ["Atlas Copco", "Kaeser", "Fiac"],
    "Сварочный аппарат": ["Lincoln", "Fronius", "ESAB"],
    "Источник бесперебойного питания": ["APC", "Eaton", "Legrand"],
    "Промышленный принтер": ["Zebra", "Epson", "Xerox"],
    "Частотный преобразователь": ["Siemens", "ABB", "Danfoss"],
    "Лазерный гравёр": ["Trotec", "Epilog", "Han's"],
}
SERVICES = [
    ("Диагностика оборудования", 12000),
    ("Замена шпинделя", 148000),
    ("Ремонт блока питания", 38000),
    ("Замена платы управления", 96000),
    ("Калибровка осей", 54000),
    ("Замена подшипников", 42000),
    ("Ремонт гидравлики", 87000),
    ("Замена охлаждающей системы", 63000),
    ("Обновление прошивки", 18000),
    ("Замена двигателя", 175000),
    ("Чистка и профилактика", 24000),
    ("Ремонт частотного преобразователя", 71000),
    ("Замена аккумуляторных батарей", 58000),
    ("Ремонт лазерного модуля", 132000),
    ("Замена сервопривода", 118000),
    ("Настройка ПО и параметров", 21000),
    ("Ремонт дисплея оператора", 33000),
    ("Замена дискового массива", 79000),
    ("Ремонт печатающей головки", 46000),
    ("Замена компрессорного блока", 164000),
    ("Тестирование под нагрузкой", 29000),
    ("Выезд мастера на объект", 15000),
    ("Замена датчиков", 27000),
    ("Капитальный ремонт", 180000),
]
SPECIALIZATIONS = [
    "Станки с ЧПУ",
    "Серверное оборудование",
    "Силовая электроника",
    "Гидравлика и пневматика",
    "Сварочное оборудование",
    "Печатная техника",
]
FAULTS = [
    "Не включается",
    "Посторонний шум при работе",
    "Перегрев во время нагрузки",
    "Ошибка на дисплее, оборудование остановилось",
    "Нестабильная работа, периодические сбои",
    "Течь рабочей жидкости",
    "Потеря точности позиционирования",
    "Плановое обслуживание",
    "Самопроизвольное отключение",
    "Не проходит самотестирование",
]


def _chunks(rows: list[dict], size: int = 5000):
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


def _status_for(age_days: int, rnd: random.Random) -> str:
    if age_days > 90:
        return rnd.choices(["closed", "ready"], [92, 8])[0]
    return rnd.choices(
        ["new", "diagnostics", "in_progress", "ready", "closed"], [20, 20, 28, 14, 18]
    )[0]


def run(count: int = SEED_COUNT, clients_count: int = 2000) -> None:
    rnd = random.Random(4116)
    with Session(engine) as db:
        if db.scalar(select(func.count(Order.id))):
            print("В базе уже есть заявки, сиды пропущены")
            return

        admin_hash = hash_password("Admin123!")
        user_hash = hash_password("User123!")
        users = [
            {
                "id": 1,
                "email": "admin@service.local",
                "password_hash": admin_hash,
                "full_name": "Администратор системы",
                "role": "admin",
                "created_at": utcnow(),
            },
            {
                "id": 2,
                "email": "user@service.local",
                "password_hash": user_hash,
                "full_name": "Демо Пользователь",
                "role": "user",
                "created_at": utcnow(),
            },
        ]
        for n in range(3, 11):
            users.append(
                {
                    "id": n,
                    "email": f"user{n - 2}@service.local",
                    "password_hash": user_hash,
                    "full_name": f"Сотрудник {n - 2}",
                    "role": "user",
                    "created_at": utcnow(),
                }
            )
        db.execute(insert(User), users)

        db.execute(
            insert(Service),
            [
                {"id": i, "name": name, "price": price, "is_active": True}
                for i, (name, price) in enumerate(SERVICES, start=1)
            ],
        )
        prices = {i: price for i, (_, price) in enumerate(SERVICES, start=1)}

        technicians = [
            {
                "id": i,
                "full_name": f"{rnd.choice(SURNAMES)} {rnd.choice(NAMES)}",
                "specialization": SPECIALIZATIONS[(i - 1) % len(SPECIALIZATIONS)],
            }
            for i in range(1, 13)
        ]
        db.execute(insert(Technician), technicians)

        clients = [
            {
                "id": i,
                "full_name": f"{rnd.choice(SURNAMES)} {rnd.choice(NAMES)} "
                f"{rnd.choice(PATRONYMICS)}",
                "phone": f"+7 9{rnd.randint(10, 99)} {rnd.randint(100, 999)}-"
                f"{rnd.randint(10, 99)}-{rnd.randint(10, 99)}",
                "email": f"client{i}@example.com",
                "created_at": utcnow(),
            }
            for i in range(1, clients_count + 1)
        ]
        for part in _chunks(clients):
            db.execute(insert(Client), part)

        devices: list[dict] = []
        for client in clients:
            for _ in range(rnd.choice([1, 1, 2])):
                kind = rnd.choice(list(DEVICES))
                devices.append(
                    {
                        "id": len(devices) + 1,
                        "client_id": client["id"],
                        "kind": kind,
                        "brand": rnd.choice(DEVICES[kind]),
                        "model": f"{rnd.choice('ABCDEFXZ')}{rnd.randint(100, 9999)}",
                        "serial_number": f"SN{rnd.randint(10**7, 10**8 - 1)}",
                    }
                )
        for part in _chunks(devices):
            db.execute(insert(Device), part)

        now = utcnow()
        orders: list[dict] = []
        items: list[dict] = []
        for oid in range(1, count + 1):
            device = rnd.choice(devices)
            age = rnd.randint(0, 5000)
            created = now - timedelta(days=age, seconds=rnd.randint(0, 86399))
            lines = [
                (rnd.randint(1, len(SERVICES)), rnd.randint(1, 3)) for _ in range(rnd.randint(1, 4))
            ]
            total = sum(prices[s] * q for s, q in lines)
            percent = 6 if total > 411600 else 0
            discount = round(total * percent / 100, 2)
            orders.append(
                {
                    "id": oid,
                    "number": f"SC-{oid:06d}",
                    "owner_id": rnd.randint(2, 10),
                    "client_id": device["client_id"],
                    "device_id": device["id"],
                    "technician_id": rnd.randint(1, 12) if rnd.random() > 0.1 else None,
                    "status": _status_for(age, rnd),
                    "description": rnd.choice(FAULTS),
                    "total": total,
                    "discount_percent": percent,
                    "discount_amount": discount,
                    "final_total": total - discount,
                    "created_at": created,
                    "updated_at": created,
                }
            )
            for s, q in lines:
                items.append(
                    {
                        "id": len(items) + 1,
                        "order_id": oid,
                        "service_id": s,
                        "quantity": q,
                        "unit_price": prices[s],
                    }
                )
        for part in _chunks(orders):
            db.execute(insert(Order), part)
        for part in _chunks(items):
            db.execute(insert(OrderItem), part)

        if engine.dialect.name == "postgresql":
            for table in (
                "users",
                "clients",
                "devices",
                "services",
                "technicians",
                "orders",
                "order_items",
            ):
                db.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                        f"(SELECT MAX(id) FROM {table}))"
                    )
                )
        db.commit()
        print(
            f"Готово: заявок {len(orders)}, позиций {len(items)}, клиентов {len(clients)}, "
            f"устройств {len(devices)}"
        )


if __name__ == "__main__":
    run()
