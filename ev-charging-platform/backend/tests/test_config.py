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
