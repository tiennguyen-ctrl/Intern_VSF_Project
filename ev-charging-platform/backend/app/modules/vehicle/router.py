from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.modules.vehicle.dependencies import get_vehicle_service
from app.modules.account.models import User
from app.modules.device.models import ConnectorType
from app.modules.vehicle.service import VehicleService

router = APIRouter(tags=["vehicle"])


class VehicleBody(BaseModel):
    connector_type: ConnectorType
    max_power_kw: float = Field(gt=0)


class VehicleOut(BaseModel):
    id: int
    connector_type: ConnectorType
    max_power_kw: float


@router.get("/me/vehicles", response_model=list[VehicleOut])
async def list_vehicles(
    user: User = Depends(get_current_user), vehicles: VehicleService = Depends(get_vehicle_service)
):
    return await vehicles.list_vehicles(user.id)


@router.post("/me/vehicles", status_code=status.HTTP_201_CREATED, response_model=VehicleOut)
async def add_vehicle(
    body: VehicleBody,
    user: User = Depends(get_current_user),
    vehicles: VehicleService = Depends(get_vehicle_service),
):
    return await vehicles.add_vehicle(user.id, body.connector_type, body.max_power_kw)
