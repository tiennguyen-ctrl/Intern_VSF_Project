"""Luồng tiền sạc đi qua cổng OCPP và API: trụ báo dừng -> đơn phí sạc -> trả bằng ngân hàng giả -> đã trả."""
from datetime import datetime, timedelta, UTC

from tests.test_ocpp_endpoint import _call, _connect

TIME = "2026-12-22T10:00:00Z"
WEBHOOK = {"X-Webhook-Secret": "test-webhook-secret-0123456789"}


def charge_over_ocpp(client, id_tag: str, meter_stop: int = 12_100) -> None:
    with _connect(client) as ws:
        start = {"connectorId": 1, "idTag": id_tag, "meterStart": 100, "timestamp": TIME}
        transaction_id = _call(ws, "StartTransaction", start)[2]["transactionId"]
        stop = {"transactionId": transaction_id, "meterStop": meter_stop, "timestamp": TIME}
        assert _call(ws, "StopTransaction", stop)[2]["idTagInfo"]["status"] == "Accepted"


def orders(client, headers) -> list[dict]:
    return client.get("/me/orders", headers=headers).json()


def test_a_session_that_stops_over_ocpp_becomes_an_order_the_user_can_pay(client, user_headers):
    id_tag = client.get("/me", headers=user_headers).json()["id_tag"]
    charge_over_ocpp(client, id_tag)  # 12.000 Wh = 12 kWh
    (order,) = orders(client, user_headers)
    assert (order["kind"], order["amount"], order["status"]) == ("charge", 42_000, "pending")

    paid = client.post("/payments/webhook", json={"reference": order["reference"], "amount": 42_000}, headers=WEBHOOK)
    assert paid.status_code == 200
    assert orders(client, user_headers)[0]["status"] == "paid"


def test_a_guest_session_over_ocpp_creates_no_order(client, user_headers):
    charge_over_ocpp(client, "TAG1")
    assert orders(client, user_headers) == []


def test_a_charge_left_unpaid_does_not_block_new_reservations(client, user_headers):
    id_tag = client.get("/me", headers=user_headers).json()["id_tag"]
    charge_over_ocpp(client, id_tag)
    start = datetime.now(UTC) + timedelta(hours=3)
    body = {"charge_point_id": "CP001", "connector_id": 1,
            "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat()}
    assert client.post("/reservations", json=body, headers=user_headers).status_code == 201
