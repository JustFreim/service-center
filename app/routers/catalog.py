from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import OrderItem, Service, Technician, User
from ..schemas import ServiceIn, ServiceOut, TechnicianIn, TechnicianOut

router = APIRouter(prefix="/api", tags=["catalog"])


def _service_or_404(db: Session, service_id: int) -> Service:
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Услуга не найдена")
    return service


@router.get("/services", response_model=list[ServiceOut])
def list_services(
    only_active: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = select(Service).order_by(Service.name)
    if only_active:
        query = query.where(Service.is_active.is_(True))
    return db.scalars(query).all()


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(
    data: ServiceIn, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    if db.scalar(select(Service.id).where(Service.name == data.name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Услуга с таким названием уже есть")
    service = Service(name=data.name, price=data.price, is_active=data.is_active)
    db.add(service)
    db.commit()
    return service


@router.put("/services/{service_id}", response_model=ServiceOut)
def update_service(
    service_id: int,
    data: ServiceIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    service = _service_or_404(db, service_id)
    clash = db.scalar(select(Service.id).where(Service.name == data.name, Service.id != service_id))
    if clash:
        raise HTTPException(status.HTTP_409_CONFLICT, "Услуга с таким названием уже есть")
    service.name, service.price, service.is_active = data.name, data.price, data.is_active
    db.commit()
    return service


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    service = _service_or_404(db, service_id)
    if db.scalar(select(OrderItem.id).where(OrderItem.service_id == service_id).limit(1)):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Услуга используется в заявках. Отключите её вместо удаления",
        )
    db.delete(service)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/technicians", response_model=list[TechnicianOut])
def list_technicians(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Technician).order_by(Technician.full_name)).all()


@router.post("/technicians", response_model=TechnicianOut, status_code=status.HTTP_201_CREATED)
def create_technician(
    data: TechnicianIn, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    technician = Technician(full_name=data.full_name, specialization=data.specialization)
    db.add(technician)
    db.commit()
    return technician
