"""Chạy một hoặc nhiều trụ giả lập song song.

Biến môi trường:
  CHARGE_POINTS     số trụ chạy song song (mặc định 1); trụ thứ i có mã CP00i và khóa secret-key-i
  SCENARIO          idle | normal | fault | disconnect | reserved | mixed (mặc định normal)
                    reserved: tự tạo tài khoản demo và giữ chỗ đầu sạc 1 (cần backend đang chạy)
  HEARTBEAT_COUNT   số lần Heartbeat sau kịch bản; cũng là thời gian trụ còn kết nối để nhận lệnh từ xa
  RECONNECT_DELAY   giây chờ trước khi kết nối lại ở kịch bản disconnect
Địa chỉ backend và tài khoản quản trị (CENTRAL_SYSTEM_URL, API_URL, ADMIN_EMAIL, ADMIN_PASSWORD): xem config.py.
"""
import asyncio
import os
import sys

from backend_api import charge_point_credentials, holder_id_tag, register
from charge_point import connection_factory
from config import CENTRAL_SYSTEM_URL
from scenarios import MIXED_ORDER, SCENARIOS, ScenarioConfig

CHARGE_POINTS = int(os.getenv("CHARGE_POINTS", "1"))
SCENARIO = os.getenv("SCENARIO", "normal")
HEARTBEAT_COUNT = int(os.getenv("HEARTBEAT_COUNT", "3"))
RECONNECT_DELAY = float(os.getenv("RECONNECT_DELAY", "2"))


def scenario_for(index: int) -> str:
    return MIXED_ORDER[(index - 1) % len(MIXED_ORDER)] if SCENARIO == "mixed" else SCENARIO


async def run_charge_point(index: int) -> None:
    charge_point_id, key = charge_point_credentials(index)
    await asyncio.to_thread(register, index)
    scenario = scenario_for(index)
    print(f"[{charge_point_id}] kịch bản: {scenario}")
    holder_tag = await asyncio.to_thread(holder_id_tag, index) if scenario == "reserved" else ""
    await SCENARIOS[scenario](
        connection_factory(CENTRAL_SYSTEM_URL, charge_point_id, key),
        ScenarioConfig(heartbeats=HEARTBEAT_COUNT, reconnect_delay=RECONNECT_DELAY, holder_tag=holder_tag),
    )


async def run() -> None:
    await asyncio.gather(*(run_charge_point(index) for index in range(1, CHARGE_POINTS + 1)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # tránh lỗi in tiếng Việt trên Windows
    asyncio.run(run())
