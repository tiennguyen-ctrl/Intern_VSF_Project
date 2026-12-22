import pytest
from pydantic import ValidationError

from app.config import MIN_JWT_SECRET_LENGTH, Settings


def test_jwt_secret_is_required(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_jwt_secret_too_short_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * (MIN_JWT_SECRET_LENGTH - 1))


def test_jwt_secret_of_minimum_length_is_accepted():
    assert Settings(_env_file=None, jwt_secret="x" * MIN_JWT_SECRET_LENGTH).jwt_secret


def test_grace_period_defaults_to_15_minutes_and_cannot_be_negative(monkeypatch):
    assert Settings(_env_file=None, jwt_secret="x" * 32).reservation_grace_minutes == 15
    monkeypatch.setenv("RESERVATION_GRACE_MINUTES", "30")
    assert Settings(_env_file=None, jwt_secret="x" * 32).reservation_grace_minutes == 30
    monkeypatch.setenv("RESERVATION_GRACE_MINUTES", "-1")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 32)


def test_expiry_interval_defaults_to_60_seconds_and_must_be_positive(monkeypatch):
    assert Settings(_env_file=None, jwt_secret="x" * 32).reservation_expiry_interval_seconds == 60
    monkeypatch.setenv("RESERVATION_EXPIRY_INTERVAL_SECONDS", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 32)


def test_reservation_limits_have_defaults_and_reject_invalid_values(monkeypatch):
    defaults = Settings(_env_file=None, jwt_secret="x" * 32)
    assert (defaults.reservation_max_duration_hours, defaults.reservation_max_advance_days) == (4, 7)
    assert defaults.reservation_max_active == 3
    for name, bad in (("RESERVATION_MAX_DURATION_HOURS", "0"), ("RESERVATION_MAX_ADVANCE_DAYS", "-1"),
                      ("RESERVATION_MAX_ACTIVE", "0")):
        monkeypatch.setenv(name, bad)
        with pytest.raises(ValidationError):
            Settings(_env_file=None, jwt_secret="x" * 32)
        monkeypatch.delenv(name)


def test_payment_account_defaults_are_a_fake_demo_account():
    defaults = Settings(_env_file=None, jwt_secret="x" * 32)
    assert (defaults.payment_bank_id, defaults.payment_account_number) == ("VCB", "0000000000")
    assert defaults.payment_qr_base_url.startswith("https://") and defaults.payment_qr_template == "compact2"


def test_order_expiry_interval_defaults_to_60_seconds_and_must_be_positive(monkeypatch):
    assert Settings(_env_file=None, jwt_secret="x" * 32).payment_expiry_interval_seconds == 60
    monkeypatch.setenv("PAYMENT_EXPIRY_INTERVAL_SECONDS", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 32)


def test_order_lifetime_defaults_to_a_day_and_must_be_at_least_a_minute(monkeypatch):
    assert Settings(_env_file=None, jwt_secret="x" * 32).payment_order_lifetime_minutes == 1440
    monkeypatch.setenv("PAYMENT_ORDER_LIFETIME_MINUTES", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 32)


def test_webhook_secret_is_optional_but_must_not_be_too_short(monkeypatch):
    assert Settings(_env_file=None, jwt_secret="x" * 32).payment_webhook_secret is None
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "short")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 32)


def test_penalties_default_to_10k_and_20k_and_late_cancel_window_to_30_minutes(monkeypatch):
    defaults = Settings(_env_file=None, jwt_secret="x" * 32)
    assert (defaults.penalty_late_cancel_vnd, defaults.penalty_no_show_vnd) == (10_000, 20_000)
    assert defaults.reservation_late_cancel_minutes == 30
    for name, bad in (("PENALTY_LATE_CANCEL_VND", "0"), ("PENALTY_NO_SHOW_VND", "-1"),
                      ("RESERVATION_LATE_CANCEL_MINUTES", "-1")):
        monkeypatch.setenv(name, bad)
        with pytest.raises(ValidationError):
            Settings(_env_file=None, jwt_secret="x" * 32)
        monkeypatch.delenv(name)


def test_tariff_defaults_to_3500_per_kwh_and_must_be_positive(monkeypatch):
    assert Settings(_env_file=None, jwt_secret="x" * 32).tariff_vnd_per_kwh == 3_500
    monkeypatch.setenv("TARIFF_VND_PER_KWH", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 32)
