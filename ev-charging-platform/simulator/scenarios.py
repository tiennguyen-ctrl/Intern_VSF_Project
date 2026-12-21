"""Các kịch bản của một trụ giả lập. Mỗi kịch bản nhận hàm `connect` để mở (hoặc mở lại) kết nối."""
import asyncio
from dataclasses import dataclass

from charge_point import StartRefusedError

METER_READINGS_WH = (1000, 2500, 4000)


@dataclass(frozen=True)
class ScenarioConfig:
    heartbeats: int
    reconnect_delay: float
    holder_tag: str = ""  # idTag của người đã giữ chỗ (chỉ kịch bản `reserved` dùng)


async def idle(connect, config: ScenarioConfig) -> None:
    """Chỉ boot rồi chờ lệnh từ xa."""
    async with connect() as charge_point:
        await charge_point.boot()
        await charge_point.heartbeats(config.heartbeats)


async def normal(connect, config: ScenarioConfig) -> None:
    """Một phiên sạc bình thường, rồi Heartbeat."""
    async with connect() as charge_point:
        await charge_point.boot()
        await charge_point.start_transaction("TAG1")
        for reading in METER_READINGS_WH:
            await charge_point.send_meter(reading)
        await charge_point.stop_transaction("Local")
        await charge_point.heartbeats(config.heartbeats)


async def fault(connect, config: ScenarioConfig) -> None:
    """Trụ hỏng giữa phiên sạc: báo Faulted, dừng phiên, rồi nằm ở trạng thái hỏng."""
    async with connect() as charge_point:
        await charge_point.boot()
        await charge_point.start_transaction("TAG1")
        await charge_point.send_meter(METER_READINGS_WH[0])
        await charge_point.report_status("Faulted", "GroundFailure")
        await charge_point.stop_transaction("Other")
        await charge_point.heartbeats(config.heartbeats)


async def disconnect(connect, config: ScenarioConfig) -> None:
    """Mất kết nối giữa phiên sạc, sau đó kết nối lại và báo dừng phiên dở dang."""
    async with connect() as charge_point:
        await charge_point.boot()
        await charge_point.start_transaction("TAG1")
        await charge_point.send_meter(METER_READINGS_WH[0])
        transaction_id, meter_wh = charge_point.transaction_id, charge_point.meter_wh
        charge_point.abort()
    await asyncio.sleep(config.reconnect_delay)
    async with connect() as charge_point:
        await charge_point.boot()
        charge_point.resume(transaction_id, meter_wh)
        await charge_point.stop_transaction("PowerLoss")


async def reserved(connect, config: ScenarioConfig) -> None:
    """Đầu sạc đã được giữ chỗ: khách vãng lai (TAG1) bị chặn, người giữ chỗ sạc bình thường."""
    async with connect() as charge_point:
        await charge_point.boot()
        try:
            await charge_point.start_transaction("TAG1")
        except StartRefusedError as refusal:
            print(f"[{charge_point.id}] {refusal}")
        await charge_point.start_transaction(config.holder_tag)
        for reading in METER_READINGS_WH:
            await charge_point.send_meter(reading)
        await charge_point.stop_transaction("Local")
        await charge_point.heartbeats(config.heartbeats)


SCENARIOS = {"idle": idle, "normal": normal, "fault": fault, "disconnect": disconnect, "reserved": reserved}
MIXED_ORDER = ("normal", "disconnect", "fault")
