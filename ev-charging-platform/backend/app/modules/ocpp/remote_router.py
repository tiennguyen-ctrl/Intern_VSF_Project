from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import require_admin
from app.dependencies import get_remote_commands
from app.modules.ocpp.remote import RemoteCommands

router = APIRouter(prefix="/charge-points", tags=["remote"], dependencies=[Depends(require_admin)])

class RemoteStart(BaseModel):
    id_tag: str = Field(min_length=1, max_length=20)
    connector_id: int | None = Field(default=None, ge=1)


class RemoteStop(BaseModel):
    transaction_id: int


class CommandResultOut(BaseModel):
    status: str


@router.post("/{charge_point_id}/remote-start", response_model=CommandResultOut)
async def remote_start(
    charge_point_id: str, body: RemoteStart, commands: RemoteCommands = Depends(get_remote_commands)
):
    return {"status": await commands.start(charge_point_id, body.id_tag, body.connector_id)}


@router.post("/{charge_point_id}/remote-stop", response_model=CommandResultOut)
async def remote_stop(
    charge_point_id: str, body: RemoteStop, commands: RemoteCommands = Depends(get_remote_commands)
):
    return {"status": await commands.stop(charge_point_id, body.transaction_id)}
