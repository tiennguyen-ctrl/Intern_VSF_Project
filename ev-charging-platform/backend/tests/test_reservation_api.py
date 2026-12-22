from datetime import datetime, timedelta, UTC

import pytest

from app.dependencies import get_reservation_service
from app.main import app
from app.modules.device.errors import ChargePointNotFoundError
from app.modules.reservation.service import ReservationService
from tests.fakes import InMemoryReservationRepository, InMemorySlotLock
from tests.policy import POLICY

START = datetime.now(UTC) + timedelta(hours=2)
END = START + timedelta(hours=1)


def body(charge_point="CP001", connector=1, start=START, end=END) -> dict:
    return {
        "charge_point_id": charge_point,
        "connector_id": connector,
        "starts_at": start.isoformat(),
        "ends_at": end.isoformat(),
    }


def test_create_reservation_returns_201_with_held_status(client, user_headers):
    response = client.post("/reservations", json=body(), headers=user_headers)
    assert response.status_code == 201
    created = response.json()
    assert (created["charge_point_id"], created["connector_id"], created["status"]) == ("CP001", 1, "held")
    assert "user_id" not in created


@pytest.mark.parametrize("method,url", [
    ("post", "/reservations"),
    ("delete", "/reservations/1"),
    ("get", "/me/reservations"),
])
def test_endpoints_ask_the_user_to_log_in(client, method, url):
    response = getattr(client, method)(url, **({"json": body()} if method == "post" else {}))
    assert response.status_code == 401
    assert "đăng nhập" in response.json()["detail"]
    assert "/auth/login" in response.json()["detail"]


def test_invalid_token_asks_the_user_to_log_in_again(client):
    response = client.get("/me/reservations", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401
    assert "đăng nhập lại" in response.json()["detail"]


def test_overlapping_slot_returns_409_and_suggests_another_slot(client, user_headers):
    client.post("/reservations", json=body(), headers=user_headers)
    response = client.post("/reservations", json=body(), headers=user_headers)
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert "đã có người giữ chỗ" in detail and "chọn khung giờ khác" in detail


@pytest.mark.parametrize("override,hint", [
    ({"start": datetime(2026, 12, 20, 8, tzinfo=UTC), "end": datetime(2026, 12, 20, 9, tzinfo=UTC)}, "từ bây giờ"),
    ({"end": START - timedelta(minutes=30)}, "muộn hơn"),
    ({"end": START + timedelta(hours=5)}, "ngắn hơn"),
])
def test_invalid_time_window_returns_422_with_how_to_fix(client, user_headers, override, hint):
    response = client.post("/reservations", json=body(**override), headers=user_headers)
    assert response.status_code == 422
    assert hint in response.json()["detail"]


def test_time_without_timezone_returns_422_and_shows_an_example(client, user_headers):
    naive = {**body(), "starts_at": "2030-01-01T10:00:00", "ends_at": "2030-01-01T11:00:00"}
    response = client.post("/reservations", json=naive, headers=user_headers)
    assert response.status_code == 422
    assert "múi giờ" in response.json()["detail"] and "+07:00" in response.json()["detail"]


def test_missing_connector_returns_422(client, user_headers):
    response = client.post("/reservations", json=body(connector=0), headers=user_headers)
    assert response.status_code == 422


def test_unknown_charge_point_returns_404_and_points_to_search(client, user_headers):
    class UnknownChargePoint(InMemoryReservationRepository):
        async def add(self, reservation):
            raise ChargePointNotFoundError(reservation.charge_point_id)

    app.dependency_overrides[get_reservation_service] = lambda: ReservationService(
        UnknownChargePoint(), InMemorySlotLock(), POLICY
    )
    response = client.post("/reservations", json=body(charge_point="NOPE"), headers=user_headers)
    assert response.status_code == 404
    assert "/stations/search" in response.json()["detail"]


def test_unpaid_penalty_returns_409_and_points_to_the_orders(client, user_headers):
    class Owes:
        async def has_unpaid_penalty(self, user_id: int) -> bool:
            return True

    app.dependency_overrides[get_reservation_service] = lambda: ReservationService(
        InMemoryReservationRepository(), InMemorySlotLock(), POLICY, debts=Owes()
    )
    response = client.post("/reservations", json=body(), headers=user_headers)
    assert response.status_code == 409
    assert "GET /me/orders" in response.json()["detail"]


def test_cancel_returns_the_cancelled_reservation(client, user_headers):
    reservation_id = client.post("/reservations", json=body(), headers=user_headers).json()["id"]
    response = client.delete(f"/reservations/{reservation_id}", headers=user_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_cancel_twice_returns_409_and_suggests_booking_again(client, user_headers):
    reservation_id = client.post("/reservations", json=body(), headers=user_headers).json()["id"]
    client.delete(f"/reservations/{reservation_id}", headers=user_headers)
    response = client.delete(f"/reservations/{reservation_id}", headers=user_headers)
    assert response.status_code == 409
    assert "đặt một giữ chỗ mới" in response.json()["detail"]


def test_cancel_unknown_reservation_returns_404_and_points_to_the_list(client, user_headers):
    response = client.delete("/reservations/999", headers=user_headers)
    assert response.status_code == 404
    assert "/me/reservations" in response.json()["detail"]


def test_cannot_cancel_someone_elses_reservation(client, user_headers, other_user_headers):
    reservation_id = client.post("/reservations", json=body(), headers=user_headers).json()["id"]
    response = client.delete(f"/reservations/{reservation_id}", headers=other_user_headers)
    assert response.status_code == 404
    mine = client.get("/me/reservations", headers=user_headers).json()
    assert [r["status"] for r in mine] == ["held"]


def test_slot_is_free_again_after_cancel(client, user_headers, other_user_headers):
    reservation_id = client.post("/reservations", json=body(), headers=user_headers).json()["id"]
    client.delete(f"/reservations/{reservation_id}", headers=user_headers)
    response = client.post("/reservations", json=body(), headers=other_user_headers)
    assert response.status_code == 201


def test_list_shows_only_my_reservations_newest_first(client, user_headers, other_user_headers):
    later = START + timedelta(hours=3)
    first = client.post("/reservations", json=body(), headers=user_headers).json()["id"]
    second = client.post("/reservations", json=body(start=later, end=later + timedelta(hours=1)),
                         headers=user_headers).json()["id"]
    client.post("/reservations", json=body(connector=2), headers=other_user_headers)
    listed = client.get("/me/reservations", headers=user_headers).json()
    assert [r["id"] for r in listed] == [second, first]


def test_booking_too_far_ahead_returns_422_and_asks_for_a_nearer_time(client, user_headers):
    far = datetime.now(UTC) + timedelta(days=30)
    response = client.post("/reservations", json=body(start=far, end=far + timedelta(hours=1)), headers=user_headers)
    assert response.status_code == 422
    assert "tối đa 7 ngày" in response.json()["detail"] and "gần hơn" in response.json()["detail"]


def test_too_many_active_reservations_returns_409_and_says_how_to_free_one(client, user_headers):
    for connector in range(1, POLICY.max_active + 1):
        client.post("/reservations", json=body(connector=connector), headers=user_headers)
    response = client.post("/reservations", json=body(connector=99), headers=user_headers)
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert f"tối đa {POLICY.max_active} chỗ" in detail and "DELETE /reservations/{id}" in detail
    assert len(client.get("/me/reservations", headers=user_headers).json()) == POLICY.max_active


def test_missing_field_returns_422_naming_the_field_in_vietnamese(client, user_headers):
    response = client.post("/reservations", json={"charge_point_id": "CP001"}, headers=user_headers)
    assert response.status_code == 422
    result = response.json()
    assert "chưa hợp lệ" in result["detail"]
    fields = {error["field"]: error["message"] for error in result["errors"]}
    assert set(fields) == {"connector_id", "starts_at", "ends_at"}
    assert all("Thiếu trường bắt buộc" in message for message in fields.values())
