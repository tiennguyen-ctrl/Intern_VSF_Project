from fastapi import status

from app.http_errors import ErrorTable
from app.modules.ocpp.connections import ChargePointNotConnectedError, CommandRejectedError, CommandTimeoutError

NOT_CONNECTED = "Trụ đang không kết nối với hệ thống. Hãy kiểm tra trụ có đang bật và online không rồi thử lại."
NOT_ANSWERING = "Trụ không trả lời lệnh trong thời gian chờ. Hãy thử lại sau ít phút."

ERRORS: ErrorTable = {
    ChargePointNotConnectedError: (status.HTTP_409_CONFLICT, NOT_CONNECTED),
    CommandTimeoutError: (status.HTTP_504_GATEWAY_TIMEOUT, NOT_ANSWERING),
    CommandRejectedError: (
        status.HTTP_502_BAD_GATEWAY,
        lambda error: f"Trụ từ chối lệnh (mã lỗi {error.code}). Hãy kiểm tra trạng thái trụ rồi thử lại.",
    ),
}
