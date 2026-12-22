from datetime import UTC, datetime

import pytest

from app.modules.session.models import ChargingSession

STARTED = datetime(2026, 12, 22, 8, tzinfo=UTC)


def session(**changes) -> ChargingSession:
    fields = {"transaction_id": 5, "charge_point_id": "CP001", "connector_id": 1, "id_tag": "U1",
              "meter_start": 1_000, "started_at": STARTED} | changes
    return ChargingSession(**fields)


def test_energy_is_the_difference_between_the_stop_and_start_readings():
    assert session(meter_stop=13_345).energy_wh == 12_345


def test_energy_of_a_session_that_has_not_stopped_is_unknown():
    with pytest.raises(ValueError):
        _ = session().energy_wh


def test_a_meter_that_went_backwards_gives_a_negative_energy_and_is_left_for_the_caller_to_judge():
    assert session(meter_stop=400).energy_wh == -600
