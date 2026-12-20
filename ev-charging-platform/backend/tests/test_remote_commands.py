import asyncio
import json

import pytest

from app.dependencies import get_remote_commands
from app.main import app
from app.modules.ocpp.connections import (
    ChargePointNotConnectedError,
    CommandRejectedError,
    CommandTimeoutError,
    ConnectionRegistry,
    OcppConnection,
)
from app.modules.ocpp.remote import RemoteCommands


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[list] = []

    async def send_text(self, text: str) -> None:
        self.sent.append(json.loads(text))


class StubConnection:
    def __init__(self, result=None, error: Exception | None = None) -> None:
        self.result, self.error, self.calls = result, error, []

    async def call(self, action, payload, timeout):
        self.calls.append((action, payload))
        if self.error:
            raise self.error
        return self.result


def _commands(connection) -> RemoteCommands:
    registry = ConnectionRegistry()
    registry.register("CP001", connection)
    return RemoteCommands(registry, timeout_seconds=1)


def test_connection_call_returns_result_sent_by_charge_point():
    async def scenario():
        websocket = FakeWebSocket()
        connection = OcppConnection(websocket)
        task = asyncio.create_task(connection.call("RemoteStopTransaction", {"transactionId": 7}, timeout=1))
        await asyncio.sleep(0)
        message_type, unique_id, action, payload = websocket.sent[0]
        assert (message_type, action, payload) == (2, "RemoteStopTransaction", {"transactionId": 7})
        connection.resolve(unique_id, {"status": "Accepted"})
        return await task

    assert asyncio.run(scenario()) == {"status": "Accepted"}


def test_connection_call_times_out_without_reply():
    async def scenario():
        await OcppConnection(FakeWebSocket()).call("RemoteStartTransaction", {}, timeout=0.01)

    with pytest.raises(CommandTimeoutError):
        asyncio.run(scenario())


def test_connection_call_raises_when_charge_point_replies_with_error():
    async def scenario():
        websocket = FakeWebSocket()
        connection = OcppConnection(websocket)
        task = asyncio.create_task(connection.call("RemoteStartTransaction", {}, timeout=1))
        await asyncio.sleep(0)
        connection.reject(websocket.sent[0][1], "NotSupported", "x")
        await task

    with pytest.raises(CommandRejectedError):
        asyncio.run(scenario())


def test_pending_call_fails_when_connection_closes():
    async def scenario():
        connection = OcppConnection(FakeWebSocket())
        task = asyncio.create_task(connection.call("RemoteStartTransaction", {}, timeout=1))
        await asyncio.sleep(0)
        connection.close()
        await task

    with pytest.raises(ChargePointNotConnectedError):
        asyncio.run(scenario())


def test_registry_raises_for_unknown_charge_point_and_ignores_stale_unregister():
    registry = ConnectionRegistry()
    old, new = object(), object()
    registry.register("CP001", old)
    registry.register("CP001", new)
    assert registry.unregister("CP001", old) is False
    assert registry.get("CP001") is new
    assert registry.unregister("CP001", new) is True
    with pytest.raises(ChargePointNotConnectedError):
        registry.get("CP404")


def test_remote_start_sends_command_and_returns_status():
    stub = StubConnection({"status": "Accepted"})
    status = asyncio.run(_commands(stub).start("CP001", "TAG1", 2))
    assert status == "Accepted"
    assert stub.calls == [("RemoteStartTransaction", {"idTag": "TAG1", "connectorId": 2})]


def test_remote_stop_sends_transaction_id():
    stub = StubConnection({"status": "Rejected"})
    assert asyncio.run(_commands(stub).stop("CP001", 5)) == "Rejected"
    assert stub.calls == [("RemoteStopTransaction", {"transactionId": 5})]


@pytest.fixture
def api(client, admin_headers):
    def use(connection):
        app.dependency_overrides[get_remote_commands] = lambda: _commands(connection)
        client.headers.update(admin_headers)
        return client
    return use


def test_remote_start_endpoint(api):
    response = api(StubConnection({"status": "Accepted"})).post(
        "/charge-points/CP001/remote-start", json={"id_tag": "TAG1"}
    )
    assert response.status_code == 200 and response.json() == {"status": "Accepted"}


def test_remote_stop_endpoint(api):
    response = api(StubConnection({"status": "Accepted"})).post(
        "/charge-points/CP001/remote-stop", json={"transaction_id": 1}
    )
    assert response.status_code == 200


@pytest.mark.parametrize("error,code", [
    (ChargePointNotConnectedError("CP001"), 409),
    (CommandTimeoutError("x"), 504),
    (CommandRejectedError("NotSupported", "x"), 502),
])
def test_remote_endpoint_maps_errors_to_http_status(api, error, code):
    response = api(StubConnection(error=error)).post("/charge-points/CP001/remote-start", json={"id_tag": "T"})
    assert response.status_code == code


def test_remote_start_requires_id_tag(api):
    assert api(StubConnection()).post("/charge-points/CP001/remote-start", json={}).status_code == 422


def test_remote_command_fails_when_charge_point_reply_has_no_status():
    with pytest.raises(CommandRejectedError):
        asyncio.run(_commands(StubConnection({})).stop("CP001", 1))


def test_remote_endpoints_reject_anonymous_and_normal_user(api, user_headers):
    client = api(StubConnection({"status": "Accepted"}))
    client.headers.pop("Authorization", None)
    url, body = "/charge-points/CP001/remote-start", {"id_tag": "TAG1"}
    assert client.post(url, json=body).status_code == 401
    assert client.post(url, json=body, headers=user_headers).status_code == 403
