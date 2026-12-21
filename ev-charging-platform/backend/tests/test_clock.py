from datetime import timedelta

from app.clock import utc_now


def test_utc_now_is_timezone_aware_utc_and_current():
    from datetime import datetime, UTC

    now = utc_now()
    assert now.utcoffset() == timedelta(0)
    assert abs(datetime.now(UTC) - now) < timedelta(seconds=5)
