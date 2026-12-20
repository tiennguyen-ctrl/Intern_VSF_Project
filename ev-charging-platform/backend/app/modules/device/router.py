from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth import require_admin
from app.dependencies import DeviceServiceDep
from app.modules.device.errors import DuplicateChargePointError
from app.modules.device.models import ChargePointRegistration, ConnectorSpec, ConnectorType
from app.modules.device.service import DeviceService

router = APIRouter(prefix="/charge-points", tags=["device"], dependencies=[Depends(require_admin)])


class ConnectorBody(BaseModel):
    connector_id: int = Field(ge=1)
    connector_type: ConnectorType
    max_power_kw: float = Field(gt=0)


class RegisterChargePoint(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    auth_key: str = Field(min_length=8)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    connectors: list[ConnectorBody] = []

    def to_registration(self) -> ChargePointRegistration:
        specs = [ConnectorSpec(c.connector_id, c.connector_type, c.max_power_kw) for c in self.connectors]
        return ChargePointRegistration(self.id, self.auth_key, self.latitude, self.longitude, specs)


@router.post("", status_code=status.HTTP_201_CREATED)
async def register_charge_point(body: RegisterChargePoint, service: DeviceService = DeviceServiceDep):
    try:
        await service.register(body.to_registration())
    except DuplicateChargePointError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Mã trụ hoặc đầu sạc đã tồn tại")
    return {"id": body.id}


@router.get("")
async def list_charge_points(service: DeviceService = DeviceServiceDep):
    return await service.list_charge_points()
