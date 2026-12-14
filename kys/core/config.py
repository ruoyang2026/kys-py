"""Ported from src/GameUtil.h, src/GameUtil.cpp, src/INIReader.*."""
from __future__ import annotations

import configparser
import os


class Config:
    def __init__(self, path: str):
        self.path = path
        self._cp = configparser.RawConfigParser(interpolation=None)
        self._cp.optionxform = str.lower
        try:
            self._cp.read(path, encoding="utf-8")
        except Exception:
            pass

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

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                self._cp.write(f)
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
