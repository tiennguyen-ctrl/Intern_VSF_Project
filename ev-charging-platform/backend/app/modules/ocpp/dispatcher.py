import logging

from app.modules.ocpp.connections import ChargePointSession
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
from app.modules.ocpp.payload import InvalidPayloadError
from app.modules.ocpp.services import OcppServices
from app.modules.session.errors import UnknownTransactionError


logger = logging.getLogger(__name__)


async def _answer_call(services: OcppServices, charge_point_id: str, call: Call) -> str:
    handler = HANDLERS.get(call.action)
    if handler is None:
        logger.warning("Trụ %r gửi bản tin chưa hỗ trợ: %r", charge_point_id, call.action)
        return build_call_error(call.unique_id, "NotImplemented", call.action)
    try:
        return build_call_result(call.unique_id, await handler(services, charge_point_id, call.payload))
    except InvalidPayloadError as invalid:
        logger.warning("Trụ %r gửi %r sai định dạng: %s", charge_point_id, call.action, invalid)
        return build_call_error(call.unique_id, "FormationViolation", str(invalid))
    except UnknownTransactionError as unknown:
        logger.warning("Trụ %r gửi %r với giao dịch không tồn tại: %s", charge_point_id, call.action, unknown)
        return build_call_error(call.unique_id, "PropertyConstraintViolation", f"Giao dịch {unknown}")
    except Exception:  # Ranh giới cuối: một bản tin lỗi không được làm sập kết nối của trụ.
        logger.exception("Lỗi không lường trước khi xử lý %r từ trụ %r", call.action, charge_point_id)
        return build_call_error(call.unique_id, "InternalError", "Lỗi nội bộ")


async def handle_frame(services: OcppServices, session: ChargePointSession, raw: str) -> None:
    """Xử lý một bản tin nhận từ trụ: trả lời CALL, hoặc chuyển kết quả/lỗi cho lệnh đang chờ."""
    try:
        frame = parse_frame(raw)
    except MalformedFrameError:
        logger.warning("Trụ %r gửi bản tin không đúng định dạng OCPP-J", session.charge_point_id)
        await session.websocket.send_text(build_call_error("", "FormationViolation", "Bản tin không hợp lệ"))
        return
    if isinstance(frame, Call):
        await session.websocket.send_text(await _answer_call(services, session.charge_point_id, frame))
    elif isinstance(frame, CallResult):
        session.connection.resolve(frame.unique_id, frame.payload)
    elif isinstance(frame, CallError):
        session.connection.reject(frame.unique_id, frame.code, frame.description)
