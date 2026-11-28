"""Ask the Cursor identity helper who the viewer is. Never copies its internals."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BRIDGE = ROOT / "identity_bridge.mjs"


def viewer_from_headers(headers: dict[str, str], timeout: float = 5.0) -> dict[str, Any]:
    payload = json.dumps({str(k).lower(): str(v) for k, v in headers.items() if v is not None}, ensure_ascii=False)
    try:
        proc = subprocess.run(
            ["node", str(BRIDGE)],
            input=payload.encode("utf-8"),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"verified": False, "reason": "identity_unavailable"}
    if proc.returncode != 0:
        return {"verified": False, "reason": "identity_unavailable"}
    try:
        data = json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"verified": False, "reason": "identity_unavailable"}
    if not isinstance(data, dict):
        return {"verified": False, "reason": "identity_unavailable"}
    return data
