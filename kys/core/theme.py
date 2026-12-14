"""Theme (asset pack) definition. Replaces art without touching game code."""
from __future__ import annotations

import json
import os


class Theme:
    def __init__(self, path: str | None = None, game_dir: str = ""):
        self.path = path
        self.base = os.path.dirname(os.path.abspath(path)) if path else ""
        self.game_dir = game_dir
        data = {}
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        self.raw = data
        self.name = data.get("name", "default")
        self.scale = float(data.get("scale", 1))
        self.ui = data.get("ui", {"width": 1280, "height": 720})
        self.world = data.get("world", {"width": self.ui.get("width", 1280),
                                        "height": self.ui.get("height", 720)})
        resource_root = data.get("resource_root", "{game}/resource")
        self.resource_root = self._resolve(resource_root)
        self.groups = data.get("groups", {})
        self.aliases = data.get("aliases", {})
        self.audio = data.get("audio", {})
        font = data.get("font", {})
        self.font_main = self._resolve(font.get("main", "{game}/font/chinese.ttf"))
        self.font_fallback = self._resolve(font.get("fallback", "{game}/font/english.ttf"))

    def _resolve(self, p: str) -> str:
        p = p.replace("{game}", self.game_dir)
        if not p:
            return ""
        if os.path.isabs(p):
            return os.path.normpath(p)
        return os.path.normpath(os.path.join(self.base, p))

    def group_location(self, name: str):
        entry = self.groups.get(name)
        if entry is None:
            return os.path.join(self.resource_root, name), self.scale, True
        if isinstance(entry, str):
            return self._resolve(entry), self.scale, True
        path = self._resolve(entry.get("path", os.path.join(self.resource_root, name)))
        scale = float(entry.get("scale", self.scale))
        allow_zip = bool(entry.get("zip", True))
        return path, scale, allow_zip

    def group_scale(self, name: str) -> float:
        return self.group_location(name)[1]

    def alias(self, key: str):
        v = self.aliases.get(key)
        if not v:
            return None
        return v[0], int(v[1])

    def audio_path(self, key: str) -> str:
        p = self.audio.get(key)
        return self._resolve(p) if p else ""

    def reload(self) -> "Theme":
        return Theme(self.path, self.game_dir)
