"""Sinh dữ liệu demo: nhiều trụ, mỗi trụ có nhiều phiên sạc trải trong vài ngày qua, gửi qua cổng OCPP thật.

Đây là dữ liệu GIẢ để thử hệ thống; các con số (giờ cao điểm, công suất, thời lượng) là giả định tạm,
chưa phải giả định chính thức của dự án.

Biến môi trường: CHARGE_POINTS (mặc định 8), SESSIONS_PER_POINT (10), DAYS (7), SEED (42),
CENTRAL_SYSTEM_URL, API_URL (xem config.py).
"""
import asyncio
import os
import random
import sys
from datetime import datetime, timedelta, UTC

from charge_point import connection_factory
from backend_api import charge_point_credentials, register
from config import CENTRAL_SYSTEM_URL

CHARGE_POINTS = int(os.getenv("CHARGE_POINTS", "8"))
SESSIONS_PER_POINT = int(os.getenv("SESSIONS_PER_POINT", "10"))
DAYS = int(os.getenv("DAYS", "7"))
SEED = int(os.getenv("SEED", "42"))

POWERS_KW = (7, 11, 22)
METER_INTERVAL = timedelta(minutes=10)
# Trọng số theo giờ trong ngày: cao điểm sáng (7-9h) và chiều tối (17-20h).
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 2, 4, 8, 8, 5, 4, 4, 5, 4, 4, 5, 7, 9, 10, 9, 6, 4, 2, 1]


def random_start(rng: random.Random) -> datetime:
    day = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(days=rng.randint(1, DAYS))
    hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
    return day.replace(hour=hour) + timedelta(minutes=rng.randint(0, 59))


def energy_wh(power_kw: float, elapsed: timedelta) -> int:
    """Điện năng (Wh) đã sạc sau khoảng thời gian `elapsed` ở công suất không đổi."""
    return int(power_kw * 1000 * elapsed.total_seconds() / 3600)


async def demo_session(charge_point, rng: random.Random) -> None:
    started = random_start(rng)
    duration = timedelta(minutes=rng.randint(20, 90))
    power_kw = rng.choice(POWERS_KW)
    await charge_point.start_transaction(f"TAG{rng.randint(1, 50):03d}", started.isoformat())
    elapsed = METER_INTERVAL
    while elapsed < duration:
        await charge_point.send_meter(energy_wh(power_kw, elapsed), (started + elapsed).isoformat())
        elapsed += METER_INTERVAL
    stopped_at = (started + duration).isoformat()
    await charge_point.stop_transaction("Local", stopped_at, meter_stop=energy_wh(power_kw, duration))


async def seed_charge_point(index: int, rng: random.Random) -> None:
    charge_point_id, key = charge_point_credentials(index)
    await asyncio.to_thread(register, index)
    async with connection_factory(CENTRAL_SYSTEM_URL, charge_point_id, key)() as charge_point:
        await charge_point.boot()
        for _ in range(SESSIONS_PER_POINT):
            await demo_session(charge_point, rng)


async def run() -> None:
    rng = random.Random(SEED)
    await asyncio.gather(*(seed_charge_point(i, random.Random(rng.random())) for i in range(1, CHARGE_POINTS + 1)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(run())
