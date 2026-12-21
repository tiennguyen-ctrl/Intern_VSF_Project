import base64
import binascii
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status

from app.dependencies import get_connections, get_ocpp_services
from app.modules.device.errors import AuthenticationFailedError
from app.modules.ocpp.connections import ChargePointSession, ConnectionRegistry, OcppConnection
from app.modules.ocpp.dispatcher import handle_frame
from app.modules.ocpp.services import OcppServices

router = APIRouter()
logger = logging.getLogger(__name__)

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
        logger.warning("Trụ %r xác thực thất bại", charge_point_id)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return False
    return True


async def _accept(websocket: WebSocket) -> None:
    offered = websocket.headers.get("sec-websocket-protocol", "")
    await websocket.accept(subprotocol=OCPP_SUBPROTOCOL if OCPP_SUBPROTOCOL in offered else None)


async def _serve(session: ChargePointSession, services: OcppServices) -> None:
    await services.device.mark_online(session.charge_point_id)
    while True:
        raw = await session.websocket.receive_text()
        await handle_frame(services, session, raw)


@router.websocket("/ocpp/{charge_point_id}")
async def ocpp_endpoint(
    websocket: WebSocket,
    charge_point_id: str,
    services: OcppServices = Depends(get_ocpp_services),
    registry: ConnectionRegistry = Depends(get_connections),
) -> None:
    if not await _authenticate(websocket, charge_point_id, services):
        return
    await _accept(websocket)
    connection = OcppConnection(websocket)
    registry.register(charge_point_id, connection)
    logger.info("Trụ %r đã kết nối", charge_point_id)
    try:
        await _serve(ChargePointSession(charge_point_id, websocket, connection), services)
    except WebSocketDisconnect:
        pass
    finally:
        connection.close()
        # Nếu trụ đã kết nối lại thì kết nối mới đang giữ trạng thái online, không đánh dấu offline.
        if registry.unregister(charge_point_id, connection):
            await services.device.mark_offline(charge_point_id)
        logger.info("Trụ %r đã ngắt kết nối", charge_point_id)
