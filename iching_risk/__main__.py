"""命令列：今日日報、寫日誌、復盤、開網頁。"""

from __future__ import annotations

import argparse
import json
import sys

from iching_risk.engine import (
    conclusion_allowed,
    english_date,
    format_classic,
    history_reports,
    review_rows,
)
from iching_risk.journal import CLI_OWNER
from iching_risk.journal import JournalError
from iching_risk.journal import load as load_journal
from iching_risk.journal import upsert
from iching_risk.market import fetch_market
from iching_risk.server import market_payload


def _bar(yang: bool) -> str:
    return "████████████" if yang else "████  ████"


def print_today() -> int:
    bars, vix = fetch_market(allow_network=True)
    reports = history_reports(bars, vix_by_date=vix, last_n=40)
    if not reports:
        print("數據不足", file=sys.stderr)
        return 1
    today = reports[-1]
    journal = load_journal(CLI_OWNER, "cli")
    entry = journal.get(today.date.isoformat()) or {}
    print("易經｜風控  SPX")
    print(f"今日：{english_date(today.date)}")
    print(f"SPX：{today.spx:,} {'↑' if today.spx_up else '↓'}")
    if today.vix is None:
        print("VIX：—")
    else:
        arrow = "" if today.vix_up is None else ("↑" if today.vix_up else "↓")
        print(f"VIX：{today.vix:,} {arrow}".rstrip())
    print(f"卦相：{today.cast}（{today.name}）")
    print(f"風險：{today.risk}")
    print()
    print("古文卦辭")
    print(format_classic(today.classic))
    print()
    print("爻辭")
    print(today.classic)
    for line in today.lines:
        print(f"{line['title']} {line['text']}")
    print()
    print("白話卦辭")
    print(today.vernacular)
    print()
    print("股市解讀")
    print(today.market)
    print()
    for line in today.lines:
        mark = "陽" if line["up"] else "陰"
        tri = f"{line['trigram']} " if line["trigram"] else "   "
        print(f"{tri}{_bar(line['up'])} {mark} {line['close_text']} {'↑' if line['up'] else '↓'}  {line['title']}")
    print(f"          {today.name}")
    print()
    print(f"今日操作：{entry.get('action') or '—'}")
    pnl = entry.get("pnl")
    print(f"次日 P&L：{'' if pnl is None else f'{float(pnl):.1f}%'}")
    rows, followed_sum, followed_n = review_rows(reports, journal)
    print()
    print(f"照做 {followed_n} 日次日 P&L  {followed_sum:.1f}%")
    if not conclusion_allowed(followed_n):
        print("未滿 30 個照做日不下結論。")
    print()
    print("日    卦  吉凶 風險 操作  P&L")
    for row in rows[-10:]:
        pnl_s = "—" if row["pnl"] is None else f"{row['pnl']:.1f}%"
        print(f"{row['date_short']} {row['name']:　<2} {row['cast']}  {row['risk']}  {row['action']}  {pnl_s}")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    bars, vix = fetch_market(allow_network=True)
    reports = history_reports(bars, vix_by_date=vix, last_n=2)
    date_key = args.date or reports[-1].date.isoformat()
    pnl = None if args.pnl is None else float(args.pnl)
    upsert(CLI_OWNER, date_key, action=args.action, pnl=pnl, stage="cli")
    print(f"已記 {date_key} 操作={args.action or '—'} P&L={'' if pnl is None else pnl}")
    return 0


def cmd_review() -> int:
    bars, vix = fetch_market(allow_network=True)
    reports = history_reports(bars, vix_by_date=vix, last_n=40)
    rows, followed_sum, followed_n = review_rows(reports, load_journal(CLI_OWNER, "cli"))
    print(f"照做 {followed_n} 日次日 P&L  {followed_sum:.1f}%")
    if not conclusion_allowed(followed_n):
        print("未滿 30 個照做日不下結論。")
    for row in rows:
        pnl_s = "—" if row["pnl"] is None else f"{row['pnl']:.1f}%"
        print(f"{row['date']} {row['name']} {row['cast']} {row['risk']} {row['action']} {pnl_s}")
    return 0


def _stdin_json() -> dict:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise JournalError("內容格式錯誤")
    return data


def cmd_daily_json() -> int:
    try:
        json.dump(market_payload(), sys.stdout, ensure_ascii=False)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


def cmd_journal_get() -> int:
    body = _stdin_json()
    owner = body.get("owner")
    if not owner:
        print("缺少使用者", file=sys.stderr)
        return 1
    json.dump(load_journal(str(owner), body.get("stage")), sys.stdout, ensure_ascii=False)
    return 0


def cmd_journal_put() -> int:
    body = _stdin_json()
    owner = body.get("owner")
    date_key = body.get("date")
    if not owner or not date_key:
        print("缺少使用者或日期", file=sys.stderr)
        return 1
    pnl = body.get("pnl")
    try:
        journal = upsert(
            str(owner),
            str(date_key),
            action=body.get("action"),
            pnl=None if pnl is None or pnl == "" else float(pnl),
            stage=body.get("stage"),
        )
    except (TypeError, ValueError, JournalError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    json.dump(journal, sys.stdout, ensure_ascii=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m iching_risk", description="易經｜風控")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("today", help="打印今日日報")
    log_p = sub.add_parser("log", help="寫入當日操作或次日 P&L")
    log_p.add_argument("--action", choices=("加倉", "減倉", "觀望"))
    log_p.add_argument("--pnl", type=float)
    log_p.add_argument("--date", help="YYYY-MM-DD，預設最近已收盤日")
    sub.add_parser("review", help="打印復盤表")
    serve_p = sub.add_parser("serve", help="開 iPhone 日報網頁")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8000)
    sub.add_parser("daily-json", help="輸出無日誌的日報 JSON")
    sub.add_parser("journal-get", help="讀取指定使用者日誌（stdin JSON）")
    sub.add_parser("journal-put", help="寫入指定使用者日誌（stdin JSON）")
    args = parser.parse_args(argv)
    if args.cmd in (None, "today"):
        return print_today()
    if args.cmd == "log":
        return cmd_log(args)
    if args.cmd == "review":
        return cmd_review()
    if args.cmd == "daily-json":
        return cmd_daily_json()
    if args.cmd == "journal-get":
        return cmd_journal_get()
    if args.cmd == "journal-put":
        return cmd_journal_put()
    if args.cmd == "serve":
        from iching_risk.server import run

        run(host=args.host, port=args.port)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
