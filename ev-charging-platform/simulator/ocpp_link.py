"""Đường truyền OCPP 1.6J của một trụ: gửi lệnh chờ kết quả và trả lời lệnh từ server.

Chỉ lo khung bản tin (CALL, CALL_RESULT, CALL_ERROR); không biết gì về phiên sạc hay trạng thái trụ.
"""
import asyncio
import json
import uuid
from collections.abc import Callable, Mapping

CALL, CALL_RESULT, CALL_ERROR = 2, 3, 4

# Nơi ghi nhật ký; mặc định in ra màn hình, test truyền hàm khác để kiểm tra nội dung.
Log = Callable[[str], None]

# Nhận payload của lệnh từ server, trả True nếu chấp nhận.
CommandHandler = Callable[[dict], bool]


class ServerRejectedError(Exception):
    """Server trả CALLERROR cho một lệnh của trụ."""

    def __init__(self, code: str, description: str) -> None:
        super().__init__(f"{code}: {description}")
        self.code = code


class OcppLink:
    def __init__(
        self, ws, name: str, command_handlers: Mapping[str, CommandHandler], log: Log = print
    ) -> None:
        self._ws = ws
        self._name = name
        self._log = log
        self._command_handlers = command_handlers
        self._pending: dict[str, asyncio.Future] = {}

    async def read_loop(self) -> None:
        try:
            async for raw in self._ws:
                await self._handle(json.loads(raw))
        finally:
            self._fail_pending(ConnectionError("Kết nối đã đóng"))

    async def call(self, action: str, payload: dict) -> dict:
        unique_id = str(uuid.uuid4())
        reply = asyncio.get_running_loop().create_future()
        self._pending[unique_id] = reply
        await self._ws.send(json.dumps([CALL, unique_id, action, payload]))
        try:
            result = await reply
        except ServerRejectedError as error:
            self._log(f"[{self._name}] {action} -> LỖI {error}")
            raise
        self._log(f"[{self._name}] {action} -> {result}")
        return result

    def abort(self) -> None:
        """Mất kết nối đột ngột, không gửi gì thêm (như rút dây mạng)."""
        self._ws.transport.abort()

    async def _handle(self, message: list) -> None:
        message_type, unique_id, *rest = message
        if message_type == CALL:
            await self._answer(unique_id, rest[0], rest[1])
        elif message_type == CALL_RESULT:
            self._settle(unique_id, result=rest[0])
        elif message_type == CALL_ERROR:
            self._settle(unique_id, error=ServerRejectedError(rest[0], rest[1]))

    def _settle(self, unique_id: str, result: dict | None = None, error: Exception | None = None) -> None:
        """Trả kết quả (hoặc lỗi) cho lệnh đang chờ; bỏ qua mã không biết hoặc đã xong."""
        reply = self._pending.pop(unique_id, None)
        if reply is None or reply.done():
            return
        if error is not None:
            reply.set_exception(error)
        else:
            reply.set_result(result)

    def _fail_pending(self, error: Exception) -> None:
        for unique_id in list(self._pending):
            self._settle(unique_id, error=error)

    async def _answer(self, unique_id: str, action: str, payload: dict) -> None:
        self._log(f"[{self._name}] <- server: {action} {payload}")
        handler = self._command_handlers.get(action)
        if handler is None:
            await self._ws.send(json.dumps([CALL_ERROR, unique_id, "NotImplemented", action, {}]))
            return
        accepted = handler(payload)
        await self._ws.send(json.dumps([CALL_RESULT, unique_id, {"status": "Accepted" if accepted else "Rejected"}]))
