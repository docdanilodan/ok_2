from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any


DEFAULT_STATE: dict[str, list[dict[str, Any]]] = {
    "clients": [],
    "documents": [],
    "requests": [],
    "scores": [],
    "cr_analyses": [],
    "reports": [],
}


def new_id(prefix: str = "fp") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def safe_filename(value: str, max_len: int = 90) -> str:
    value = (value or "senza_nome").strip()
    value = re.sub(r'[<>:"/\\|?*\n\r\t]+', "_", value)
    value = re.sub(r"\s+", "_", value)
    return value[:max_len].strip("._ ") or "senza_nome"


def parse_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("€", "").replace(" ", "")
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", ".")
    try:
        return float(text)
    except Exception:
        return default


def euro(value: Any) -> str:
    n = parse_float(value)
    return f"€ {n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def percent(value: Any) -> str:
    return f"{parse_float(value):.1f}%".replace(".", ",")


def clone_default_state() -> dict[str, list[dict[str, Any]]]:
    return {key: [] for key in DEFAULT_STATE}


def merge_state(raw: dict[str, Any] | None) -> dict[str, list[dict[str, Any]]]:
    state = clone_default_state()
    if isinstance(raw, dict):
        for key in state:
            if isinstance(raw.get(key), list):
                state[key] = raw[key]
    return state
