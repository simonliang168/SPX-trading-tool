from datetime import datetime, time
from zoneinfo import ZoneInfo

from iching_risk.engine import Bar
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


def test_fetch_market_falls_back_to_seed(tmp_path, monkeypatch):
    from iching_risk import market

    seed = tmp_path / "seed.json"
    seed.write_text(
        '{"as_of":"2026-11-27","spx":[{"date":"2026-11-27","open":1,"close":2}],"vix":[]}',
        encoding="utf-8",
    )
    monkeypatch.setattr(market, "CACHE_PATH", tmp_path / "missing-cache.json")
    monkeypatch.setattr(market, "SEED_PATH", seed)
    monkeypatch.setattr(market, "_download", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("blocked")))
    bars, vix = market.fetch_market(force=True)
    assert bars == [Bar(date=datetime(2026, 11, 27).date(), open=1.0, close=2.0)]
    assert vix == {}


def test_web_fetch_skips_network(monkeypatch):
    from iching_risk import market

    monkeypatch.setattr(
        market,
        "_download_live",
        lambda: (_ for _ in ()).throw(AssertionError("network")),
    )
    bars, _ = market.fetch_market(allow_network=False)
    assert len(bars) >= 6


def test_fetch_market_uses_package_seed_without_yfinance(tmp_path, monkeypatch):
    from iching_risk import market

    monkeypatch.setattr(market, "CACHE_PATH", tmp_path / "missing-cache.json")
    monkeypatch.setattr(market, "SEED_PATH", tmp_path / "missing-seed.json")
    monkeypatch.setattr(
        market,
        "_download_live",
        lambda: (_ for _ in ()).throw(ImportError("yfinance")),
    )
    bars, vix = market.fetch_market(force=True)
    assert len(bars) >= 6
    assert bars[-1].date.isoformat() >= "2026-11-01"
