import logging
from datetime import datetime

import pytest
from starlette.websockets import WebSocketDisconnect

from app.modules.ocpp import handlers
from app.modules.ocpp.payload import (
    InvalidPayloadError,
    float_field,
    int_field,
    list_field,
    optional_int_field,
    str_field,
    time_field,
)
from tests.test_ocpp_endpoint import _call, _connect

TIME = "2026-12-20T10:00:00+00:00"


def test_fields_are_read_and_converted():
    data = {"s": "x", "i": "5", "f": "1.5", "t": TIME, "l": [1], "n": None}
    assert str_field(data, "s") == "x"
    assert int_field(data, "i") == 5
    assert float_field(data, "f") == 1.5
    assert time_field(data, "t") == datetime.fromisoformat(TIME)
    assert list_field(data, "l") == [1]
    assert optional_int_field(data, "n") is None and optional_int_field(data, "absent") is None


def test_defaults_are_used_only_when_the_field_is_missing():
    assert str_field({}, "reason", "Local") == "Local"
    with pytest.raises(InvalidPayloadError):
        str_field({"reason": 5}, "reason", "Local")


@pytest.mark.parametrize("read,data", [
    (lambda d: str_field(d, "a"), {}),                  # thiếu
    (lambda d: str_field(d, "a"), {"a": 5}),            # sai kiểu
    (lambda d: int_field(d, "a"), {"a": "abc"}),        # không phải số
    (lambda d: float_field(d, "a"), {"a": None}),       # null
    (lambda d: time_field(d, "a"), {"a": "hôm qua"}),   # không phải thời gian
    (lambda d: time_field(d, "a"), {"a": 123}),         # sai kiểu
    (lambda d: list_field(d, "a"), {"a": "không phải list"}),
    (lambda d: str_field(d, "a"), [1, 2]),              # dữ liệu không phải đối tượng
    (lambda d: optional_int_field(d, "a"), {"a": "x"}),
])
def test_bad_fields_raise_invalid_payload_error(read, data):
    with pytest.raises(InvalidPayloadError):
        read(data)


@pytest.mark.parametrize("action,payload", [
    ("StartTransaction", {"connectorId": "abc", "idTag": "T", "meterStart": 0, "timestamp": TIME}),
    ("StartTransaction", {"connectorId": 1, "idTag": "T", "meterStart": 0, "timestamp": "hôm qua"}),
    ("StatusNotification", {"connectorId": 1, "status": 5, "errorCode": "NoError"}),
    ("MeterValues", {"connectorId": 1, "meterValue": "không phải list"}),
    ("MeterValues", {"connectorId": 1, "meterValue": [{"timestamp": TIME, "sampledValue": [{"value": "x"}]}]}),
    ("MeterValues", {"connectorId": 1, "meterValue": [5]}),
])
def test_malformed_payloads_get_formation_violation_and_connection_stays_open(client, action, payload):
    with _connect(client) as ws:
        reply = _call(ws, action, payload)
        assert reply[0] == 4 and reply[2] == "FormationViolation"
        assert _call(ws, "Heartbeat", {})[0] == 3


def test_unexpected_error_is_reported_as_internal_error_and_logged(client, monkeypatch, caplog):
    async def buggy(services, charge_point_id, payload):
        raise KeyError("lỗi lập trình bên trong")  # trước đây bị báo nhầm là FormationViolation

    monkeypatch.setitem(handlers.HANDLERS, "Heartbeat", buggy)
    with caplog.at_level(logging.ERROR), _connect(client) as ws:
        reply = _call(ws, "Heartbeat", {})
        assert reply[0] == 4 and reply[2] == "InternalError"
        monkeypatch.undo()
        assert _call(ws, "Heartbeat", {})[0] == 3  # kết nối vẫn sống
    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert errors and errors[0].exc_info is not None and "'CP001'" in errors[0].getMessage()


def test_events_are_logged(client, caplog):
    with caplog.at_level(logging.INFO):
        with _connect(client) as ws:
            _call(ws, "DataTransfer", {})
        with pytest.raises(WebSocketDisconnect), _connect(client, key="wrong-key"):
            pass
    text = caplog.text
    assert "'CP001' đã kết nối" in text and "'CP001' đã ngắt kết nối" in text
    assert "chưa hỗ trợ" in text and "xác thực thất bại" in text
