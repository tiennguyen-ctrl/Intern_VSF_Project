from fastapi import WebSocket

from app.modules.ocpp.connections import OcppConnection
from app.modules.ocpp.frames import (
    Call,
    CallError,
    CallResult,
    MalformedFrameError,
    build_call_error,
    build_call_result,
    parse_frame,
)
from app.modules.ocpp.handlers import HANDLERS
from app.modules.ocpp.services import OcppServices
from app.modules.session.errors import UnknownTransactionError


async def _answer_call(services: OcppServices, charge_point_id: str, call: Call) -> str:
    handler = HANDLERS.get(call.action)
    if handler is None:
        return build_call_error(call.unique_id, "NotImplemented", call.action)
    try:
        return build_call_result(call.unique_id, await handler(services, charge_point_id, call.payload))
    except KeyError as missing:
        return build_call_error(call.unique_id, "FormationViolation", f"Thiếu trường {missing}")
    except (ValueError, TypeError) as invalid:
        return build_call_error(call.unique_id, "FormationViolation", f"Giá trị không hợp lệ: {invalid}")
    except UnknownTransactionError as unknown:
        return build_call_error(call.unique_id, "PropertyConstraintViolation", f"Giao dịch {unknown}")


async def handle_frame(
    services: OcppServices, connection: OcppConnection, websocket: WebSocket, charge_point_id: str, raw: str
) -> None:
    """Xử lý một bản tin nhận từ trụ: trả lời CALL, hoặc chuyển kết quả/lỗi cho lệnh đang chờ."""
    try:
        frame = parse_frame(raw)
    except MalformedFrameError:
        await websocket.send_text(build_call_error("", "FormationViolation", "Bản tin không hợp lệ"))
        return
    if isinstance(frame, Call):
        await websocket.send_text(await _answer_call(services, charge_point_id, frame))
    elif isinstance(frame, CallResult):
        connection.resolve(frame.unique_id, frame.payload)
    elif isinstance(frame, CallError):
        connection.reject(frame.unique_id, frame.code, frame.description)
