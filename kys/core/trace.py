"""Lightweight JSONL behavior trace used for C++/Python parity diffing.

Enable with KYS_TRACE=/path/to/trace.jsonl.  When disabled record() is a no-op.
"""
from __future__ import annotations

import json
import os
import threading
import time


def _safe(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, dict):
        return {str(k): _safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value]
    if hasattr(value, "__dataclass_fields__"):
        return {name: _safe(getattr(value, name)) for name in value.__dataclass_fields__}
    return repr(value)


class TraceRecorder:
    def __init__(self):
        self.enabled = False
        self.path = ""
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._seq = 0
        self._started = time.time()

    def configure(self, path: str | None = None, enabled: bool | None = None):
        if path is None:
            path = os.environ.get("KYS_TRACE", "")
        self.path = str(path or "")
        if enabled is None:
            enabled = bool(self.path)
        self.enabled = bool(enabled)
        if self.path and self.enabled:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path, "w", encoding="utf-8"):
                pass
        return self

    def record(self, kind: str, **data):
        if not self.enabled:
            return
        with self._lock:
            self._seq += 1
            event = {"seq": self._seq, "kind": kind}
            for key, value in data.items():
                event[key] = _safe(value)
            self.events.append(event)
            if self.path:
                try:
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
                except OSError:
                    pass

    def clear(self):
        with self._lock:
            self.events.clear()
            self._seq = 0

    def dump(self, path: str | None = None):
        target = path or self.path
        if not target:
            return
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            for event in self.events:
                f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")


TRACE = TraceRecorder()


def configure(path: str | None = None, enabled: bool | None = None) -> TraceRecorder:
    return TRACE.configure(path, enabled)


def record(kind: str, **data):
    if TRACE.enabled:
        TRACE.record(kind, **data)


def snapshot_role(role) -> dict:
    return {
        "ID": int(getattr(role, "ID", 0)),
        "Name": str(getattr(role, "Name", "")),
        "Level": int(getattr(role, "Level", 0)),
        "Exp": int(getattr(role, "Exp", 0)),
        "HP": int(getattr(role, "HP", 0)),
        "MaxHP": int(getattr(role, "MaxHP", 0)),
        "MP": int(getattr(role, "MP", 0)),
        "MaxMP": int(getattr(role, "MaxMP", 0)),
        "MPType": int(getattr(role, "MPType", 0)),
        "Attack": int(getattr(role, "Attack", 0)),
        "Defence": int(getattr(role, "Defence", 0)),
        "Speed": int(getattr(role, "Speed", 0)),
        "PhysicalPower": int(getattr(role, "PhysicalPower", 0)),
        "Poison": int(getattr(role, "Poison", 0)),
        "ExpForItem": int(getattr(role, "ExpForItem", 0)),
        "Equip0": int(getattr(role, "Equip0", -1)),
        "Equip1": int(getattr(role, "Equip1", -1)),
        "PracticeItem": int(getattr(role, "PracticeItem", -1)),
        "EquipItem": int(getattr(role, "EquipItem", -1)),
        "MagicID": list(getattr(role, "MagicID", [])),
        "MagicLevel": list(getattr(role, "MagicLevel", [])),
        "EquipMagic": list(getattr(role, "EquipMagic", [])),
    }
