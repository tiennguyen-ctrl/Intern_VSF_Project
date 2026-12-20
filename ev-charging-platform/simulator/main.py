"""Chạy một hoặc nhiều trụ giả lập song song.

Biến môi trường:
  CHARGE_POINTS     số trụ chạy song song (mặc định 1); trụ thứ i có mã CP00i và khóa secret-key-i
  SCENARIO          idle | normal | fault | disconnect | mixed (mặc định normal)
  HEARTBEAT_COUNT   số lần Heartbeat sau kịch bản; cũng là thời gian trụ còn kết nối để nhận lệnh từ xa
  RECONNECT_DELAY   giây chờ trước khi kết nối lại ở kịch bản disconnect
  CENTRAL_SYSTEM_URL, API_URL   địa chỉ cổng OCPP và API của backend
"""
import asyncio
import json
import os
import sys
import urllib.error
import urllib.request

from charge_point import connection_factory
from scenarios import MIXED_ORDER, SCENARIOS, ScenarioConfig

CENTRAL_SYSTEM_URL = os.getenv("CENTRAL_SYSTEM_URL", "ws://localhost:8000/ocpp")
API_URL = os.getenv("API_URL", "http://localhost:8000")
CHARGE_POINTS = int(os.getenv("CHARGE_POINTS", "1"))
SCENARIO = os.getenv("SCENARIO", "normal")
HEARTBEAT_COUNT = int(os.getenv("HEARTBEAT_COUNT", "3"))
RECONNECT_DELAY = float(os.getenv("RECONNECT_DELAY", "2"))
CONFLICT = 409


def charge_point_credentials(index: int) -> tuple[str, str]:
    return f"CP{index:03d}", f"secret-key-{index}"


def scenario_for(index: int) -> str:
    return MIXED_ORDER[(index - 1) % len(MIXED_ORDER)] if SCENARIO == "mixed" else SCENARIO


def register(charge_point_id: str, key: str) -> None:
    request = urllib.request.Request(
        f"{API_URL}/charge-points",
        data=json.dumps({"id": charge_point_id, "auth_key": key}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request)
    except urllib.error.HTTPError as error:
        if error.code != CONFLICT:  # đã đăng ký từ trước thì bỏ qua
            raise


async def run_charge_point(index: int) -> None:
    charge_point_id, key = charge_point_credentials(index)
    await asyncio.to_thread(register, charge_point_id, key)
    scenario = scenario_for(index)
    print(f"[{charge_point_id}] kịch bản: {scenario}")
    await SCENARIOS[scenario](
        connection_factory(CENTRAL_SYSTEM_URL, charge_point_id, key),
        ScenarioConfig(heartbeats=HEARTBEAT_COUNT, reconnect_delay=RECONNECT_DELAY),
    )


async def run() -> None:
    await asyncio.gather(*(run_charge_point(index) for index in range(1, CHARGE_POINTS + 1)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # tránh lỗi in tiếng Việt trên Windows
    asyncio.run(run())
