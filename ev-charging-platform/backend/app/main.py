from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.db import create_pool
from app.modules.device.repository import PostgresChargePointRepository
from app.modules.device.router import router as device_router
from app.modules.device.service import DeviceService
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.remote_router import router as remote_router
from app.modules.ocpp.router import router as ocpp_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = await create_pool(settings.database_url)
    app.state.connections = ConnectionRegistry()
    await DeviceService(PostgresChargePointRepository(app.state.pool)).mark_all_offline()
    yield
    await app.state.pool.close()


app = FastAPI(title="EV Charging Platform", lifespan=lifespan)
app.include_router(device_router)
app.include_router(ocpp_router)
app.include_router(remote_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
