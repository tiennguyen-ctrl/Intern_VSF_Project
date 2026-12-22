import asyncio
import os
from datetime import timedelta

import pytest

# Phải đặt trước khi import app: cấu hình bắt buộc có JWT_SECRET.
os.environ.setdefault("JWT_SECRET", "test-only-secret-0123456789-0123456789")

from fastapi.testclient import TestClient

from app.dependencies import get_connections, get_ocpp_services, get_reservation_service, get_station_search
from app.main import app
from app.modules.account.dependencies import get_account_service
from app.modules.account.service import AccountService
from app.modules.account.tokens import TokenIssuer
from app.modules.device.dependencies import get_device_service
from app.modules.device.models import ChargePointRegistration
from app.modules.device.service import DeviceService
from app.modules.ocpp.authorization import StartAuthorizer
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.services import OcppServices
from app.modules.payment.billing import ChargeBiller
from app.modules.payment.dependencies import get_payment_service, get_webhook_secret
from app.modules.payment.penalty import PenaltyCharger, PenaltyPolicy
from app.modules.payment.provider import BankAccount, VietQrProvider
from app.modules.payment.service import PaymentService
from app.modules.payment.tariff import TariffPolicy
from app.modules.reservation.service import ReservationService
from app.modules.session.service import SessionService
from app.modules.station.service import StationSearch
from app.modules.vehicle.dependencies import get_vehicle_service
from app.modules.vehicle.service import VehicleService
from tests.policy import POLICY
from tests.fakes import (
    InMemoryAccountRepository,
    InMemoryChargePointRepository,
    InMemoryLedgerRepository,
    InMemoryPaymentOrderRepository,
    InMemoryReservationRepository,
    InMemorySessionRepository,
    InMemorySlotLock,
    InMemoryStationRepository,
    InMemoryVehicleRepository,
)


# Khác mặc định của ứng dụng (30), để test chứng minh giá trị được truyền vào chứ không đọc từ cấu hình toàn cục.
HEARTBEAT_INTERVAL = 45
WEBHOOK_SECRET = "test-webhook-secret-0123456789"


@pytest.fixture
def repository() -> InMemoryChargePointRepository:
    return InMemoryChargePointRepository()


@pytest.fixture
def session_repository() -> InMemorySessionRepository:
    return InMemorySessionRepository()


@pytest.fixture
def station_repository() -> InMemoryStationRepository:
    return InMemoryStationRepository()


@pytest.fixture
def reservation_repository() -> InMemoryReservationRepository:
    return InMemoryReservationRepository()


@pytest.fixture
def vehicles() -> VehicleService:
    return VehicleService(InMemoryVehicleRepository())


@pytest.fixture
def payments() -> PaymentService:
    account = BankAccount("VCB", "0123456789", "EV DEMO")
    provider = VietQrProvider(account, "https://img.vietqr.io/image", "compact2")
    return PaymentService(
        InMemoryPaymentOrderRepository(), InMemoryLedgerRepository(), provider, timedelta(hours=24)
    )


@pytest.fixture
def accounts() -> AccountService:
    return AccountService(InMemoryAccountRepository(), TokenIssuer("test-secret-0123456789-0123456789", 60))


def _bearer(accounts: AccountService, email: str) -> dict[str, str]:
    token = asyncio.run(accounts.login(email, "password-123"))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(accounts) -> dict[str, str]:
    asyncio.run(accounts.ensure_admin("admin@example.com", "password-123"))
    return _bearer(accounts, "admin@example.com")


@pytest.fixture
def user_headers(accounts) -> dict[str, str]:
    asyncio.run(accounts.register("driver@example.com", "password-123", "Driver"))
    return _bearer(accounts, "driver@example.com")


@pytest.fixture
def reservation_service(reservation_repository, payments) -> ReservationService:
    """Giữ chỗ nối với thanh toán như ở ứng dụng thật: hủy muộn và no-show bị phạt, còn nợ phạt thì bị chặn."""
    return ReservationService(
        reservation_repository, InMemorySlotLock(), POLICY,
        listeners=[PenaltyCharger(payments, PenaltyPolicy(10_000, 20_000))], debts=payments,
    )


@pytest.fixture
def other_user_headers(accounts) -> dict[str, str]:
    """Người dùng thứ hai, để thử các ca liên quan đến dữ liệu của người khác."""
    asyncio.run(accounts.register("other@example.com", "password-123", "Other"))
    return _bearer(accounts, "other@example.com")


@pytest.fixture
def client(
    repository, session_repository, station_repository, reservation_service, accounts, vehicles, payments
) -> TestClient:
    """Client chưa đăng nhập; test gửi kèm admin_headers hoặc user_headers khi cần."""
    device = DeviceService(repository)
    authorizer = StartAuthorizer(accounts, reservation_service)
    services = OcppServices(
        device=device,
        session=SessionService(session_repository, listeners=[ChargeBiller(accounts, payments, TariffPolicy(3_500))]),
        authorizer=authorizer,
        heartbeat_interval_seconds=HEARTBEAT_INTERVAL,
    )
    app.dependency_overrides[get_device_service] = lambda: device
    app.dependency_overrides[get_ocpp_services] = lambda: services
    registry = ConnectionRegistry()
    app.dependency_overrides[get_connections] = lambda: registry
    app.dependency_overrides[get_account_service] = lambda: accounts
    app.dependency_overrides[get_station_search] = lambda: StationSearch(station_repository, vehicles)
    app.dependency_overrides[get_vehicle_service] = lambda: vehicles
    app.dependency_overrides[get_payment_service] = lambda: payments
    app.dependency_overrides[get_webhook_secret] = lambda: WEBHOOK_SECRET
    app.dependency_overrides[get_reservation_service] = lambda: reservation_service
    asyncio.run(device.register(ChargePointRegistration("CP001", "secret-key-1")))
    yield TestClient(app)
    app.dependency_overrides.clear()
