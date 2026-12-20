from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.db import create_pool
from app.dependencies import build_account_service
from app.modules.account.router import router as account_router
from app.modules.device.repository import PostgresChargePointRepository
from app.modules.device.router import router as device_router
from app.modules.device.service import DeviceService
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.remote_router import router as remote_router
from app.modules.ocpp.router import router as ocpp_router
from app.modules.station.router import router as station_router


async def _ensure_admin(app: FastAPI) -> None:
    if settings.admin_email and settings.admin_password:
        await build_account_service(app.state.pool).ensure_admin(settings.admin_email, settings.admin_password)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = await create_pool(settings.database_url)
    app.state.connections = ConnectionRegistry()
    await DeviceService(PostgresChargePointRepository(app.state.pool)).mark_all_offline()
    await _ensure_admin(app)
    yield
    await app.state.pool.close()


app = FastAPI(title="EV Charging Platform", lifespan=lifespan)
app.include_router(device_router)
app.include_router(ocpp_router)
app.include_router(remote_router)
app.include_router(account_router)
app.include_router(station_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
