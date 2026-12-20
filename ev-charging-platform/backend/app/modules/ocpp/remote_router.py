from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import get_remote_commands
from app.modules.ocpp.connections import (
    ChargePointNotConnectedError,
    CommandRejectedError,
    CommandTimeoutError,
)
from app.modules.ocpp.remote import RemoteCommands

router = APIRouter(prefix="/charge-points", tags=["remote"])

CommandsDep = Depends(get_remote_commands)


class RemoteStart(BaseModel):
    id_tag: str = Field(min_length=1, max_length=20)
    connector_id: int | None = Field(default=None, ge=1)


class RemoteStop(BaseModel):
    transaction_id: int


async def _execute(command) -> dict[str, str]:
    """Chạy lệnh xuống trụ và đổi lỗi nghiệp vụ thành mã HTTP."""
    try:
        return {"status": await command}
    except ChargePointNotConnectedError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Trụ không kết nối")
    except CommandTimeoutError:
        raise HTTPException(status.HTTP_504_GATEWAY_TIMEOUT, "Trụ không trả lời")
    except CommandRejectedError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Trụ báo lỗi {error.code}")


# [TODO] Hai endpoint dưới chưa yêu cầu đăng nhập; sẽ gắn vai trò khi có JWT (nhánh 9).
@router.post("/{charge_point_id}/remote-start")
async def remote_start(charge_point_id: str, body: RemoteStart, commands: RemoteCommands = CommandsDep):
    return await _execute(commands.start(charge_point_id, body.id_tag, body.connector_id))


@router.post("/{charge_point_id}/remote-stop")
async def remote_stop(charge_point_id: str, body: RemoteStop, commands: RemoteCommands = CommandsDep):
    return await _execute(commands.stop(charge_point_id, body.transaction_id))
