def test_vehicles_belong_to_their_owner(client, user_headers, other_user_headers):
    created = client.post(
        "/me/vehicles", json={"connector_type": "CCS2", "max_power_kw": 100}, headers=user_headers
    )
    assert created.status_code == 201
    assert client.get("/me/vehicles", headers=user_headers).json() == [created.json()]
    assert client.get("/me/vehicles", headers=other_user_headers).json() == []


def test_vehicle_rejects_bad_input(client, user_headers):
    for body in ({"connector_type": "Tesla", "max_power_kw": 50}, {"connector_type": "CCS2", "max_power_kw": 0}):
        assert client.post("/me/vehicles", json=body, headers=user_headers).status_code == 422


def test_vehicle_response_exposes_only_declared_fields(client, user_headers):
    vehicle = client.post("/me/vehicles", json={"connector_type": "CCS2", "max_power_kw": 50}, headers=user_headers)
    assert set(vehicle.json()) == {"id", "connector_type", "max_power_kw"}
