import asyncio
import json
import logging

import pytest

from app.modules.ocpp.connections import ChargePointSession, CommandRejectedError, OcppConnection
from app.modules.ocpp.dispatcher import handle_frame
from app.modules.ocpp.frames import CALL_ERROR, CALL_RESULT


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list = []

    async def send_text(self, text: str) -> None:
        self.sent.append(json.loads(text))


def make_session() -> tuple[ChargePointSession, FakeWebSocket]:
    websocket = FakeWebSocket()
    return ChargePointSession("CP001", websocket, OcppConnection(websocket)), websocket


async def command_in_flight(session, websocket) -> tuple[asyncio.Task, str]:
    """Gửi một lệnh xuống trụ và trả về (tác vụ đang chờ trả lời, mã bản tin)."""
    task = asyncio.create_task(session.connection.call("RemoteStartTransaction", {"idTag": "T"}, timeout=2.0))
    while not websocket.sent:
        await asyncio.sleep(0)
    return task, websocket.sent[0][1]


def test_malformed_frame_gets_a_formation_violation_and_is_logged(caplog):
    session, websocket = make_session()
    with caplog.at_level(logging.WARNING, logger="app.modules.ocpp.dispatcher"):
        asyncio.run(handle_frame(None, session, "đây không phải JSON"))
    assert websocket.sent == [[CALL_ERROR, "", "FormationViolation", "Bản tin không hợp lệ", {}]]
    assert any("CP001" in r.getMessage() for r in caplog.records)


def test_call_result_from_the_charge_point_completes_the_waiting_command():
    session, websocket = make_session()

    async def scenario():
        task, unique_id = await command_in_flight(session, websocket)
        await handle_frame(None, session, json.dumps([CALL_RESULT, unique_id, {"status": "Accepted"}]))
        return await task

    assert asyncio.run(scenario()) == {"status": "Accepted"}


def test_call_error_from_the_charge_point_rejects_the_waiting_command():
    session, websocket = make_session()

    async def scenario():
        task, unique_id = await command_in_flight(session, websocket)
        await handle_frame(None, session, json.dumps([CALL_ERROR, unique_id, "NotSupported", "không hỗ trợ", {}]))
        return await task

    with pytest.raises(CommandRejectedError) as raised:
        asyncio.run(scenario())
    assert raised.value.code == "NotSupported"


@pytest.mark.parametrize("frame", [
    [CALL_RESULT, "ma-la", {}],
    [CALL_ERROR, "ma-la", "InternalError", "x", {}],
])
def test_reply_to_a_command_nobody_is_waiting_for_is_ignored(frame):
    session, websocket = make_session()
    asyncio.run(handle_frame(None, session, json.dumps(frame)))
    assert websocket.sent == []
