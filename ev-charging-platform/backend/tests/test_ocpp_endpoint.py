import base64
import json

import pytest
from starlette.websockets import WebSocketDisconnect


def _auth(charge_point_id="CP001", key="secret-key-1"):
    token = base64.b64encode(f"{charge_point_id}:{key}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _connect(client, charge_point_id="CP001", key="secret-key-1"):
    return client.websocket_connect(
        f"/ocpp/{charge_point_id}", headers=_auth(charge_point_id, key), subprotocols=["ocpp1.6"]
    )


def _call(ws, action, payload):
    ws.send_text(json.dumps([2, "id-1", action, payload]))
    return json.loads(ws.receive_text())


def test_boot_notification_is_accepted_and_saved(client, repository):
    with _connect(client) as ws:
        reply = _call(ws, "BootNotification", {"chargePointVendor": "V", "chargePointModel": "M"})
    assert reply[0] == 3 and reply[2]["status"] == "Accepted"
    assert repository.boot_info["CP001"] == ("V", "M")


def test_boot_notification_tells_the_charge_point_the_configured_heartbeat_interval(client):
    from tests.conftest import HEARTBEAT_INTERVAL

    with _connect(client) as ws:
        reply = _call(ws, "BootNotification", {"chargePointVendor": "V", "chargePointModel": "M"})
    assert reply[2]["interval"] == HEARTBEAT_INTERVAL


def test_heartbeat_returns_current_time(client):
    with _connect(client) as ws:
        reply = _call(ws, "Heartbeat", {})
    assert "currentTime" in reply[2]


def test_status_notification_is_saved(client, repository):
    with _connect(client) as ws:
        reply = _call(ws, "StatusNotification", {"connectorId": 1, "status": "Available", "errorCode": "NoError"})
    assert reply[2] == {}
    assert repository.connectors[("CP001", 1)] == ("Available", "NoError")


def test_charge_point_is_online_while_connected_and_offline_after(client, repository):
    with _connect(client) as ws:
        _call(ws, "Heartbeat", {})  # có trả lời nghĩa là server đã xử lý xong việc đánh dấu online
        assert repository.connection["CP001"] is True
    assert repository.connection["CP001"] is False


def test_unknown_action_returns_not_implemented(client):
    with _connect(client) as ws:
        reply = _call(ws, "DataTransfer", {})
    assert reply[0] == 4 and reply[2] == "NotImplemented"


def test_missing_field_returns_formation_violation(client):
    with _connect(client) as ws:
        reply = _call(ws, "BootNotification", {})
    assert reply[0] == 4 and reply[2] == "FormationViolation"


@pytest.mark.parametrize("charge_point_id,key", [("CP001", "wrong-key"), ("UNKNOWN", "secret-key-1")])
def test_connection_is_rejected_with_bad_credentials(client, charge_point_id, key):
    with pytest.raises(WebSocketDisconnect), _connect(client, charge_point_id, key):
        pass


def test_connection_is_rejected_without_credentials(client):
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ocpp/CP001"):
        pass


def test_reconnected_charge_point_stays_online_when_old_connection_closes(client, repository):
    old, new = _connect(client), _connect(client)
    old_ws, new_ws = old.__enter__(), new.__enter__()
    _call(old_ws, "Heartbeat", {})
    _call(new_ws, "Heartbeat", {})
    old.__exit__(None, None, None)
    assert repository.connection["CP001"] is True
    new.__exit__(None, None, None)
    assert repository.connection["CP001"] is False
