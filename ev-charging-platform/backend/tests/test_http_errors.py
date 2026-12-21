import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_validator

import app.auth as auth
from app.http_errors import install_error_handlers
from app.main import ERROR_TABLE
from app.main import app as real_app
from app.modules.ocpp.connections import CommandRejectedError
from app.modules.reservation.errors import InvalidTimeWindowError, TimeWindowProblem

ROUTE_REFERENCE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE) (/[\w/{}-]*)")


def _shape(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", path.rstrip("/"))


def _static_messages() -> list[str]:
    fixed = [message for _code, message in ERROR_TABLE.values() if isinstance(message, str)]
    return [*fixed, auth.NOT_LOGGED_IN, auth.SESSION_EXPIRED, auth.NOT_ADMIN]


def _blank(error_type: type[Exception]) -> Exception:
    if error_type is CommandRejectedError:
        return CommandRejectedError("InternalError", "x")
    if error_type is InvalidTimeWindowError:
        return InvalidTimeWindowError(TimeWindowProblem.TOO_LONG)
    try:
        return error_type("thông điệp giả của lỗi nghiệp vụ")
    except TypeError:
        return error_type(1)


def test_every_api_path_mentioned_in_an_error_message_exists():
    routes = {(method, _shape(route.path)) for route in real_app.routes for method in getattr(route, "methods", ())}
    mentioned = [(m, _shape(p)) for text in _static_messages() for m, p in ROUTE_REFERENCE.findall(text)]
    assert mentioned, "không tìm thấy đường dẫn nào trong thông điệp, biểu thức tìm có thể đã hỏng"
    assert [ref for ref in mentioned if ref not in routes] == []


@pytest.mark.parametrize("error_type", list(ERROR_TABLE))
def test_each_domain_error_becomes_its_declared_status_with_a_helpful_message(error_type):
    code, _message = ERROR_TABLE[error_type]
    application = FastAPI()
    install_error_handlers(application, ERROR_TABLE)

    @application.get("/boom")
    async def boom():
        raise _blank(error_type)

    response = TestClient(application).get("/boom")
    assert response.status_code == code
    assert len(response.json()["detail"]) > 20


def test_every_fixed_message_says_what_to_do_next():
    action_words = ("Hãy", "hãy")
    assert [m for m in _static_messages() if not any(word in m for word in action_words)] == []


def test_validation_error_lists_each_field_and_unwraps_custom_messages():
    class Body(BaseModel):
        name: str
        email: str

        @field_validator("email")
        @classmethod
        def check(cls, value):
            raise ValueError("Email không hợp lệ")

    application = FastAPI()
    install_error_handlers(application, {})

    @application.post("/x")
    async def create(body: Body):
        return body

    response = TestClient(application).post("/x", json={"email": "a"})
    assert response.status_code == 422
    errors = {e["field"]: e for e in response.json()["errors"]}
    assert errors["name"]["in"] == "body" and "Thiếu trường bắt buộc" in errors["name"]["message"]
    assert "Email không hợp lệ" in errors["email"]["message"] and "Value error" not in errors["email"]["message"]


def test_malformed_json_is_explained():
    application = FastAPI()
    install_error_handlers(application, {})

    @application.post("/x")
    async def create(body: dict):
        return body

    response = TestClient(application).post("/x", content="{oops", headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert "JSON" in response.json()["errors"][0]["message"]


def test_reservation_messages_state_the_numbers_of_the_policy_in_force():
    from dataclasses import replace

    from app.modules.reservation.errors import TooManyReservationsError
    from app.modules.reservation.http_errors import reservation_errors
    from tests.policy import POLICY

    table = reservation_errors(replace(POLICY, max_active=5, max_advance=POLICY.max_advance * 2))
    assert "tối đa 5 chỗ" in table[TooManyReservationsError][1]
    describe = table[InvalidTimeWindowError][1]
    assert "tối đa 14 ngày" in describe(InvalidTimeWindowError(TimeWindowProblem.TOO_FAR_AHEAD))


def test_every_time_window_problem_has_a_message_with_advice():
    describe = ERROR_TABLE[InvalidTimeWindowError][1]
    assert all("Hãy" in describe(InvalidTimeWindowError(problem)) for problem in TimeWindowProblem)
