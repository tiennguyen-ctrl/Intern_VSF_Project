import asyncio
import json

import pytest

from charge_point import ChargePoint
from ocpp_link import CALL, CALL_ERROR, CALL_RESULT, ServerRejectedError

GUARD_SECONDS = 1.0  # chặn test treo: quá hạn này coi như call() bị treo


class ScriptedWebSocket:
    """Server giả: mỗi lần trụ gửi CALL thì chạy `respond(unique_id)` để quyết định trả lời gì."""

    def __init__(self, respond) -> None:
        self._respond = respond
        self.inbox: asyncio.Queue = asyncio.Queue()
        self.sent: list = []

    async def send(self, raw: str) -> None:
        message = json.loads(raw)
        self.sent.append(message)
        if message[0] == CALL:
            for reply in self._respond(message[1]):
                await self.inbox.put(None if reply is None else json.dumps(reply))

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        item = await self.inbox.get()
        if item is None:  # tín hiệu đóng kết nối
            raise StopAsyncIteration
        return item


async def with_reader(respond, action):
    ws = ScriptedWebSocket(respond)
    charge_point = ChargePoint(ws, "CPX")
    reader = asyncio.create_task(charge_point.read_loop())
    try:
        return await asyncio.wait_for(action(charge_point), GUARD_SECONDS)
    finally:
        reader.cancel()


def heartbeat(charge_point):
    return charge_point.call("Heartbeat", {})


def test_call_result_is_returned():
    result = asyncio.run(with_reader(lambda uid: [[CALL_RESULT, uid, {"ok": 1}]], heartbeat))
    assert result == {"ok": 1}


def test_call_error_raises_instead_of_hanging():
    respond = lambda uid: [[CALL_ERROR, uid, "FormationViolation", "sai định dạng", {}]]  # noqa: E731
    with pytest.raises(ServerRejectedError) as raised:
        asyncio.run(with_reader(respond, heartbeat))
    assert raised.value.code == "FormationViolation"


def test_reply_with_unknown_id_is_ignored_and_does_not_kill_the_reader():
    respond = lambda uid: [[CALL_RESULT, "ma-la", {}], [CALL_RESULT, uid, {"ok": 2}]]  # noqa: E731
    assert asyncio.run(with_reader(respond, heartbeat)) == {"ok": 2}


def test_connection_closing_fails_waiting_calls():
    with pytest.raises(ConnectionError):
        asyncio.run(with_reader(lambda uid: [None], heartbeat))


def test_failed_background_task_is_reported(capsys):
    async def scenario():
        charge_point = ChargePoint(ScriptedWebSocket(lambda uid: []), "CPX")

        async def broken():
            raise RuntimeError("hỏng giữa chừng")

        charge_point._spawn(broken())
        await asyncio.sleep(0.05)

    asyncio.run(scenario())
    assert "hỏng giữa chừng" in capsys.readouterr().out


def test_traffic_goes_to_the_injected_log_instead_of_stdout(capsys):
    lines: list[str] = []

    async def scenario():
        ws = ScriptedWebSocket(lambda uid: [[CALL_RESULT, uid, {"ok": 1}]])
        charge_point = ChargePoint(ws, "CPX", log=lines.append)
        reader = asyncio.create_task(charge_point.read_loop())
        try:
            await asyncio.wait_for(charge_point.call("Heartbeat", {}), GUARD_SECONDS)
        finally:
            reader.cancel()

    asyncio.run(scenario())
    assert lines == ["[CPX] Heartbeat -> {'ok': 1}"]
    assert capsys.readouterr().out == ""
