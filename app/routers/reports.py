from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, desc, func, select
from sqlalchemy.orm import Session

from ..business import REPORT_DAYS
from ..database import get_db, utcnow
from ..deps import get_current_user
from ..models import Order, OrderItem, Service, Technician, User
from ..schemas import PeriodReport

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/period", response_model=PeriodReport)
def period_report(
    days: int = Query(REPORT_DAYS, ge=1, le=36500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    until = utcnow()
    since = until - timedelta(days=days)
    where = [Order.created_at >= since]
    if user.role != "admin":
        where.append(Order.owner_id == user.id)

    count, total, discount, final, discounted = db.execute(
        select(
            func.count(Order.id),
            func.coalesce(func.sum(Order.total), 0),
            func.coalesce(func.sum(Order.discount_amount), 0),
            func.coalesce(func.sum(Order.final_total), 0),
            func.coalesce(func.sum(case((Order.discount_percent > 0, 1), else_=0)), 0),
        ).where(*where)
    ).one()

    revenue = func.sum(Order.final_total)
    by_status = db.execute(
        select(Order.status, func.count(Order.id), revenue).where(*where).group_by(Order.status)
    ).all()
    by_technician = db.execute(
        select(Technician.full_name, func.count(Order.id), revenue)
        .select_from(Order)
        .outerjoin(Technician, Technician.id == Order.technician_id)
        .where(*where)
        .group_by(Technician.full_name)
        .order_by(desc(revenue))
    ).all()
    line_sum = func.sum(OrderItem.quantity * OrderItem.unit_price)
    top_services = db.execute(
        select(Service.name, func.sum(OrderItem.quantity), line_sum)
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Service, Service.id == OrderItem.service_id)
        .where(*where)
        .group_by(Service.name)
        .order_by(desc(line_sum))
        .limit(5)
    ).all()

    return PeriodReport(
        days=days,
        since=since,
        until=until,
        orders=count,
        total=float(total),
        discount_amount=float(discount),
        final_total=float(final),
        discounted_orders=int(discounted),
        average_check=round(float(final) / count, 2) if count else 0,
        by_status=[{"status": s, "orders": n, "revenue": float(r or 0)} for s, n, r in by_status],
        by_technician=[
            {"technician": name or "Не назначен", "orders": n, "revenue": float(r or 0)}
            for name, n, r in by_technician
        ],
        top_services=[
            {"service": name, "quantity": int(q), "revenue": float(r)}
            for name, q, r in top_services
        ],
    )
