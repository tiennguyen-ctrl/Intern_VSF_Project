"""Một trụ sạc giả lập: hành vi của trụ (boot, báo trạng thái, phiên sạc, lệnh từ xa) trên đường truyền OCPP."""
import asyncio
from collections.abc import Coroutine
from datetime import datetime, UTC

from errors import StartRefusedError
from ocpp_link import Log, OcppLink


ACCEPTED = "Accepted"


def now() -> str:
    return datetime.now(UTC).isoformat()


class ChargePoint:
    def __init__(self, ws, charge_point_id: str, connector_id: int = 1, log: Log = print) -> None:
        self.id = charge_point_id
        self._log = log
        self._connector_id = connector_id
        self._background: set[asyncio.Task] = set()
        self.heartbeat_interval = 30
        self._transaction_id: int | None = None
        self._meter_wh = 0
        # Thêm lệnh từ server mới bằng cách thêm một mục vào đây.
        self._link = OcppLink(ws, charge_point_id, {
            "RemoteStartTransaction": self._on_remote_start,
            "RemoteStopTransaction": self._on_remote_stop,
        }, log)

    @property
    def transaction_id(self) -> int | None:
        return self._transaction_id

    @property
    def meter_wh(self) -> int:
        return self._meter_wh

    # --- đường truyền ---

    async def read_loop(self) -> None:
        await self._link.read_loop()

    async def call(self, action: str, payload: dict) -> dict:
        return await self._link.call(action, payload)

    def abort(self) -> None:
        self._link.abort()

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
        self._meter_wh = 0
        reply = await self.call("StartTransaction", {
            "connectorId": self._connector_id, "idTag": id_tag, "meterStart": 0, "timestamp": at or now(),
        })
        status = reply["idTagInfo"]["status"]
        if status != ACCEPTED:
            raise StartRefusedError(id_tag, status)
        self._transaction_id = reply["transactionId"]

    async def send_meter(self, reading_wh: int, at: str | None = None) -> None:
        self._meter_wh = reading_wh
        await self.call("MeterValues", {
            "connectorId": self._connector_id, "transactionId": self._transaction_id,
            "meterValue": [{"timestamp": at or now(), "sampledValue": [{"value": str(reading_wh)}]}],
        })

    async def stop_transaction(self, reason: str, at: str | None = None, meter_stop: int | None = None) -> None:
        """Báo dừng phiên; `meter_stop` mặc định là số đo gần nhất đã gửi."""
        if meter_stop is not None:
            self._meter_wh = meter_stop
        await self.call("StopTransaction", {
            "transactionId": self._transaction_id, "meterStop": self._meter_wh,
            "timestamp": at or now(), "reason": reason,
        })
        self._transaction_id = None

    def resume(self, transaction_id: int, meter_wh: int) -> None:
        """Nhận lại phiên sạc dở dang sau khi kết nối lại (trụ thật nhớ phiên qua lần mất mạng)."""
        self._transaction_id = transaction_id
        self._meter_wh = meter_wh

    # --- lệnh từ server ---

    def _on_remote_start(self, payload: dict) -> bool:
        if self._transaction_id is not None:
            return False
        self._spawn(self.start_transaction(payload["idTag"]))
        return True

    def _on_remote_stop(self, payload: dict) -> bool:
        if self._transaction_id is None or payload["transactionId"] != self._transaction_id:
            return False
        self._spawn(self.stop_transaction("Remote"))
        return True

    def _spawn(self, coroutine: Coroutine) -> None:
        # Trụ trả lời lệnh trước, rồi mới gửi StartTransaction/StopTransaction (đúng OCPP).
        task = asyncio.create_task(coroutine)
        self._background.add(task)
        task.add_done_callback(self._finish_background)

    def _finish_background(self, task: asyncio.Task) -> None:
        self._background.discard(task)
        if not task.cancelled() and task.exception() is not None:
            self._log(f"[{self.id}] LỖI tác vụ nền: {task.exception()!r}")
