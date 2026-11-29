"""起卦、風險、照做規則。不做買賣訊號。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Iterable, Sequence

from iching_risk.hexagrams import YAO_NAMES, lookup

RISK_LOW = "低"
RISK_HIGH = "高"
YANG = "#1F8A65"
YIN = "#E10600"
YAO_YANG = "#9A9A9A"
YAO_YIN = "#F4F4F5"


@dataclass(frozen=True)
class Bar:
    date: date
    open: float
    close: float

    @property
    def yang(self) -> bool:
        return self.close > self.open

    @property
    def close_int(self) -> int:
        return int(round(self.close))


def bars_to_code(bars: Sequence[Bar]) -> int:
    """Oldest bar is 初爻 (bit 0). close > open → 陽, else 陰."""
    if len(bars) != 6:
        raise ValueError("需要最近 6 根已收盤日 K")
    code = 0
    for i, bar in enumerate(bars):
        if bar.yang:
            code |= 1 << i
    return code


def ma20(closes: Sequence[float]) -> float:
    if len(closes) < 20:
        raise ValueError("MA20 需要至少 20 根收盤")
    window = closes[-20:]
    return sum(window) / 20.0


def risk_level(*, auspicious: bool, close: float, ma: float) -> str:
    if auspicious and close > ma:
        return RISK_LOW
    return RISK_HIGH


def followed(*, cast: str, risk: str, action: str | None) -> bool:
    """吉且低 → 加倉；高 → 減倉或觀望。未選操作不算照做。"""
    if not action:
        return False
    if risk == RISK_LOW:
        return action == "加倉"
    if risk == RISK_HIGH:
        return action in ("減倉", "觀望")
    return False


def format_classic(text: str) -> str:
    return text.replace("，", "\n").replace(",", "\n")


def english_date(d: date) -> str:
    return d.strftime("%Y-%b-%d (%a)")


def display_price(value: float, prev: float | None = None) -> dict[str, Any]:
    n = int(round(value))
    up = None if prev is None else value > prev
    down = None if prev is None else value < prev
    arrow = ""
    if up:
        arrow = " ↑"
    elif down:
        arrow = " ↓"
    color = YANG if up else (YIN if down else None)
    return {
        "value": n,
        "text": f"{n:,}{arrow}",
        "up": up,
        "color": color,
    }


@dataclass
class DailyReport:
    date: date
    code: int
    name: str
    cast: str
    risk: str
    lower: str
    upper: str
    classic: str
    vernacular: str
    market: str
    spx: int
    spx_up: bool
    vix: int | None
    vix_up: bool | None
    lines: list[dict[str, Any]]
    close: float
    ma20: float
    auspicious: bool

    def as_public_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["date"] = self.date.isoformat()
        data["date_label"] = english_date(self.date)
        data["classic_display"] = format_classic(self.classic)
        data["spx_text"] = f"{self.spx:,}{' ↑' if self.spx_up else ' ↓'}"
        data["spx_color"] = YANG if self.spx_up else YIN
        if self.vix is None:
            data["vix_text"] = "—"
            data["vix_color"] = None
        else:
            arrow = "" if self.vix_up is None else (" ↑" if self.vix_up else " ↓")
            data["vix_text"] = f"{self.vix:,}{arrow}"
            data["vix_color"] = None if self.vix_up is None else (YANG if self.vix_up else YIN)
        data["yang_color"] = YANG
        data["yin_color"] = YIN
        data["yao_yang_color"] = YAO_YANG
        data["yao_yin_color"] = YAO_YIN
        # MA20 只用於計算，介面不展示數值。
        data.pop("ma20", None)
        data.pop("close", None)
        data.pop("auspicious", None)
        data.pop("code", None)
        return data


def report_for_index(
    bars: Sequence[Bar],
    index: int,
    *,
    vix_close: float | None = None,
    vix_prev: float | None = None,
) -> DailyReport:
    """`index` is the last closed bar used as 上爻 (inclusive)."""
    if index < 19:
        raise ValueError("需要至少 20 根已收盤日 K 才可計 MA20")
    if index < 5:
        raise ValueError("需要至少 6 根已收盤日 K")
    window = bars[index - 5 : index + 1]
    code = bars_to_code(window)
    info = lookup(code)
    last = bars[index]
    prev = bars[index - 1]
    mean = ma20([b.close for b in bars[: index + 1]])
    auspicious = bool(info["auspicious"])
    risk = risk_level(auspicious=auspicious, close=last.close, ma=mean)
    yao_ci = list(info["yao"])
    lines = []
    for i, bar in enumerate(reversed(window)):
        yao_index = 5 - i  # 上爻 ... 初爻 in display order
        yang = bar.yang
        ci = yao_ci[yao_index]
        lines.append(
            {
                "yao": YAO_NAMES[yao_index],
                "title": str(ci["title"]),
                "text": str(ci["text"]),
                "date": bar.date.isoformat(),
                "close": int(round(bar.close)),
                "close_text": f"{int(round(bar.close)):,}",
                "up": yang,
                "label": "陽" if yang else "陰",
                "color": YAO_YANG if yang else YAO_YIN,
                "trigram": info["upper"] if i == 1 else (info["lower"] if i == 4 else ""),
            }
        )
    vix_int = None if vix_close is None else int(round(vix_close))
    vix_up = None
    if vix_close is not None and vix_prev is not None:
        vix_up = vix_close > vix_prev
    return DailyReport(
        date=last.date,
        code=code,
        name=str(info["name"]),
        cast=str(info["cast"]),
        risk=risk,
        lower=str(info["lower"]),
        upper=str(info["upper"]),
        classic=str(info["classic"]),
        vernacular=str(info["vernacular"]),
        market=str(info["market"]),
        spx=int(round(last.close)),
        spx_up=last.close > prev.close,
        vix=vix_int,
        vix_up=vix_up,
        lines=lines,
        close=last.close,
        ma20=mean,
        auspicious=auspicious,
    )


def history_reports(
    bars: Sequence[Bar],
    *,
    vix_by_date: dict[date, tuple[float, float | None]] | None = None,
    last_n: int = 40,
) -> list[DailyReport]:
    start = max(19, 5, len(bars) - last_n)
    out = []
    for i in range(start, len(bars)):
        vix = None
        vix_prev = None
        if vix_by_date and bars[i].date in vix_by_date:
            vix, vix_prev = vix_by_date[bars[i].date]
        out.append(report_for_index(bars, i, vix_close=vix, vix_prev=vix_prev))
    return out


def review_rows(
    reports: Iterable[DailyReport],
    journal: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], float, int]:
    rows = []
    followed_sum = 0.0
    followed_n = 0
    for report in reports:
        key = report.date.isoformat()
        entry = journal.get(key) or {}
        action = entry.get("action")
        pnl = entry.get("pnl")
        is_followed = followed(cast=report.cast, risk=report.risk, action=action)
        pnl_value = None
        if pnl is not None and pnl != "":
            pnl_value = float(pnl)
        if is_followed and pnl_value is not None:
            followed_sum += pnl_value
            followed_n += 1
        rows.append(
            {
                "date": key,
                "date_short": report.date.strftime("%m-%d"),
                "name": report.name,
                "cast": report.cast,
                "risk": report.risk,
                "action": action or "—",
                "pnl": None if pnl_value is None else pnl_value,
                "followed": is_followed and pnl_value is not None,
            }
        )
    return rows, followed_sum, followed_n


def conclusion_allowed(followed_n: int) -> bool:
    return followed_n >= 30
