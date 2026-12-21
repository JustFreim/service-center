from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import Client, Device, Order, User
from ..schemas import ClientIn, ClientOut, DeviceIn, DeviceOut, Page

router = APIRouter(prefix="/api", tags=["clients"])


def _client_or_404(db: Session, client_id: int) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Клиент не найден")
    return client


@router.get("/clients", response_model=Page[ClientOut])
def list_clients(
    q: str | None = Query(None, max_length=60),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = select(Client)
    if q:
        query = query.where(Client.full_name.ilike(f"%{q.strip()}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Client.full_name, Client.id).offset((page - 1) * size).limit(size)
    ).all()
    return Page[ClientOut](
        items=items, total=total, page=page, size=size, pages=max(1, ceil(total / size))
    )


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(
    data: ClientIn, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    client = Client(**data.model_dump())
    db.add(client)
    db.commit()
    return client


@router.get("/clients/{client_id}", response_model=ClientOut)
def get_client(client_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return _client_or_404(db, client_id)


@router.put("/clients/{client_id}", response_model=ClientOut)
def update_client(
    client_id: int,
    data: ClientIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    client = _client_or_404(db, client_id)
    for field, value in data.model_dump().items():
        setattr(client, field, value)
    db.commit()
    return client


@router.delete("/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(client_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    client = _client_or_404(db, client_id)
    if db.scalar(select(Order.id).where(Order.client_id == client_id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "У клиента есть заявки, удалить нельзя")
    db.query(Device).filter(Device.client_id == client_id).delete()
    db.delete(client)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/devices", response_model=list[DeviceOut])
def list_devices(
    client_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return db.scalars(select(Device).where(Device.client_id == client_id).order_by(Device.id)).all()


@router.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def create_device(
    data: DeviceIn, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    _client_or_404(db, data.client_id)
    device = Device(**data.model_dump())
    db.add(device)
    db.commit()
    return device
