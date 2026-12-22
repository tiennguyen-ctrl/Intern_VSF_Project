from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.auth import require_admin
from app.modules.device.dependencies import get_device_service
from app.modules.device.models import ChargePointRegistration, ConnectionState, ConnectorSpec, ConnectorType
from app.modules.device.service import DeviceService

router = APIRouter(prefix="/charge-points", tags=["device"], dependencies=[Depends(require_admin)])


class ConnectorBody(BaseModel):
    connector_id: int = Field(ge=1)
    connector_type: ConnectorType
    max_power_kw: float = Field(gt=0)


class RegisteredOut(BaseModel):
    id: str


class ChargePointOut(BaseModel):
    id: str
    vendor: str | None
    model: str | None
    connection: ConnectionState
    latitude: float | None
    longitude: float | None
    last_seen: datetime | None
    registered_at: datetime


class RegisterChargePoint(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    auth_key: str = Field(min_length=8)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    connectors: list[ConnectorBody] = []

    def to_registration(self) -> ChargePointRegistration:
        specs = [ConnectorSpec(c.connector_id, c.connector_type, c.max_power_kw) for c in self.connectors]
        return ChargePointRegistration(self.id, self.auth_key, self.latitude, self.longitude, specs)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=RegisteredOut)
async def register_charge_point(
    body: RegisterChargePoint, service: DeviceService = Depends(get_device_service)
):
    await service.register(body.to_registration())
    return {"id": body.id}


@router.get("", response_model=list[ChargePointOut])
async def list_charge_points(service: DeviceService = Depends(get_device_service)):
    return await service.list_charge_points()
