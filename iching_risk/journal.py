"""Per-owner journal files. Never a shared web log. Never under the shipped tree."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
DATA_DIR = ROOT / "data"
CLI_OWNER = "cli-local"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACTIONS = frozenset({"加倉", "減倉", "觀望"})
MAX_ENTRIES = 400
MAX_BYTES = 65_536
STAGE_RE = re.compile(r"^[a-z0-9_-]{1,16}$")
DIR_MODE = 0o700
FILE_MODE = 0o600


class JournalError(ValueError):
    pass


def _default_journals_dir() -> Path:
    env = os.environ.get("ICHING_JOURNAL_DIR", "").strip()
    if env:
        return Path(env)
    return Path(tempfile.gettempdir()) / "iching-risk-journals"


JOURNALS_DIR = _default_journals_dir()


def _stage(stage: str | None) -> str:
    raw = (stage or "dev").lower()
    if not STAGE_RE.match(raw):
        return "dev"
    return raw


def _reject_shipped(path: Path) -> Path:
    try:
        resolved = path.resolve()
    except OSError as exc:
        raise JournalError("日誌路徑無效") from exc
    for root in (DATA_DIR.resolve(), WEB_DIR.resolve()):
        try:
            resolved.relative_to(root)
        except ValueError:
            continue
        raise JournalError("日誌路徑無效")
    return resolved


def _ensure_dir(path: Path) -> Path:
    resolved = _reject_shipped(path)
    resolved.mkdir(parents=True, exist_ok=True, mode=DIR_MODE)
    try:
        os.chmod(resolved, DIR_MODE)
    except OSError as exc:
        raise JournalError("日誌路徑無效") from exc
    return resolved


def _write_private(path: Path, data: bytes, *, exclusive: bool = False) -> None:
    flags = os.O_WRONLY | os.O_CREAT | (os.O_EXCL if exclusive else os.O_TRUNC)
    try:
        fd = os.open(path, flags, FILE_MODE)
    except FileExistsError:
        raise
    except OSError as exc:
        raise JournalError("無法寫入日誌") from exc
    try:
        os.fchmod(fd, FILE_MODE)
        os.write(fd, data)
    except OSError as exc:
        os.close(fd)
        raise JournalError("無法寫入日誌") from exc
    os.close(fd)


def _read_key_file(path: Path) -> bytes:
    try:
        key = path.read_bytes()
    except OSError as exc:
        raise JournalError("無法讀取日誌金鑰") from exc
    if not key:
        raise JournalError("無法讀取日誌金鑰")
    return key


def _hmac_key() -> bytes:
    env = os.environ.get("ICHING_JOURNAL_KEY", "").encode("utf-8")
    if env:
        return env
    root = _ensure_dir(JOURNALS_DIR)
    path = root / ".hmac-key"
    if path.is_file():
        return _read_key_file(path)
    key = secrets.token_bytes(32)
    tmp = root / f".hmac-key.tmp.{os.getpid()}.{secrets.token_hex(8)}"
    try:
        _write_private(tmp, key, exclusive=True)
        os.link(tmp, path)
    except FileExistsError:
        pass
    except OSError as exc:
        raise JournalError("無法寫入日誌金鑰") from exc
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    if not path.is_file():
        raise JournalError("無法讀取日誌金鑰")
    return _read_key_file(path)


def _owner_digest(owner: str, stage: str) -> str:
    payload = f"{stage}\n{owner}".encode("utf-8")
    return hmac.new(_hmac_key(), payload, hashlib.sha256).hexdigest()


def _owner_file(owner: str, stage: str | None = None) -> Path:
    if not owner or not isinstance(owner, str):
        raise JournalError("缺少使用者")
    _ensure_dir(JOURNALS_DIR)
    staged = _stage(stage)
    digest = _owner_digest(owner, staged)
    path = _reject_shipped(JOURNALS_DIR / staged / f"{digest}.json")
    _ensure_dir(path.parent)
    return path


def _clean(data: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(data, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for key, value in data.items():
        date_key = str(key)
        if not DATE_RE.match(date_key) or not isinstance(value, dict):
            continue
        entry: dict[str, Any] = {}
        action = value.get("action")
        if action in ACTIONS:
            entry["action"] = action
        pnl = value.get("pnl")
        if pnl is not None and pnl != "":
            entry["pnl"] = float(pnl)
        if entry:
            out[date_key] = entry
        if len(out) >= MAX_ENTRIES:
            break
    return out


def load(owner: str, stage: str | None = None) -> dict[str, dict[str, Any]]:
    path = _owner_file(owner, stage)
    if not path.exists():
        return {}
    try:
        raw = path.read_bytes()
    except OSError:
        return {}
    if len(raw) > MAX_BYTES:
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return _clean(data)


def save(owner: str, journal: dict[str, dict[str, Any]], stage: str | None = None) -> None:
    cleaned = _clean(journal)
    if len(cleaned) > MAX_ENTRIES:
        raise JournalError("日誌太大")
    blob = json.dumps(cleaned, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    if len(blob) > MAX_BYTES:
        raise JournalError("日誌太大")
    path = _owner_file(owner, stage)
    _write_private(path, blob)


def upsert(
    owner: str,
    date_key: str,
    *,
    action: str | None = None,
    pnl: float | None = None,
    stage: str | None = None,
) -> dict[str, dict[str, Any]]:
    if not DATE_RE.match(date_key):
        raise JournalError("日期格式錯誤")
    journal = load(owner, stage)
    entry = dict(journal.get(date_key) or {})
    if action is not None:
        if action not in ACTIONS:
            raise JournalError("操作只可為 加倉、減倉、觀望")
        entry["action"] = action
    if pnl is not None:
        entry["pnl"] = float(pnl)
    if not entry:
        return journal
    journal[date_key] = entry
    save(owner, journal, stage)
    return journal
