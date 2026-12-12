from datetime import datetime
from capital_bikes.data import db_utils as dbu


def test_round_hours():
    dt = datetime(year=2026, month=1, day=1, hour=2)
    assert dbu._round_hours(dt, resolution=4) == "2026-01-01T00:00:00"
    assert dbu._round_hours(dt, resolution=1) == "2026-01-01T02:00:00"
