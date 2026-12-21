import json

import pytest

from app.modules.ocpp.frames import (
    Call,
    CallError,
    CallResult,
    MalformedFrameError,
    build_call,
    build_call_error,
    build_call_result,
    parse_frame,
)


def test_parse_call_result_and_error_frames():
    assert parse_frame('[2, "abc", "Heartbeat", {}]') == Call("abc", "Heartbeat", {})
    assert parse_frame('[3, "abc", {"status": "Accepted"}]') == CallResult("abc", {"status": "Accepted"})
    assert parse_frame('[4, "abc", "NotImplemented", "x", {}]') == CallError("abc", "NotImplemented", "x")


@pytest.mark.parametrize("raw", [
    "not json", "[1, 2]", "[]", "[3, \"abc\"]", '[2, "abc", "Heartbeat", []]', '[9, "a", {}]',
])
def test_parse_frame_rejects_malformed_frames(raw):
    with pytest.raises(MalformedFrameError):
        parse_frame(raw)


def test_build_frames():
    assert json.loads(build_call("abc", "Heartbeat", {})) == [2, "abc", "Heartbeat", {}]
    assert json.loads(build_call_result("abc", {"a": 1})) == [3, "abc", {"a": 1}]
    assert json.loads(build_call_error("abc", "NotImplemented", "x")) == [4, "abc", "NotImplemented", "x", {}]
