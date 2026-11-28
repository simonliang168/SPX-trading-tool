"""本地日誌：操作與次日帳戶 P&L。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
JOURNAL_PATH = ROOT / "data" / "journal.json"


def load() -> dict[str, dict[str, Any]]:
    if not JOURNAL_PATH.exists():
        return {}
    try:
        data = json.loads(JOURNAL_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)}


def save(journal: dict[str, dict[str, Any]]) -> None:
    JOURNAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL_PATH.write_text(json.dumps(journal, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def upsert(date_key: str, *, action: str | None = None, pnl: float | None = None) -> dict[str, dict[str, Any]]:
    journal = load()
    entry = dict(journal.get(date_key) or {})
    if action is not None:
        if action not in ("加倉", "減倉", "觀望"):
            raise ValueError("操作只可為 加倉、減倉、觀望")
        entry["action"] = action
    if pnl is not None:
        entry["pnl"] = float(pnl)
    journal[date_key] = entry
    save(journal)
    return journal
