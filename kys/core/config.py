"""Ported from src/GameUtil.h, src/GameUtil.cpp, src/INIReader.*."""
from __future__ import annotations

import configparser
import os
import re


class Config:
    def __init__(self, path: str):
        self.path = path
        self._cp = configparser.RawConfigParser(interpolation=None)
        self._cp.optionxform = str.lower
        try:
            self._cp.read(path, encoding="utf-8")
        except Exception:
            pass
        self._pending: dict[tuple[str, str], str] = {}
        self._raw = ""
        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                self._raw = f.read()
        except Exception:
            self._raw = ""

    def get_int(self, section: str, key: str, default: int = 0) -> int:
        try:
            raw = self._cp.get(section, key)
        except Exception:
            return default
        try:
            return int(raw.strip(), 10)
        except Exception:
            return default

    def get_float(self, section: str, key: str, default: float = 0.0) -> float:
        try:
            raw = self._cp.get(section, key)
        except Exception:
            return default
        try:
            return float(raw.strip())
        except Exception:
            return default

    def get_str(self, section: str, key: str, default: str = "") -> str:
        try:
            return self._cp.get(section, key).strip()
        except Exception:
            return default

    def set(self, section: str, key: str, value):
        if not self._cp.has_section(section):
            self._cp.add_section(section)
        self._cp.set(section, key, str(value))
        self._pending[(str(section), str(key).lower())] = str(value)

    def _preserved_write(self) -> bool:
        if not self._raw:
            return False
        lines = self._raw.splitlines(keepends=True)
        pending = dict(self._pending)
        section = ""
        section_re = re.compile(r"^\s*\[([^\]]+)\]\s*$")
        kv_re = re.compile(r"^(\s*)([^=:#\s][^=:#]*?)(\s*=\s*)(.*?)(\r?\n?)$")
        out = []
        last_section_line = -1
        section_lines: dict[str, int] = {}
        for line in lines:
            stripped = line.rstrip("\r\n")
            m = section_re.match(stripped)
            if m:
                section = m.group(1).strip()
                section_lines[section.lower()] = len(out)
                out.append(line)
                continue
            m = kv_re.match(line)
            if m and section and not stripped.lstrip().startswith((";", "#")):
                pfx, key, eq, old_value, newline = m.groups()
                lookup = (section.lower(), key.strip().lower())
                if lookup in pending:
                    out.append(f"{pfx}{key}{eq}{pending.pop(lookup)}{newline}")
                    continue
            out.append(line)
        for (sec, key), value in pending.items():
            sec_l = sec.lower()
            if sec_l in section_lines:
                insert_at = len(out)
                for idx, line in enumerate(out[section_lines[sec_l] + 1:],
                                          start=section_lines[sec_l] + 1):
                    stripped = line.strip()
                    if stripped.startswith("["):
                        insert_at = idx
                        break
                else:
                    insert_at = len(out)
                    if insert_at > 0 and not out[insert_at - 1].endswith(("\n", "\r")):
                        out[insert_at - 1] += "\n"
                if insert_at > 0 and out[insert_at - 1].strip() == "":
                    pass
                out.insert(insert_at, f"{key} = {value}\n")
                for k in list(section_lines):
                    if section_lines[k] >= insert_at:
                        section_lines[k] += 1
                section_lines[sec_l] = section_lines[sec_l]
            else:
                if out and not out[-1].endswith(("\n", "\r")):
                    out[-1] += "\n"
                out.append(f"[{sec}]\n{key} = {value}\n")
                section_lines[sec_l] = len(out) - 2
        try:
            with open(self.path, "w", encoding="utf-8", newline="") as f:
                f.writelines(out)
            self._raw = "".join(out)
            return True
        except Exception:
            return False

    def save(self):
        if self._preserved_write():
            self._pending.clear()
            return True
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                self._cp.write(f)
            self._pending.clear()
            return True
        except Exception:
            return False


class GameUtil:
    _inst: "GameUtil | None" = None
    _path = ""

    def __init__(self):
        self.config = Config(os.path.join(GameUtil._path, "config", "kysmod.ini"))

    @classmethod
    def init(cls, path: str) -> "GameUtil":
        if not path.endswith(("/", "\\")):
            path += "/"
        cls._path = path
        cls._inst = cls()
        return cls._inst

    @classmethod
    def get_instance(cls) -> "GameUtil":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    @staticmethod
    def PATH() -> str:
        return GameUtil._path

    @staticmethod
    def VERSION() -> str:
        return ""

    def get_int(self, section: str, key: str, default: int = 0) -> int:
        return self.config.get_int(section, key, default)

    def get_float(self, section: str, key: str, default: float = 0.0) -> float:
        return self.config.get_float(section, key, default)

    def get_str(self, section: str, key: str, default: str = "") -> str:
        return self.config.get_str(section, key, default)


def clamp(current, min_value, max_value):
    if current < min_value:
        current = min_value
    if current > max_value:
        current = max_value
    return current


def sign(v: int) -> int:
    if v > 0:
        return 1
    if v < 0:
        return -1
    return 0
