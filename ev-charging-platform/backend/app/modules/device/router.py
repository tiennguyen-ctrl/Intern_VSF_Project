from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import DeviceServiceDep
from app.modules.device.errors import DuplicateChargePointError
from app.modules.device.service import DeviceService

router = APIRouter(prefix="/charge-points", tags=["device"])


class RegisterChargePoint(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    auth_key: str = Field(min_length=8)


# [TODO] Chưa có xác thực người gọi; sẽ yêu cầu vai trò quản trị khi có JWT (nhánh 9).
@router.post("", status_code=status.HTTP_201_CREATED)
async def register_charge_point(body: RegisterChargePoint, service: DeviceService = DeviceServiceDep):
    try:
        await service.register(body.id, body.auth_key)
    except DuplicateChargePointError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Mã trụ đã tồn tại")
    return {"id": body.id}


@router.get("")
async def list_charge_points(service: DeviceService = DeviceServiceDep):
    return await service.list_charge_points()
