import logging
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI

from app.cache import create_redis
from app.config import settings
from app.db import create_pool
from app.dependencies import build_reservation_service
from app.http_errors import ErrorTable, install_error_handlers
from app.modules.account.dependencies import build_account_service
from app.modules.account.http_errors import ERRORS as ACCOUNT_ERRORS
from app.modules.account.router import router as account_router
from app.modules.device.dependencies import build_device_service
from app.modules.device.http_errors import ERRORS as DEVICE_ERRORS
from app.modules.device.router import router as device_router
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.http_errors import ERRORS as OCPP_ERRORS
from app.modules.ocpp.remote_router import router as remote_router
from app.modules.ocpp.router import router as ocpp_router
from app.modules.payment.dependencies import build_payment_service
from app.modules.payment.expiry import running_order_expiry
from app.modules.payment.http_errors import ERRORS as PAYMENT_ERRORS
from app.modules.payment.router import router as payment_router
from app.modules.reservation.dependencies import build_reservation_policy
from app.modules.reservation.expiry import running_expiry_loop
from app.modules.reservation.http_errors import reservation_errors
from app.modules.reservation.router import router as reservation_router
from app.modules.station.router import router as station_router
from app.modules.vehicle.http_errors import ERRORS as VEHICLE_ERRORS
from app.modules.vehicle.router import router as vehicle_router


logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


async def _ensure_admin(app: FastAPI) -> None:
    if settings.admin_email and settings.admin_password:
        await build_account_service(app.state.pool).ensure_admin(settings.admin_email, settings.admin_password)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # AsyncExitStack đóng ngược thứ tự đã mở, kể cả khi một bước khởi động giữa chừng bị lỗi.
    async with AsyncExitStack() as resources:
        app.state.pool = await create_pool(settings.database_url)
        resources.push_async_callback(app.state.pool.close)
        app.state.redis = await create_redis(settings.redis_url)
        resources.push_async_callback(app.state.redis.aclose)
        app.state.connections = ConnectionRegistry()
        # Vào sau pool và redis nên ra trước: tác vụ nền dừng xong mới đóng kết nối nó đang dùng.
        await resources.enter_async_context(running_expiry_loop(
            build_reservation_service(app.state.pool, app.state.redis),
            settings.reservation_expiry_interval_seconds,
        ))
        await resources.enter_async_context(running_order_expiry(
            build_payment_service(app.state.pool), settings.payment_expiry_interval_seconds
        ))
        await build_device_service(app.state.pool).mark_all_offline()
        await _ensure_admin(app)
        logger.info("Backend sẵn sàng")
        yield


app = FastAPI(title="EV Charging Platform", lifespan=lifespan)
ERROR_TABLE: ErrorTable = {
    **ACCOUNT_ERRORS,
    **DEVICE_ERRORS,
    **OCPP_ERRORS,
    **VEHICLE_ERRORS,
    **PAYMENT_ERRORS,
    **reservation_errors(build_reservation_policy()),
}
install_error_handlers(app, ERROR_TABLE)
app.include_router(device_router)
app.include_router(ocpp_router)
app.include_router(remote_router)
app.include_router(account_router)
app.include_router(station_router)
app.include_router(vehicle_router)
app.include_router(payment_router)
app.include_router(reservation_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
