"""Mở kết nối WebSocket của một trụ tới server."""
import asyncio
import base64
from contextlib import asynccontextmanager

import websockets

from charge_point import ChargePoint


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
