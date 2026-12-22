"""Luồng phạt đi qua API: hủy muộn -> đơn phạt -> bị chặn đặt chỗ -> trả -> đặt lại được."""
from datetime import datetime, timedelta, UTC


def window(starts_in: timedelta, length=timedelta(hours=1)) -> dict:
    start = datetime.now(UTC) + starts_in
    return {"charge_point_id": "CP001", "connector_id": 1,
            "starts_at": start.isoformat(), "ends_at": (start + length).isoformat()}


def reserve(client, headers, starts_in: timedelta):
    return client.post("/reservations", json=window(starts_in), headers=headers)


def orders(client, headers) -> list[dict]:
    return client.get("/me/orders", headers=headers).json()


def test_cancelling_early_costs_nothing(client, user_headers):
    reservation = reserve(client, user_headers, timedelta(hours=3)).json()
    assert client.delete(f"/reservations/{reservation['id']}", headers=user_headers).status_code == 200
    assert orders(client, user_headers) == []
    assert reserve(client, user_headers, timedelta(hours=3)).status_code == 201


def test_a_late_cancel_creates_a_penalty_that_blocks_new_reservations_until_it_is_paid(
    client, user_headers, admin_headers
):
    reservation = reserve(client, user_headers, timedelta(minutes=20)).json()  # đã trong cửa sổ 30 phút
    client.delete(f"/reservations/{reservation['id']}", headers=user_headers)

    (penalty,) = orders(client, user_headers)
    assert (penalty["kind"], penalty["amount"], penalty["status"]) == ("penalty", 10_000, "pending")

    blocked = reserve(client, user_headers, timedelta(hours=3))
    assert blocked.status_code == 409 and "GET /me/orders" in blocked.json()["detail"]

    assert client.post(f"/admin/orders/{penalty['id']}/confirm", headers=admin_headers).status_code == 200
    assert reserve(client, user_headers, timedelta(hours=3)).status_code == 201


def test_the_penalty_blocks_only_the_one_who_owes(client, user_headers, other_user_headers):
    reservation = reserve(client, user_headers, timedelta(minutes=20)).json()
    client.delete(f"/reservations/{reservation['id']}", headers=user_headers)
    assert reserve(client, other_user_headers, timedelta(hours=3)).status_code == 201
    assert orders(client, other_user_headers) == []
