def test_register_charge_point_then_reject_duplicate(client):
    created = client.post("/charge-points", json={"id": "CP002", "auth_key": "another-key-1"})
    assert created.status_code == 201
    duplicate = client.post("/charge-points", json={"id": "CP002", "auth_key": "another-key-1"})
    assert duplicate.status_code == 409


def test_register_rejects_short_key(client):
    assert client.post("/charge-points", json={"id": "CP003", "auth_key": "short"}).status_code == 422


def test_mark_all_offline_resets_every_charge_point(repository):
    import asyncio

    from app.modules.device.service import DeviceService

    service = DeviceService(repository)
    asyncio.run(service.mark_online("CP001"))
    asyncio.run(service.mark_all_offline())
    assert repository.connection["CP001"] is False
