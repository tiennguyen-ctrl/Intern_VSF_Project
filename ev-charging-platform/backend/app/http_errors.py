"""Cơ chế chung đổi lỗi nghiệp vụ thành phản hồi HTTP: mã lỗi, lỗi gì và cách khắc phục.

Mỗi module tự khai báo bảng lỗi của mình (module/http_errors.py); main.py gộp các bảng rồi gọi
install_error_handlers. Thêm module hoặc lỗi mới không phải sửa file này (Open-Closed).
"""

from collections.abc import Callable

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

Message = str | Callable[[Exception], str]
ErrorTable = dict[type[Exception], tuple[int, Message]]

VALIDATION_SUMMARY = "Dữ liệu gửi lên chưa hợp lệ. Hãy sửa các trường nêu trong 'errors' rồi gửi lại."
_VALIDATION_HINTS = {
    "missing": "Thiếu trường bắt buộc. Hãy bổ sung trường này.",
    "json_invalid": "Nội dung gửi lên không phải JSON hợp lệ. Hãy kiểm tra dấu ngoặc và dấu phẩy.",
}


def _handler_for(code: int, message: Message):
    async def handle(_request: Request, error: Exception) -> JSONResponse:
        text = message(error) if callable(message) else message
        return JSONResponse({"detail": text}, status_code=code)

    return handle


def _validation_hint(problem: dict) -> str:
    known = _VALIDATION_HINTS.get(problem["type"])
    if known:
        return known
    reason = problem["msg"].removeprefix("Value error, ")
    return f"Giá trị không hợp lệ: {reason}. Hãy sửa lại cho đúng yêu cầu."


async def _validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    problems = [
        {
            "in": str(problem["loc"][0]),
            "field": ".".join(str(part) for part in problem["loc"][1:]),
            "message": _validation_hint(problem),
        }
        for problem in error.errors()
    ]
    body = {"detail": VALIDATION_SUMMARY, "errors": problems}
    return JSONResponse(body, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


def install_error_handlers(app: FastAPI, table: ErrorTable) -> None:
    for error_type, (code, message) in table.items():
        app.add_exception_handler(error_type, _handler_for(code, message))
    app.add_exception_handler(RequestValidationError, _validation_error)
