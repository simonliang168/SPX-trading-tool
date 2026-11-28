"""iPhone 寬度日報網頁。"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from iching_risk.engine import conclusion_allowed, history_reports, review_rows
from iching_risk.journal import load as load_journal
from iching_risk.journal import upsert
from iching_risk.market import fetch_market

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app() -> Flask:
    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")

    @app.get("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.get("/api/daily")
    def daily():
        bars, vix = fetch_market()
        reports = history_reports(bars, vix_by_date=vix, last_n=40)
        if not reports:
            return jsonify({"error": "數據不足"}), 503
        journal = load_journal()
        rows, followed_sum, followed_n = review_rows(reports, journal)
        today = reports[-1]
        payload = today.as_public_dict()
        payload["history"] = rows[-12:]
        payload["followed_sum"] = round(followed_sum, 1)
        payload["followed_n"] = followed_n
        payload["conclusion_allowed"] = conclusion_allowed(followed_n)
        payload["today_action"] = (journal.get(today.date.isoformat()) or {}).get("action")
        payload["today_pnl"] = (journal.get(today.date.isoformat()) or {}).get("pnl")
        return jsonify(payload)

    @app.get("/api/journal")
    def get_journal():
        return jsonify(load_journal())

    @app.put("/api/journal")
    def put_journal():
        body = request.get_json(force=True, silent=True) or {}
        date_key = body.get("date")
        if not date_key:
            return jsonify({"error": "缺少日期"}), 400
        action = body.get("action")
        pnl = body.get("pnl")
        try:
            journal = upsert(
                str(date_key),
                action=action,
                pnl=None if pnl is None or pnl == "" else float(pnl),
            )
        except (TypeError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(journal)

    return app


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    create_app().run(host=host, port=port, debug=False)
