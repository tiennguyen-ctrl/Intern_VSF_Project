import base64
import json

TIME = "2026-12-20T10:00:00Z"


def _connect(client):
    token = base64.b64encode(b"CP001:secret-key-1").decode()
    return client.websocket_connect(
        "/ocpp/CP001", headers={"Authorization": f"Basic {token}"}, subprotocols=["ocpp1.6"]
    )


def _call(ws, action, payload):
    ws.send_text(json.dumps([2, "id-1", action, payload]))
    return json.loads(ws.receive_text())


def _start(ws, meter_start=100):
    payload = {"connectorId": 1, "idTag": "TAG1", "meterStart": meter_start, "timestamp": TIME}
    return _call(ws, "StartTransaction", payload)


def test_start_transaction_returns_transaction_id_and_saves_session(client, session_repository):
    with _connect(client) as ws:
        reply = _start(ws)
    assert reply[0] == 3
    assert reply[2]["transactionId"] == 1
    assert reply[2]["idTagInfo"]["status"] == "Accepted"
    assert session_repository.sessions[1]["meter_start"] == 100


def test_stop_transaction_saves_meter_stop_and_reason(client, session_repository):
    with _connect(client) as ws:
        _start(ws)
        stop = {"transactionId": 1, "meterStop": 1500, "timestamp": TIME, "reason": "EVDisconnected"}
        reply = _call(ws, "StopTransaction", stop)
    assert reply[2]["idTagInfo"]["status"] == "Accepted"
    assert session_repository.sessions[1]["meter_stop"] == 1500
    assert session_repository.sessions[1]["reason"] == "EVDisconnected"


def test_repeated_stop_keeps_first_values(client, session_repository):
    with _connect(client) as ws:
        _start(ws)
        _call(ws, "StopTransaction", {"transactionId": 1, "meterStop": 1500, "timestamp": TIME})
        _call(ws, "StopTransaction", {"transactionId": 1, "meterStop": 9999, "timestamp": TIME})
    assert session_repository.sessions[1]["meter_stop"] == 1500


def test_stop_unknown_transaction_returns_error(client):
    with _connect(client) as ws:
        reply = _call(ws, "StopTransaction", {"transactionId": 42, "meterStop": 1, "timestamp": TIME})
    assert reply[0] == 4 and reply[2] == "PropertyConstraintViolation"


def test_meter_values_are_saved_with_defaults(client, session_repository):
    payload = {
        "connectorId": 1,
        "transactionId": 1,
        "meterValue": [{"timestamp": TIME, "sampledValue": [
            {"value": "1200"},
            {"value": "7.4", "measurand": "Power.Active.Import", "unit": "kW"},
        ]}],
    }
    with _connect(client) as ws:
        reply = _call(ws, "MeterValues", payload)
    assert reply[2] == {}
    samples = [sample for *_, sample in session_repository.samples]
    assert (samples[0].measurand, samples[0].value, samples[0].unit) == ("Energy.Active.Import.Register", 1200.0, "Wh")
    assert (samples[1].measurand, samples[1].value, samples[1].unit) == ("Power.Active.Import", 7.4, "kW")


def test_meter_values_without_transaction_id_is_accepted(client, session_repository):
    payload = {"connectorId": 1, "meterValue": [{"timestamp": TIME, "sampledValue": [{"value": "5"}]}]}
    with _connect(client) as ws:
        _call(ws, "MeterValues", payload)
    assert session_repository.samples[0][2] is None


def test_invalid_values_return_formation_violation(client):
    with _connect(client) as ws:
        reply = _call(ws, "StartTransaction", {"connectorId": 1, "idTag": "T", "meterStart": "abc", "timestamp": TIME})
    assert reply[0] == 4 and reply[2] == "FormationViolation"
