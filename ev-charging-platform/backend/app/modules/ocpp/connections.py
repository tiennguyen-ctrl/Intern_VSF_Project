import asyncio
import uuid
from dataclasses import dataclass

from fastapi import WebSocket

from app.modules.ocpp.frames import build_call


class ChargePointNotConnectedError(Exception):
    """Trụ không có kết nối đang mở."""


class CommandTimeoutError(Exception):
    """Trụ không trả lời lệnh trong thời gian cho phép."""


class CommandRejectedError(Exception):
    """Trụ trả về CALLERROR cho lệnh."""

    def __init__(self, code: str, description: str) -> None:
        super().__init__(f"{code}: {description}")
        self.code = code


class OcppConnection:
    """Một kết nối WebSocket của trụ; gửi lệnh xuống trụ và chờ trả lời."""

    def __init__(self, websocket: WebSocket) -> None:
        self._websocket = websocket
        self._pending: dict[str, asyncio.Future] = {}

    async def call(self, action: str, payload: dict, timeout: float) -> dict:
        unique_id = str(uuid.uuid4())
        reply = asyncio.get_running_loop().create_future()
        self._pending[unique_id] = reply
        try:
            await self._websocket.send_text(build_call(unique_id, action, payload))
            return await asyncio.wait_for(reply, timeout)
        except TimeoutError as error:
            raise CommandTimeoutError(action) from error
        finally:
            self._pending.pop(unique_id, None)

    def resolve(self, unique_id: str, payload: dict) -> None:
        reply = self._pending.get(unique_id)
        if reply is not None and not reply.done():
            reply.set_result(payload)

    def reject(self, unique_id: str, code: str, description: str) -> None:
        reply = self._pending.get(unique_id)
        if reply is not None and not reply.done():
            reply.set_exception(CommandRejectedError(code, description))

    def close(self) -> None:
        for reply in self._pending.values():
            if not reply.done():
                reply.set_exception(ChargePointNotConnectedError())


@dataclass(frozen=True)
class ChargePointSession:
    """Một phiên kết nối của một trụ: gom những thứ luôn đi cùng nhau khi xử lý bản tin."""

    charge_point_id: str
    websocket: WebSocket
    connection: OcppConnection


class ConnectionRegistry:
    def __init__(self) -> None:
        self._connections: dict[str, OcppConnection] = {}

    def register(self, charge_point_id: str, connection: OcppConnection) -> None:
        self._connections[charge_point_id] = connection

    def unregister(self, charge_point_id: str, connection: OcppConnection) -> bool:
        """Gỡ kết nối nếu nó vẫn là kết nối hiện tại của trụ; trả về True nếu đã gỡ.

        Nếu trụ đã kết nối lại bằng kết nối mới thì kết nối cũ không được gỡ nhầm.
        """
        if self._connections.get(charge_point_id) is not connection:
            return False
        del self._connections[charge_point_id]
        return True

    def get(self, charge_point_id: str) -> OcppConnection:
        try:
            return self._connections[charge_point_id]
        except KeyError as error:
            raise ChargePointNotConnectedError(charge_point_id) from error
