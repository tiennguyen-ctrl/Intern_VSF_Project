import asyncio

from app.modules.device.models import ChargePointRegistration
from app.modules.device.service import DeviceService

FULL_BODY = {
    "id": "CP002",
    "auth_key": "another-key-1",
    "latitude": 21.0285,
    "longitude": 105.8542,
    "connectors": [
        {"connector_id": 1, "connector_type": "CCS2", "max_power_kw": 150},
        {"connector_id": 2, "connector_type": "Type2", "max_power_kw": 22},
    ],
}


def test_register_charge_point_then_reject_duplicate(client, admin_headers):
    created = client.post("/charge-points", json=FULL_BODY, headers=admin_headers)
    assert created.status_code == 201
    duplicate = client.post("/charge-points", json=FULL_BODY, headers=admin_headers)
    assert duplicate.status_code == 409


def test_register_keeps_location_and_connector_specs(client, repository, admin_headers):
    client.post("/charge-points", json=FULL_BODY, headers=admin_headers)
    saved = repository.registered["CP002"]
    assert (saved.latitude, saved.longitude) == (21.0285, 105.8542)
    assert [(c.connector_id, c.connector_type.value, c.max_power_kw) for c in saved.connectors] == [
        (1, "CCS2", 150), (2, "Type2", 22),
    ]


def test_register_without_location_is_allowed(client, admin_headers):
    body = {"id": "CP003", "auth_key": "another-key-1"}
    assert client.post("/charge-points", json=body, headers=admin_headers).status_code == 201


def test_register_rejects_short_key(client, admin_headers):
    body = {"id": "CP003", "auth_key": "short"}
    assert client.post("/charge-points", json=body, headers=admin_headers).status_code == 422


def test_register_rejects_unknown_connector_type(client, admin_headers):
    body = {**FULL_BODY, "connectors": [{"connector_id": 1, "connector_type": "Tesla", "max_power_kw": 50}]}
    assert client.post("/charge-points", json=body, headers=admin_headers).status_code == 422


def test_device_api_requires_login(client):
    assert client.get("/charge-points").status_code == 401
    assert client.post("/charge-points", json=FULL_BODY).status_code == 401


def test_device_api_forbidden_for_normal_user(client, user_headers):
    assert client.get("/charge-points", headers=user_headers).status_code == 403
    response = client.post("/charge-points", json=FULL_BODY, headers=user_headers)
    assert response.status_code == 403
    detail = response.json()["detail"]
    assert "không có quyền quản trị" in detail and "/auth/login" in detail


def test_mark_all_offline_resets_every_charge_point(repository):
    service = DeviceService(repository)
    asyncio.run(service.mark_online("CP001"))
    asyncio.run(service.mark_all_offline())
    assert repository.connection["CP001"] is False


def test_register_service_hashes_key(repository):
    asyncio.run(DeviceService(repository).register(ChargePointRegistration("CP009", "plain-key-123")))
    assert "plain-key-123" not in repository.key_hashes["CP009"]


def test_list_returns_registered_charge_points_without_secrets(client, admin_headers):
    client.post("/charge-points", json=FULL_BODY, headers=admin_headers)
    listed = {item["id"]: item for item in client.get("/charge-points", headers=admin_headers).json()}
    assert set(listed) == {"CP001", "CP002"}
    assert set(listed["CP002"]) == {
        "id", "vendor", "model", "connection", "latitude", "longitude", "last_seen", "registered_at",
    }
    assert listed["CP002"]["connection"] == "offline" and listed["CP002"]["latitude"] == 21.0285
