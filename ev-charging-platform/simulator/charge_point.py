"""Một trụ sạc giả lập nói OCPP 1.6J: gửi bản tin lên server và trả lời lệnh từ xa."""
import asyncio
import base64
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import websockets

CALL, CALL_RESULT, CALL_ERROR = 2, 3, 4


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ChargePoint:
    def __init__(self, ws, charge_point_id: str, connector_id: int = 1) -> None:
        self._ws = ws
        self.id = charge_point_id
        self._connector_id = connector_id
        self._pending: dict[str, asyncio.Future] = {}
        self._background: set[asyncio.Task] = set()
        self.heartbeat_interval = 30
        self.transaction_id: int | None = None
        self.meter_wh = 0
        # Thêm lệnh từ server mới bằng cách thêm một mục vào đây.
        self._command_handlers = {
            "RemoteStartTransaction": self._on_remote_start,
            "RemoteStopTransaction": self._on_remote_stop,
        }

    # --- giao tiếp ---

    async def read_loop(self) -> None:
        async for raw in self._ws:
            message = json.loads(raw)
            if message[0] == CALL_RESULT:
                self._pending.pop(message[1]).set_result(message[2])
            elif message[0] == CALL:
                await self._answer(message[1], message[2], message[3])

    async def call(self, action: str, payload: dict) -> dict:
        unique_id = str(uuid.uuid4())
        reply = asyncio.get_running_loop().create_future()
        self._pending[unique_id] = reply
        await self._ws.send(json.dumps([CALL, unique_id, action, payload]))
        result = await reply
        print(f"[{self.id}] {action} -> {result}")
        return result

    def abort(self) -> None:
        """Mất kết nối đột ngột, không gửi gì thêm (như rút dây mạng)."""
        self._ws.transport.abort()

    # --- hành vi của trụ ---

    async def boot(self) -> None:
        reply = await self.call("BootNotification", {"chargePointVendor": "Simulator", "chargePointModel": "SIM-1"})
        self.heartbeat_interval = reply["interval"]
        await self.report_status("Available")

    async def report_status(self, status: str, error_code: str = "NoError") -> None:
        await self.call("StatusNotification", {
            "connectorId": self._connector_id, "status": status, "errorCode": error_code,
        })

    async def heartbeats(self, count: int) -> None:
        for _ in range(count):
            await asyncio.sleep(self.heartbeat_interval)
            await self.call("Heartbeat", {})

    async def start_transaction(self, id_tag: str, at: str | None = None) -> None:
        self.meter_wh = 0
        reply = await self.call("StartTransaction", {
            "connectorId": self._connector_id, "idTag": id_tag, "meterStart": 0, "timestamp": at or now(),
        })
        self.transaction_id = reply["transactionId"]

    async def send_meter(self, reading_wh: int, at: str | None = None) -> None:
        self.meter_wh = reading_wh
        await self.call("MeterValues", {
            "connectorId": self._connector_id, "transactionId": self.transaction_id,
            "meterValue": [{"timestamp": at or now(), "sampledValue": [{"value": str(reading_wh)}]}],
        })

    async def stop_transaction(self, reason: str, at: str | None = None) -> None:
        await self.call("StopTransaction", {
            "transactionId": self.transaction_id, "meterStop": self.meter_wh,
            "timestamp": at or now(), "reason": reason,
        })
        self.transaction_id = None

    # --- lệnh từ server ---

    async def _answer(self, unique_id: str, action: str, payload: dict) -> None:
        print(f"[{self.id}] <- server: {action} {payload}")
        handler = self._command_handlers.get(action)
        if handler is None:
            await self._ws.send(json.dumps([CALL_ERROR, unique_id, "NotImplemented", action, {}]))
            return
        accepted = handler(payload)
        await self._reply(unique_id, {"status": "Accepted" if accepted else "Rejected"})

    def _on_remote_start(self, payload: dict) -> bool:
        if self.transaction_id is not None:
            return False
        self._spawn(self.start_transaction(payload["idTag"]))
        return True

    def _on_remote_stop(self, payload: dict) -> bool:
        if self.transaction_id is None or payload["transactionId"] != self.transaction_id:
            return False
        self._spawn(self.stop_transaction("Remote"))
        return True

    async def _reply(self, unique_id: str, payload: dict) -> None:
        await self._ws.send(json.dumps([CALL_RESULT, unique_id, payload]))

    def _spawn(self, coroutine) -> None:
        # Trụ trả lời lệnh trước, rồi mới gửi StartTransaction/StopTransaction (đúng OCPP).
        task = asyncio.create_task(coroutine)
        self._background.add(task)
        task.add_done_callback(self._background.discard)


def connection_factory(url: str, charge_point_id: str, key: str):
    """Trả về hàm mở một kết nối mới của trụ; dùng `async with connect() as charge_point`."""

    @asynccontextmanager
    async def connect():
        token = base64.b64encode(f"{charge_point_id}:{key}".encode()).decode()
        async with websockets.connect(
            f"{url}/{charge_point_id}",
            subprotocols=["ocpp1.6"],
            additional_headers={"Authorization": f"Basic {token}"},
        ) as ws:
            charge_point = ChargePoint(ws, charge_point_id)
            reader = asyncio.create_task(charge_point.read_loop())
            try:
                yield charge_point
            finally:
                reader.cancel()

    return connect
