from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.dependencies import get_reservation_service
from app.modules.account.models import User
from app.modules.reservation.models import NewReservation, ReservationStatus
from app.modules.reservation.service import ReservationService

router = APIRouter(tags=["reservation"])


class ReservationBody(BaseModel):
    charge_point_id: str = Field(min_length=1, max_length=64)
    connector_id: int = Field(ge=1)
    starts_at: datetime
    ends_at: datetime


class ReservationOut(BaseModel):
    id: int
    charge_point_id: str
    connector_id: int
    starts_at: datetime
    ends_at: datetime
    status: ReservationStatus


@router.post("/reservations", status_code=status.HTTP_201_CREATED, response_model=ReservationOut)
async def create_reservation(
    body: ReservationBody,
    user: User = Depends(get_current_user),
    reservations: ReservationService = Depends(get_reservation_service),
):
    request = NewReservation(user.id, body.charge_point_id, body.connector_id, body.starts_at, body.ends_at)
    return await reservations.reserve(request)


@router.delete("/reservations/{reservation_id}", response_model=ReservationOut)
async def cancel_reservation(
    reservation_id: int,
    user: User = Depends(get_current_user),
    reservations: ReservationService = Depends(get_reservation_service),
):
    return await reservations.cancel(user.id, reservation_id)


@router.get("/me/reservations", response_model=list[ReservationOut])
async def list_my_reservations(
    user: User = Depends(get_current_user),
    reservations: ReservationService = Depends(get_reservation_service),
):
    return await reservations.list_mine(user.id)
