import io
import urllib.error

import fake_bank
import pytest


@pytest.fixture
def sent(monkeypatch) -> list[tuple]:
    calls: list[tuple] = []

    def fake_post(path, body, token=None, headers=None):
        calls.append((path, body, token, headers))
        return {"order_id": 12, "status": "paid"}

    monkeypatch.setattr(fake_bank, "post_json", fake_post)
    monkeypatch.setattr(fake_bank, "WEBHOOK_SECRET", "secret-0123456789abcdef")
    return calls


def test_notice_goes_to_the_webhook_with_the_secret_header_and_no_user_token(sent):
    result = fake_bank.notify_payment("EV12", 20_000, "secret-0123456789abcdef")
    assert result == {"order_id": 12, "status": "paid"}
    assert sent == [("/payments/webhook", {"reference": "EV12", "amount": 20_000}, None,
                     {"X-Webhook-Secret": "secret-0123456789abcdef"})]


def test_main_reports_the_result_and_exits_with_zero(sent, capsys):
    assert fake_bank.main(["EV12", "20000"]) == 0
    assert "đơn 12 -> paid" in capsys.readouterr().out
    assert sent[0][3] == {"X-Webhook-Secret": "secret-0123456789abcdef"}


@pytest.mark.parametrize("arguments", [[], ["EV12"], ["EV12", "abc"], ["EV12", "-5"], ["EV12", "1", "2"]])
def test_bad_arguments_print_the_usage_and_send_nothing(sent, capsys, arguments):
    assert fake_bank.main(arguments) == 2
    assert "Cách dùng" in capsys.readouterr().out
    assert sent == []


def test_a_refusal_from_the_backend_is_shown_with_its_reason(monkeypatch, capsys):
    def refuse(*_args, **_kwargs):
        raise urllib.error.HTTPError("url", 401, "Unauthorized", {}, io.BytesIO('{"detail":"Khóa sai"}'.encode()))

    monkeypatch.setattr(fake_bank, "post_json", refuse)
    assert fake_bank.main(["EV12", "20000"]) == 1
    output = capsys.readouterr().out
    assert "401" in output and "Khóa sai" in output
