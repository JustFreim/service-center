from math import ceil
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..business import DISCOUNT_THRESHOLD, calc_totals
from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import Client, Device, Order, OrderItem, Service, Technician, User
from ..schemas import (
    CalcIn,
    CalcOut,
    OrderIn,
    OrderItemIn,
    OrderListItem,
    OrderOut,
    Page,
    StatusIn,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


# ---------- helpers ----------
def _list_dict(o: Order) -> dict:
    return {
        "id": o.id,
        "number": o.number,
        "status": o.status,
        "client_name": o.client.full_name,
        "device_title": o.device.title,
        "technician_name": o.technician.full_name if o.technician else None,
        "total": o.total,
        "discount_percent": o.discount_percent,
        "final_total": o.final_total,
        "created_at": o.created_at,
    }


def _can_edit(o: Order, user: User) -> bool:
    return user.role == "admin" or (o.owner_id == user.id and o.status == "new")


def _detail_dict(o: Order, user: User) -> dict:
    data = _list_dict(o)
    data.update(
        description=o.description,
        client=o.client,
        device=o.device,
        technician_id=o.technician_id,
        owner_id=o.owner_id,
        owner_name=o.owner.full_name,
        discount_amount=o.discount_amount,
        updated_at=o.updated_at,
        items=[
            {
                "service_id": i.service_id,
                "service_name": i.service.name,
                "quantity": i.quantity,
                "unit_price": i.unit_price,
                "line_total": i.unit_price * i.quantity,
            }
            for i in o.items
        ],
        can_edit=_can_edit(o, user),
        can_delete=user.role == "admin",
    )
    return data


def _get_visible(db: Session, order_id: int, user: User) -> Order:
    order = db.get(Order, order_id)
    if order is None or (user.role != "admin" and order.owner_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Заявка не найдена")
    return order


def _load_services(db: Session, items: list[OrderItemIn]) -> dict[int, Service]:
    ids = {i.service_id for i in items}
    found = {s.id: s for s in db.scalars(select(Service).where(Service.id.in_(ids)))}
    missing = ids - found.keys()
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Услуга не найдена: {sorted(missing)}")
    inactive = [s.name for s in found.values() if not s.is_active]
    if inactive:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Услуга отключена: {', '.join(inactive)}")
    return found


def _validate_refs(db: Session, data: OrderIn, user: User, current_technician: int | None):
    client = db.get(Client, data.client_id)
    if client is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Клиент не найден")
    device = db.get(Device, data.device_id)
    if device is None or device.client_id != client.id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Устройство не принадлежит выбранному клиенту"
        )
    if data.technician_id is not None:
        if user.role != "admin" and data.technician_id != current_technician:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Назначать мастера может только администратор"
            )
        if db.get(Technician, data.technician_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Мастер не найден")
    return _load_services(db, data.items)


def _fill(order: Order, data: OrderIn, services: dict[int, Service]) -> None:
    order.client_id = data.client_id
    order.device_id = data.device_id
    order.technician_id = data.technician_id
    order.description = data.description.strip()
    order.items.clear()
    for item in data.items:
        order.items.append(
            OrderItem(
                service_id=item.service_id,
                quantity=item.quantity,
                unit_price=services[item.service_id].price,
            )
        )
    totals = calc_totals((i.unit_price, i.quantity) for i in order.items)
    order.total = totals.total
    order.discount_percent = totals.discount_percent
    order.discount_amount = totals.discount_amount
    order.final_total = totals.final_total


# ---------- endpoints ----------
@router.get("", response_model=Page[OrderListItem])
def list_orders(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    min_total: float | None = Query(None, ge=0),
    max_total: float | None = Query(None, ge=0),
    status_: str | None = Query(None, alias="status"),
    q: str | None = Query(None, max_length=30),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if min_total is not None and max_total is not None and min_total > max_total:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нижняя граница больше верхней")
    query = select(Order)
    if user.role != "admin":
        query = query.where(Order.owner_id == user.id)
    if min_total is not None:
        query = query.where(Order.total >= min_total)
    if max_total is not None:
        query = query.where(Order.total <= max_total)
    if status_:
        query = query.where(Order.status == status_)
    if q:
        query = query.where(Order.number.ilike(f"%{q.strip()}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.options(
            joinedload(Order.client), joinedload(Order.device), joinedload(Order.technician)
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    return Page[OrderListItem](
        items=[_list_dict(o) for o in rows],
        total=total,
        page=page,
        size=size,
        pages=max(1, ceil(total / size)),
    )


@router.post("/calculate", response_model=CalcOut)
def calculate(data: CalcIn, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    services = _load_services(db, data.items)
    totals = calc_totals((services[i.service_id].price, i.quantity) for i in data.items)
    return CalcOut(
        total=totals.total,
        discount_percent=totals.discount_percent,
        discount_amount=totals.discount_amount,
        final_total=totals.final_total,
        discount_applied=totals.discount_percent > 0,
        threshold=DISCOUNT_THRESHOLD,
    )


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    data: OrderIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    services = _validate_refs(db, data, user, current_technician=None)
    order = Order(number=f"TMP-{uuid4().hex[:12]}", owner_id=user.id, status="new")
    _fill(order, data, services)
    db.add(order)
    db.flush()
    order.number = f"SC-{order.id:06d}"
    db.commit()
    return _detail_dict(order, user)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail_dict(_get_visible(db, order_id, user), user)


@router.put("/{order_id}", response_model=OrderOut)
def update_order(
    order_id: int,
    data: OrderIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = _get_visible(db, order_id, user)
    if not _can_edit(order, user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Свою заявку можно менять только в статусе «Новая»"
        )
    services = _validate_refs(db, data, user, current_technician=order.technician_id)
    _fill(order, data, services)
    db.commit()
    return _detail_dict(order, user)


@router.patch("/{order_id}/status", response_model=OrderOut)
def change_status(
    order_id: int,
    data: StatusIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    order = _get_visible(db, order_id, admin)
    order.status = data.status
    db.commit()
    return _detail_dict(order, admin)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(
    order_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    db.delete(_get_visible(db, order_id, admin))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
