import asyncio

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_connections, get_device_service, get_ocpp_services
from app.main import app
from app.modules.device.service import DeviceService
from app.modules.ocpp.connections import ConnectionRegistry
from app.modules.ocpp.services import OcppServices
from app.modules.session.service import SessionService
from tests.fakes import InMemoryChargePointRepository, InMemorySessionRepository


@pytest.fixture
def repository() -> InMemoryChargePointRepository:
    return InMemoryChargePointRepository()


@pytest.fixture
def session_repository() -> InMemorySessionRepository:
    return InMemorySessionRepository()


@pytest.fixture
def client(repository, session_repository) -> TestClient:
    device = DeviceService(repository)
    services = OcppServices(device=device, session=SessionService(session_repository))
    app.dependency_overrides[get_device_service] = lambda: device
    app.dependency_overrides[get_ocpp_services] = lambda: services
    registry = ConnectionRegistry()
    app.dependency_overrides[get_connections] = lambda: registry
    asyncio.run(device.register("CP001", "secret-key-1"))
    yield TestClient(app)
    app.dependency_overrides.clear()
