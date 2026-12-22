import asyncio
import json
from contextlib import asynccontextmanager

import pytest

from charge_point import ChargePoint
from errors import StartRefusedError
from ocpp_link import CALL, CALL_ERROR, CALL_RESULT
from scenarios import ScenarioConfig, reserved
from tests.test_charge_point import ScriptedWebSocket


def server_replies(transaction_id: int = 7):
    """Server giả: StartTransaction nhận transactionId, mọi lệnh khác trả rỗng."""
    def respond(unique_id):
        return [[CALL_RESULT, unique_id, {"transactionId": transaction_id, "idTagInfo": {"status": "Accepted"}}]]
    return respond


def sent_calls(ws: ScriptedWebSocket) -> list[tuple[str, dict]]:
    return [(m[2], m[3]) for m in ws.sent if m[0] == CALL]


async def run_with_reader(ws, action):
    charge_point = ChargePoint(ws, "CPX")
    reader = asyncio.create_task(charge_point.read_loop())
    try:
        return await asyncio.wait_for(action(charge_point), 1.0)
    finally:
        reader.cancel()


def test_start_then_stop_uses_the_transaction_and_last_meter():
    ws = ScriptedWebSocket(server_replies(42))

    async def action(charge_point):
        await charge_point.start_transaction("TAG1")
        await charge_point.send_meter(1500)
        assert (charge_point.transaction_id, charge_point.meter_wh) == (42, 1500)
        await charge_point.stop_transaction("Local")
        assert charge_point.transaction_id is None

    asyncio.run(run_with_reader(ws, action))
    stop = dict(sent_calls(ws))["StopTransaction"]
    assert (stop["transactionId"], stop["meterStop"], stop["reason"]) == (42, 1500, "Local")


def test_stop_can_report_an_explicit_final_meter():
    ws = ScriptedWebSocket(server_replies(42))

    async def action(charge_point):
        await charge_point.start_transaction("TAG1")
        await charge_point.stop_transaction("Local", meter_stop=9000)

    asyncio.run(run_with_reader(ws, action))
    assert dict(sent_calls(ws))["StopTransaction"]["meterStop"] == 9000


def test_resume_restores_an_unfinished_transaction_after_reconnecting():
    ws = ScriptedWebSocket(server_replies())

    async def action(charge_point):
        charge_point.resume(55, 3200)
        await charge_point.stop_transaction("PowerLoss")

    asyncio.run(run_with_reader(ws, action))
    stop = dict(sent_calls(ws))["StopTransaction"]
    assert (stop["transactionId"], stop["meterStop"], stop["reason"]) == (55, 3200, "PowerLoss")


def command(ws, unique_id, action, payload):
    ws.inbox.put_nowait(json.dumps([CALL, unique_id, action, payload]))


def test_remote_start_is_accepted_and_then_starts_a_transaction():
    ws = ScriptedWebSocket(server_replies(9))

    async def action(charge_point):
        command(ws, "c1", "RemoteStartTransaction", {"idTag": "APP1"})
        await asyncio.sleep(0.05)
        assert charge_point.transaction_id == 9

    asyncio.run(run_with_reader(ws, action))
    assert [CALL_RESULT, "c1", {"status": "Accepted"}] in ws.sent
    assert "StartTransaction" in dict(sent_calls(ws))


def test_remote_stop_for_the_wrong_transaction_is_rejected():
    ws = ScriptedWebSocket(server_replies(9))

    async def action(charge_point):
        await charge_point.start_transaction("TAG1")
        command(ws, "c2", "RemoteStopTransaction", {"transactionId": 123})
        await asyncio.sleep(0.05)
        assert charge_point.transaction_id == 9

    asyncio.run(run_with_reader(ws, action))
    assert [CALL_RESULT, "c2", {"status": "Rejected"}] in ws.sent


def test_unknown_server_command_gets_not_implemented():
    ws = ScriptedWebSocket(server_replies())

    async def action(_charge_point):
        command(ws, "c3", "Reset", {})
        await asyncio.sleep(0.05)

    asyncio.run(run_with_reader(ws, action))
    assert [CALL_ERROR, "c3", "NotImplemented", "Reset", {}] in ws.sent


class BlockingWebSocket(ScriptedWebSocket):
    """Trả Blocked cho StartTransaction của `blocked_tag`, Accepted cho phần còn lại."""

    def __init__(self, blocked_tag: str) -> None:
        super().__init__(lambda unique_id: [])
        self._blocked_tag = blocked_tag

    async def send(self, raw: str) -> None:
        message = json.loads(raw)
        self.sent.append(message)
        self.inbox.put_nowait(json.dumps([CALL_RESULT, message[1], self._reply_to(message[2], message[3])]))

    def _reply_to(self, action: str, payload: dict) -> dict:
        if action != "StartTransaction":
            return {"interval": 0}
        blocked = payload["idTag"] == self._blocked_tag
        return {"transactionId": 0 if blocked else 5, "idTagInfo": {"status": "Blocked" if blocked else "Accepted"}}


def test_start_refused_by_server_raises_and_keeps_no_transaction():
    ws = BlockingWebSocket("TAG1")

    async def action(charge_point):
        with pytest.raises(StartRefusedError) as refusal:
            await charge_point.start_transaction("TAG1")
        assert refusal.value.status == "Blocked"
        assert charge_point.transaction_id is None

    asyncio.run(run_with_reader(ws, action))


def test_reserved_scenario_is_blocked_as_guest_then_charges_as_holder():
    ws = BlockingWebSocket("TAG1")
    charge_point = ChargePoint(ws, "CPX")

    @asynccontextmanager
    async def connect():
        reader = asyncio.create_task(charge_point.read_loop())
        try:
            yield charge_point
        finally:
            reader.cancel()

    config = ScenarioConfig(heartbeats=0, reconnect_delay=0, holder_tag="U7")
    asyncio.run(asyncio.wait_for(reserved(connect, config), 2.0))
    starts = [payload["idTag"] for action, payload in sent_calls(ws) if action == "StartTransaction"]
    assert starts == ["TAG1", "U7"]
    assert "StopTransaction" in dict(sent_calls(ws))
