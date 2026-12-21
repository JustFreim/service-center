from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")
Status = Literal["new", "diagnostics", "in_progress", "ready", "closed"]
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=120)
    password: str = Field(min_length=6, max_length=72)
    full_name: str = Field(min_length=2, max_length=120)


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- clients and devices ----------
class ClientIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=5, max_length=30)
    email: str | None = Field(default=None, pattern=EMAIL_PATTERN, max_length=120)


class ClientOut(ORM):
    id: int
    full_name: str
    phone: str
    email: str | None


class DeviceIn(BaseModel):
    client_id: int
    kind: str = Field(min_length=2, max_length=80)
    brand: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    serial_number: str | None = Field(default=None, max_length=60)


class DeviceOut(ORM):
    id: int
    client_id: int
    kind: str
    brand: str
    model: str
    serial_number: str | None
    title: str


# ---------- catalog ----------
class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    price: float = Field(gt=0, le=10_000_000)
    is_active: bool = True


class ServiceOut(ORM):
    id: int
    name: str
    price: float
    is_active: bool


class TechnicianIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    specialization: str = Field(min_length=2, max_length=120)


class TechnicianOut(ORM):
    id: int
    full_name: str
    specialization: str


# ---------- orders ----------
class OrderItemIn(BaseModel):
    service_id: int
    quantity: int = Field(ge=1, le=100)


class OrderIn(BaseModel):
    client_id: int
    device_id: int
    technician_id: int | None = None
    description: str = Field(min_length=3, max_length=2000)
    items: list[OrderItemIn] = Field(min_length=1, max_length=30)


class StatusIn(BaseModel):
    status: Status


class CalcIn(BaseModel):
    items: list[OrderItemIn] = Field(min_length=1, max_length=30)


class CalcOut(BaseModel):
    total: float
    discount_percent: float
    discount_amount: float
    final_total: float
    discount_applied: bool
    threshold: float


class OrderListItem(BaseModel):
    id: int
    number: str
    status: Status
    client_name: str
    device_title: str
    technician_name: str | None
    total: float
    discount_percent: float
    final_total: float
    created_at: datetime


class OrderItemOut(BaseModel):
    service_id: int
    service_name: str
    quantity: int
    unit_price: float
    line_total: float


class OrderOut(OrderListItem):
    description: str
    client: ClientOut
    device: DeviceOut
    technician_id: int | None
    owner_id: int
    owner_name: str
    discount_amount: float
    updated_at: datetime
    items: list[OrderItemOut]
    can_edit: bool
    can_delete: bool


# ---------- reports ----------
class StatusRow(BaseModel):
    status: str
    orders: int
    revenue: float


class TechnicianRow(BaseModel):
    technician: str
    orders: int
    revenue: float


class ServiceRow(BaseModel):
    service: str
    quantity: int
    revenue: float


class PeriodReport(BaseModel):
    days: int
    since: datetime
    until: datetime
    orders: int
    total: float
    discount_amount: float
    final_total: float
    discounted_orders: int
    average_check: float
    by_status: list[StatusRow]
    by_technician: list[TechnicianRow]
    top_services: list[ServiceRow]
