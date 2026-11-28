"""iPhone 寬度日報網頁。"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from iching_risk.engine import conclusion_allowed, history_reports, review_rows
from iching_risk.identity_bridge import viewer_from_headers
from iching_risk.journal import JournalError
from iching_risk.journal import load as load_journal
from iching_risk.journal import upsert
from iching_risk.market import fetch_market
from iching_risk.ratelimit import allow as rate_allow

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
MAX_BODY = 4096
PRIVATE = {"Cache-Control": "private, no-store"}


def market_payload() -> dict:
    bars, vix = fetch_market()
    reports = history_reports(bars, vix_by_date=vix, last_n=40)
    if not reports:
        raise RuntimeError("數據不足")
    today = reports[-1]
    rows, _, _ = review_rows(reports, {})
    payload = today.as_public_dict()
    payload["history"] = rows[-12:]
    payload["followed_sum"] = 0.0
    payload["followed_n"] = 0
    payload["conclusion_allowed"] = conclusion_allowed(0)
    payload["today_action"] = None
    payload["today_pnl"] = None
    return payload


def _viewer():
    headers = {key: value for key, value in request.headers if value is not None}
    identity = viewer_from_headers(headers)
    if not identity.get("verified") or not identity.get("sub"):
        return None, identity.get("reason") or "missing_header"
    return identity, None


def create_app() -> Flask:
    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")

    @app.get("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.get("/api/daily")
    def daily():
        try:
            return jsonify(market_payload())
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 503

    @app.get("/api/journal")
    def get_journal():
        identity, reason = _viewer()
        if identity is None:
            return jsonify({"error": "需要登入", "reason": reason}), 401, PRIVATE
        journal = load_journal(identity["sub"], identity.get("stage"))
        return jsonify(journal), 200, PRIVATE

    @app.put("/api/journal")
    def put_journal():
        identity, reason = _viewer()
        if identity is None:
            return jsonify({"error": "需要登入", "reason": reason}), 401, PRIVATE
        owner = identity["sub"]
        if not rate_allow(owner):
            return jsonify({"error": "請求過於頻繁"}), 429, PRIVATE
        if request.content_length and request.content_length > MAX_BODY:
            return jsonify({"error": "內容太大"}), 413, PRIVATE
        body = request.get_json(force=True, silent=True) or {}
        date_key = body.get("date")
        if not date_key:
            return jsonify({"error": "缺少日期"}), 400, PRIVATE
        action = body.get("action")
        pnl = body.get("pnl")
        try:
            journal = upsert(
                owner,
                str(date_key),
                action=action,
                pnl=None if pnl is None or pnl == "" else float(pnl),
                stage=identity.get("stage"),
            )
        except (TypeError, JournalError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400, PRIVATE
        return jsonify(journal), 200, PRIVATE

    return app


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    create_app().run(host=host, port=port, debug=False)
