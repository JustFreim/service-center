"""Бизнес-правила, выведенные из последних четырёх цифр зачётки K = 4116."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

STUDENT_ID = "09С4116"
K = 4116

DISCOUNT_PERCENT = Decimal(K % 15)  # 6 процентов
DISCOUNT_THRESHOLD = Decimal(K * 100)  # скидка при сумме строго больше 411 600
REPORT_DAYS = K  # отчёт за 4116 дней
FILTER_MIN = K * 50  # 205 800
FILTER_MAX = K * 150  # 617 400
SEED_COUNT = K * 10  # 41 160 заявок

STATUSES = ("new", "diagnostics", "in_progress", "ready", "closed")


@dataclass(frozen=True)
class Totals:
    total: Decimal
    discount_percent: Decimal
    discount_amount: Decimal
    final_total: Decimal


def money(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def discount_percent_for(total: Decimal) -> Decimal:
    return DISCOUNT_PERCENT if total > DISCOUNT_THRESHOLD else Decimal(0)


def calc_totals(lines: Iterable[tuple[Decimal, int]]) -> Totals:
    total = money(sum((Decimal(price) * qty for price, qty in lines), Decimal(0)))
    percent = discount_percent_for(total)
    discount = money(total * percent / Decimal(100))
    return Totals(total, percent, discount, money(total - discount))
