from datetime import date, timedelta

from iching_risk.engine import (
    Bar,
    bars_to_code,
    followed,
    format_classic,
    history_reports,
    ma20,
    report_for_index,
    review_rows,
    risk_level,
)
from iching_risk.hexagrams import AUSPICIOUS_CODES, HEXAGRAMS, lookup


def yang(day, close=100.0):
    return Bar(date=day, open=close - 1, close=close)


def yin(day, close=100.0):
    return Bar(date=day, open=close + 1, close=close)


def test_sixty_four_hexagrams():
    assert len(HEXAGRAMS) == 64
    assert set(HEXAGRAMS) == set(range(64))
    names = [HEXAGRAMS[i][0] for i in range(64)]
    assert len(set(names)) == 64


def test_auspicious_eight_by_name():
    names = {lookup(code)["name"] for code in AUSPICIOUS_CODES}
    assert names == {"泰", "大壯", "夬", "乾", "大有", "小畜", "需", "同人"}
    assert lookup(0b000111)["name"] == "泰"
    assert lookup(0b001111)["name"] == "大壯"
    assert lookup(0b011111)["name"] == "夬"
    assert lookup(0b111111)["name"] == "乾"
    assert lookup(0b101111)["name"] == "大有"
    assert lookup(0b110111)["name"] == "小畜"
    assert lookup(0b010111)["name"] == "需"
    assert lookup(0b111101)["name"] == "同人"


def test_oldest_is_chu_yao_tai():
    start = date(2026, 11, 20)
    window = [
        yang(start),
        yang(start + timedelta(days=1)),
        yang(start + timedelta(days=2)),
        yin(start + timedelta(days=3)),
        yin(start + timedelta(days=4)),
        yin(start + timedelta(days=5)),
    ]
    code = bars_to_code(window)
    assert code == 0b000111
    info = lookup(code)
    assert info["name"] == "泰"
    assert info["cast"] == "吉"
    assert info["lower"] == "乾"
    assert info["upper"] == "坤"


def test_flat_is_yin():
    bar = Bar(date=date(2026, 1, 2), open=10.0, close=10.0)
    assert bar.yang is False
    assert bars_to_code([bar] * 6) == 0


def test_risk_two_levels_only():
    assert risk_level(auspicious=True, close=101, ma=100) == "低"
    assert risk_level(auspicious=True, close=100, ma=100) == "高"
    assert risk_level(auspicious=True, close=99, ma=100) == "高"
    assert risk_level(auspicious=False, close=120, ma=100) == "高"
    assert "中" not in {risk_level(auspicious=a, close=c, ma=100) for a in (True, False) for c in (99, 100, 101)}


def test_followed_rules():
    assert followed(cast="吉", risk="低", action="加倉")
    assert not followed(cast="吉", risk="低", action="減倉")
    assert not followed(cast="吉", risk="低", action="觀望")
    assert followed(cast="凶", risk="高", action="減倉")
    assert followed(cast="吉", risk="高", action="觀望")
    assert not followed(cast="凶", risk="高", action="加倉")
    assert not followed(cast="吉", risk="低", action=None)


def test_classic_linebreak():
    assert format_classic("小往大來，吉亨。") == "小往大來\n吉亨。"


def test_tai_copy():
    info = lookup(0b000111)
    assert info["vernacular"] == "局面通暢、氣勢旺盛。內裡剛健，外面柔順，上下還能交接。"
    assert info["market"] == "賣壓在外，買盤在內，盤還能換手。可滿倉，短線壓力未完，仍要止損。"


def test_no_buy_signal_words():
    blob = "\n".join(text for entry in HEXAGRAMS.values() for text in entry)
    assert "宜買" not in blob
    assert "必升" not in blob


def test_ma20_and_history_report():
    start = date(2026, 1, 2)
    bars = []
    for i in range(25):
        day = start + timedelta(days=i)
        close = 100 + i
        bars.append(yang(day, close=close) if i % 2 == 0 else yin(day, close=close))
    assert round(ma20([b.close for b in bars[:20]]), 5) == sum(range(100, 120)) / 20
    report = report_for_index(bars, 24)
    assert report.risk in ("低", "高")
    assert report.risk != "中"
    assert len(report.lines) == 6
    assert report.lines[0]["yao"] == "上爻"
    assert report.lines[-1]["yao"] == "初爻"
    rows, total, n = review_rows(
        history_reports(bars, last_n=10),
        {bars[-1].date.isoformat(): {"action": "觀望", "pnl": 1.5}},
    )
    assert rows[-1]["name"] == report.name
    if rows[-1]["risk"] == "高":
        assert n == 1
        assert total == 1.5
