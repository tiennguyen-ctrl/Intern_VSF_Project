import asyncio

import pytest
from fastapi.testclient import TestClient

from app.dependencies import (
    get_account_service,
    get_connections,
    get_device_service,
    get_ocpp_services,
    get_station_search,
)
from app.main import app
from app.modules.account.service import AccountService
from app.modules.account.tokens import TokenIssuer
from app.modules.device.models import ChargePointRegistration
from app.modules.device.service import DeviceService
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.services import OcppServices
from app.modules.session.service import SessionService
from app.modules.station.service import StationSearch
from tests.fakes import (
    InMemoryAccountRepository,
    InMemoryChargePointRepository,
    InMemorySessionRepository,
    InMemoryStationRepository,
)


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
def client(repository, session_repository, station_repository, accounts) -> TestClient:
    """Client chưa đăng nhập; test gửi kèm admin_headers hoặc user_headers khi cần."""
    device = DeviceService(repository)
    services = OcppServices(device=device, session=SessionService(session_repository))
    app.dependency_overrides[get_device_service] = lambda: device
    app.dependency_overrides[get_ocpp_services] = lambda: services
    registry = ConnectionRegistry()
    app.dependency_overrides[get_connections] = lambda: registry
    app.dependency_overrides[get_account_service] = lambda: accounts
    app.dependency_overrides[get_station_search] = lambda: StationSearch(station_repository)
    asyncio.run(device.register(ChargePointRegistration("CP001", "secret-key-1")))
    yield TestClient(app)
    app.dependency_overrides.clear()
