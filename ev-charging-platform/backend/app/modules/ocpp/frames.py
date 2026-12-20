import json
from dataclasses import dataclass

CALL = 2
CALL_RESULT = 3
CALL_ERROR = 4


class MalformedFrameError(Exception):
    """Bản tin không đúng định dạng OCPP-J."""


@dataclass(frozen=True)
class Call:
    unique_id: str
    action: str
    payload: dict


@dataclass(frozen=True)
class CallResult:
    unique_id: str
    payload: dict


@dataclass(frozen=True)
class CallError:
    unique_id: str
    code: str
    description: str


Frame = Call | CallResult | CallError


def parse_frame(raw: str) -> Frame:
    try:
        message = json.loads(raw)
        message_type, unique_id = message[0], str(message[1])
        if message_type == CALL and isinstance(message[3], dict):
            return Call(unique_id, str(message[2]), message[3])
        if message_type == CALL_RESULT and isinstance(message[2], dict):
            return CallResult(unique_id, message[2])
        if message_type == CALL_ERROR:
            return CallError(unique_id, str(message[2]), str(message[3]))
    except (ValueError, TypeError, IndexError, KeyError) as error:
        raise MalformedFrameError(raw) from error
    raise MalformedFrameError(raw)


def build_call(unique_id: str, action: str, payload: dict) -> str:
    return json.dumps([CALL, unique_id, action, payload])


def build_call_result(unique_id: str, payload: dict) -> str:
    return json.dumps([CALL_RESULT, unique_id, payload])


def build_call_error(unique_id: str, code: str, description: str = "") -> str:
    return json.dumps([CALL_ERROR, unique_id, code, description, {}])
