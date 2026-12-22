import pytest

from app.modules.device.models import ConnectorType
from app.modules.station.geo import distance_km
from app.modules.station.models import FreePort

HOAN_KIEM = (21.0285, 105.8542)


def _port(cp: str, lat: float, lon: float, kind: ConnectorType, power: float, connector_id: int = 1) -> FreePort:
    return FreePort(cp, lat, lon, connector_id, kind, power)


def test_distance_known_values():
    assert distance_km(*HOAN_KIEM, *HOAN_KIEM) == 0
    # Hà Nội – TP.HCM khoảng 1.140 km theo đường chim bay.
    assert distance_km(21.0285, 105.8542, 10.8231, 106.6297) == pytest.approx(1140, rel=0.02)


@pytest.fixture
def ports(station_repository):
    station_repository.ports = [
        _port("NEAR_CCS", 21.0300, 105.8550, ConnectorType.CCS2, 150),
        _port("NEAR_T2", 21.0290, 105.8560, ConnectorType.TYPE2, 22),
        _port("FAR_CCS", 21.1500, 105.9500, ConnectorType.CCS2, 60),
    ]


def _search(client, headers, **params):
    query = {"latitude": HOAN_KIEM[0], "longitude": HOAN_KIEM[1], **params}
    return client.get("/stations/search", params=query, headers=headers)


def test_search_requires_login(client):
    assert client.get("/stations/search", params={"latitude": 1, "longitude": 1}).status_code == 401


def test_search_sorts_by_distance_and_applies_radius(client, user_headers, ports):
    ids = [r["charge_point_id"] for r in _search(client, user_headers, radius_km=5).json()]
    assert ids == ["NEAR_CCS", "NEAR_T2"]
    assert "FAR_CCS" not in ids
    wide = _search(client, user_headers, radius_km=50).json()
    assert [r["distance_km"] for r in wide] == sorted(r["distance_km"] for r in wide)
    assert wide[-1]["charge_point_id"] == "FAR_CCS"


def test_search_filters_by_connector_type_and_min_power(client, user_headers, ports):
    only_ccs = _search(client, user_headers, radius_km=50, connector_type="CCS2").json()
    assert {r["charge_point_id"] for r in only_ccs} == {"NEAR_CCS", "FAR_CCS"}
    fast = _search(client, user_headers, radius_km=50, min_power_kw=100).json()
    assert [r["charge_point_id"] for r in fast] == ["NEAR_CCS"]


def test_search_with_vehicle_uses_its_connector_and_limits_power(client, user_headers, ports):
    vehicle = client.post(
        "/me/vehicles", json={"connector_type": "CCS2", "max_power_kw": 50}, headers=user_headers
    ).json()
    results = _search(client, user_headers, radius_km=50, vehicle_id=vehicle["id"]).json()
    assert {r["charge_point_id"] for r in results} == {"NEAR_CCS", "FAR_CCS"}
    by_id = {r["charge_point_id"]: r for r in results}
    assert by_id["NEAR_CCS"]["charging_power_kw"] == 50
    assert by_id["FAR_CCS"]["charging_power_kw"] == 50 and by_id["FAR_CCS"]["max_power_kw"] == 60


def test_search_with_unknown_vehicle_is_404(client, user_headers, ports):
    assert _search(client, user_headers, vehicle_id=999).status_code == 404


def test_search_validates_coordinates(client, user_headers):
    assert _search(client, user_headers, latitude=200).status_code == 422


def test_search_with_another_users_vehicle_is_404(client, user_headers, other_user_headers, ports):
    vehicle = client.post(
        "/me/vehicles", json={"connector_type": "CCS2", "max_power_kw": 50}, headers=other_user_headers
    ).json()
    assert _search(client, user_headers, vehicle_id=vehicle["id"]).status_code == 404


class RecordingVehicles:
    """Chỉ ghi lại mình được hỏi gì và trả về một xe Type2 22 kW."""

    def __init__(self) -> None:
        self.asked: list[tuple[int, int]] = []

    async def get_vehicle(self, user_id: int, vehicle_id: int):
        from app.modules.vehicle.models import Vehicle

        self.asked.append((user_id, vehicle_id))
        return Vehicle(vehicle_id, user_id, ConnectorType.TYPE2, 22.0)


def test_service_looks_the_vehicle_up_only_when_one_is_given(station_repository, ports):
    import asyncio

    from app.modules.station.models import SearchQuery
    from app.modules.station.service import StationSearch

    vehicles = RecordingVehicles()
    search = StationSearch(station_repository, vehicles)

    asyncio.run(search.find_free_ports(7, SearchQuery(*HOAN_KIEM, radius_km=50)))
    assert vehicles.asked == []

    results = asyncio.run(search.find_free_ports(7, SearchQuery(*HOAN_KIEM, radius_km=50, vehicle_id=3)))
    assert vehicles.asked == [(7, 3)]
    assert [r.port.charge_point_id for r in results] == ["NEAR_T2"]
