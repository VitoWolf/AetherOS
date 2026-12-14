#!/usr/bin/env python3
"""Bounded, UI-independent decoding for Aether's signed APT update interface."""
from __future__ import annotations

import json
import math
import re

VERSION = "1.0.0-rc.3"
MAX_OUTPUT = 4 * 1024 * 1024
MAX_PACKAGES = 10000
PROGRESS_PREFIX = "AETHER_PROGRESS "
PHASES = {
    "preflight": "Verifica del sistema", "refresh": "Controllo degli indici",
    "check": "Ricerca degli aggiornamenti", "snapshot": "Snapshot preventivo",
    "download": "Download dei pacchetti", "install": "Installazione",
    "verify": "Verifica dei pacchetti installati", "clean-cache": "Pulizia della cache",
    "complete": "Operazione conclusa",
}
RESTART_LEVELS = {"none", "app", "session", "reboot", "unknown"}


def plain(value: object, limit: int = 1024) -> str:
    text = str(value) if value is not None else ""
    return "".join(c for c in text[:limit] if c >= " " or c in "\n\t")


def json_object(raw: bytes) -> dict:
    if len(raw) > MAX_OUTPUT:
        raise ValueError("La risposta supera il limite consentito.")
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("La risposta non è un oggetto JSON.")
    return value


def package_rows(data: dict) -> list[dict]:
    packages = data.get("packages")
    if not isinstance(packages, list) or len(packages) > MAX_PACKAGES:
        raise ValueError("Elenco dei pacchetti non valido.")
    result = []
    for package in packages:
        if not isinstance(package, dict):
            raise ValueError("Pacchetto non valido.")
        name = package.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9+.-]*(?::[a-z0-9][a-z0-9-]*)?", name) or len(name) > 200:
            raise ValueError("Nome del pacchetto non valido.")
        row = {"name": name}
        for field in ("installed", "candidate"):
            v = package.get(field)
            if v is not None and (not isinstance(v, str) or len(v) > 256 or any(ord(c) < 32 for c in v)):
                raise ValueError("Versione del pacchetto non valida.")
            row[field] = v
        size = package.get("download_bytes", package.get("size_bytes"))
        row["download_bytes"] = size if type(size) is int and size >= 0 else None
        result.append(row)
    return result


def format_bytes(size: object) -> str:
    if type(size) not in (int, float) or not 0 <= size <= 10**18 or not math.isfinite(size):
        return "—"
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{size:.0f} B"
        size /= 1024
    return "—"


def restart_info(value: object) -> dict:
    if not isinstance(value, dict):
        return {"level": "unknown", "required": None, "reasons": []}
    level = value.get("level", "unknown")
    if level not in RESTART_LEVELS:
        level = "unknown"
    reasons = value.get("reasons", [])
    if not isinstance(reasons, list):
        reasons = []
    return {"level": level, "required": True if value.get("required") is True else None,
            "reasons": [plain(x, 512) for x in reasons[:20]]}


def validate_progress(data: object) -> dict | None:
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return None
    phase = data.get("phase")
    if phase not in PHASES or data.get("type") not in ("phase", "progress"):
        return None
    percent = data.get("percent")
    if percent is not None:
        if (type(percent) not in (int, float) or not 0 <= percent <= 100 or not math.isfinite(percent)
                or data.get("source") != "APT::Status-Fd"
                or phase not in ("download", "install")):
            return None
    return {"phase": phase, "percent": percent, "message": plain(data.get("message"), 1024),
            "package": plain(data.get("package"), 200)}


class ProgressDecoder:
    """Accept real APT progress only; preserve unrelated stderr as bounded text."""
    def __init__(self):
        self.pending = bytearray()

    def feed(self, chunk: bytes, final: bool = False) -> tuple[list[dict], list[str]]:
        self.pending.extend(chunk)
        events, logs = [], []
        while b"\n" in self.pending:
            line, _, self.pending = self.pending.partition(b"\n")
            self._line(bytes(line), events, logs)
        if len(self.pending) > 65536:
            logs.append(self.pending[-8192:].decode("utf-8", "replace"))
            self.pending.clear()
        if final and self.pending:
            self._line(bytes(self.pending), events, logs)
            self.pending.clear()
        return events, logs

    @staticmethod
    def _line(line: bytes, events: list, logs: list):
        text = line.decode("utf-8", "replace").rstrip("\r")
        if text.startswith(PROGRESS_PREFIX):
            try:
                value = validate_progress(json.loads(text[len(PROGRESS_PREFIX):]))
            except (ValueError, TypeError):
                value = None
            if value is not None:
                events.append(value)
                return
        if text:
            logs.append(plain(text, 8192))
