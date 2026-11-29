"""yfinance 取 ^GSPC、^VIX。只用已收盤日 K。"""

from __future__ import annotations

import json
import warnings
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yfinance as yf

from iching_risk.engine import Bar

EASTERN = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "data" / "cache.json"
SEED_PATH = ROOT / "data" / "seed.json"
SESSION_CLOSE = time(16, 0)


def _now_et() -> datetime:
    return datetime.now(EASTERN)


def last_closed_session_date(now: datetime | None = None) -> date:
    now = now or _now_et()
    d = now.date()
    if now.time() < SESSION_CLOSE or now.weekday() >= 5:
        d = d - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _flatten_columns(frame) -> Any:
    if getattr(frame.columns, "nlevels", 1) > 1:
        frame = frame.copy()
        frame.columns = [str(col[0]).title() if isinstance(col, tuple) else str(col) for col in frame.columns]
    else:
        frame = frame.copy()
        frame.columns = [str(c).title() for c in frame.columns]
    return frame


def _to_bars(frame) -> list[Bar]:
    frame = _flatten_columns(frame)
    bars: list[Bar] = []
    for idx, row in frame.iterrows():
        if hasattr(idx, "to_pydatetime"):
            dt = idx.to_pydatetime()
            if getattr(dt, "tzinfo", None):
                day = dt.astimezone(EASTERN).date()
            else:
                day = dt.date()
        else:
            day = date.fromisoformat(str(idx)[:10])
        open_px = float(row["Open"])
        close_px = float(row["Close"])
        if open_px != open_px or close_px != close_px:
            continue
        bars.append(Bar(date=day, open=open_px, close=close_px))
    bars.sort(key=lambda b: b.date)
    return bars


def _drop_unclosed(bars: list[Bar], now: datetime | None = None) -> list[Bar]:
    cutoff = last_closed_session_date(now)
    return [b for b in bars if b.date <= cutoff]


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_cache() -> dict[str, Any] | None:
    return _read_json(CACHE_PATH)


def _read_fallback() -> dict[str, Any] | None:
    return _read_cache() or _read_json(SEED_PATH)


def _write_cache(payload: dict[str, Any]) -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _market_from_cache(cached: dict[str, Any]) -> tuple[list[Bar], dict[date, tuple[float, float | None]]]:
    bars = [
        Bar(date=date.fromisoformat(item["date"]), open=item["open"], close=item["close"])
        for item in cached["spx"]
    ]
    vix: dict[date, tuple[float, float | None]] = {}
    prev = None
    for item in cached.get("vix") or []:
        day = date.fromisoformat(item["date"])
        close = float(item["close"])
        vix[day] = (close, prev)
        prev = close
    return bars, vix


def _download(ticker: str, period: str = "6mo"):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return yf.download(
            ticker,
            period=period,
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=False,
        )


def fetch_market(force: bool = False) -> tuple[list[Bar], dict[date, tuple[float, float | None]]]:
    """Return SPX closed bars and VIX close/prev by date."""
    cutoff = last_closed_session_date()
    cached = None if force else _read_cache()
    if cached and cached.get("as_of") == cutoff.isoformat() and cached.get("spx"):
        return _market_from_cache(cached)

    try:
        spx_df = _download("^GSPC")
        vix_df = _download("^VIX", period="6mo")
        if spx_df is None or spx_df.empty:
            raise RuntimeError("未能下載 ^GSPC")
        bars = _drop_unclosed(_to_bars(spx_df))
        vix_bars = _drop_unclosed(_to_bars(vix_df)) if vix_df is not None and not vix_df.empty else []
        vix_map: dict[date, tuple[float, float | None]] = {}
        prev = None
        vix_payload = []
        for bar in vix_bars:
            vix_map[bar.date] = (bar.close, prev)
            vix_payload.append({"date": bar.date.isoformat(), "close": bar.close})
            prev = bar.close
        _write_cache(
            {
                "as_of": cutoff.isoformat(),
                "spx": [{"date": b.date.isoformat(), "open": b.open, "close": b.close} for b in bars],
                "vix": vix_payload,
            }
        )
        return bars, vix_map
    except Exception:
        stale = _read_fallback()
        if stale and stale.get("spx"):
            return _market_from_cache(stale)
        raise RuntimeError("市場數據暫時無法取得")
