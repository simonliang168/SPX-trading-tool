from datetime import datetime, time
from zoneinfo import ZoneInfo

from iching_risk.market import last_closed_session_date

ET = ZoneInfo("America/New_York")


def test_drop_unclosed_friday_afternoon():
    now = datetime(2026, 11, 27, 15, 0, tzinfo=ET)
    assert last_closed_session_date(now).isoformat() == "2026-11-26"


def test_friday_after_close():
    now = datetime(2026, 11, 27, 16, 5, tzinfo=ET)
    assert last_closed_session_date(now).isoformat() == "2026-11-27"


def test_weekend_uses_friday():
    sat = datetime(2026, 11, 28, 10, 0, tzinfo=ET)
    sun = datetime(2026, 11, 29, 10, 0, tzinfo=ET)
    assert last_closed_session_date(sat).isoformat() == "2026-11-27"
    assert last_closed_session_date(sun).isoformat() == "2026-11-27"


def test_monday_before_open_uses_friday():
    now = datetime(2026, 11, 30, 9, 30, tzinfo=ET)
    assert last_closed_session_date(now).isoformat() == "2026-11-27"
    assert time(16, 0)
