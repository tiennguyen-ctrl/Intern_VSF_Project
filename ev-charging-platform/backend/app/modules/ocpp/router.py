import base64
import binascii

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.dependencies import ConnectionsDep, OcppServicesDep
from app.modules.device.errors import AuthenticationFailedError
from app.modules.ocpp.connections import ConnectionRegistry, OcppConnection
from app.modules.ocpp.dispatcher import handle_frame
from app.modules.ocpp.services import OcppServices

router = APIRouter()

OCPP_SUBPROTOCOL = "ocpp1.6"


def _basic_auth_password(authorization: str | None, charge_point_id: str) -> str:
    """Lấy khóa xác thực từ header Basic (tên đăng nhập là mã trụ, mật khẩu là khóa)."""
    if not authorization or not authorization.startswith("Basic "):
        raise AuthenticationFailedError(charge_point_id)
    try:
        username, _, password = base64.b64decode(authorization[6:]).decode("utf-8").partition(":")
    except (binascii.Error, UnicodeDecodeError) as error:
        raise AuthenticationFailedError(charge_point_id) from error
    if username != charge_point_id:
        raise AuthenticationFailedError(charge_point_id)
    return password


async def _authenticate(websocket: WebSocket, charge_point_id: str, services: OcppServices) -> bool:
    try:
        password = _basic_auth_password(websocket.headers.get("authorization"), charge_point_id)
        await services.device.authenticate(charge_point_id, password)
    except AuthenticationFailedError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return False
    return True


async def _accept(websocket: WebSocket) -> None:
    offered = websocket.headers.get("sec-websocket-protocol", "")
    await websocket.accept(subprotocol=OCPP_SUBPROTOCOL if OCPP_SUBPROTOCOL in offered else None)


async def _serve(
    websocket: WebSocket, connection: OcppConnection, charge_point_id: str, services: OcppServices
) -> None:
    await services.device.mark_online(charge_point_id)
    while True:
        raw = await websocket.receive_text()
        await handle_frame(services, connection, websocket, charge_point_id, raw)


@router.websocket("/ocpp/{charge_point_id}")
async def ocpp_endpoint(
    websocket: WebSocket,
    charge_point_id: str,
    services: OcppServices = OcppServicesDep,
    registry: ConnectionRegistry = ConnectionsDep,
) -> None:
    if not await _authenticate(websocket, charge_point_id, services):
        return
    await _accept(websocket)
    connection = OcppConnection(websocket)
    registry.register(charge_point_id, connection)
    try:
        await _serve(websocket, connection, charge_point_id, services)
    except WebSocketDisconnect:
        pass
    finally:
        connection.close()
        # Nếu trụ đã kết nối lại thì kết nối mới đang giữ trạng thái online, không đánh dấu offline.
        if registry.unregister(charge_point_id, connection):
            await services.device.mark_offline(charge_point_id)
