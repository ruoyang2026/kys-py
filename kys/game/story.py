"""Story trigger registry + script runner (data-driven, isolated)."""
from __future__ import annotations

import json
import os

from ..framework.script import ScriptVM

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")


class StoryManager:
    _inst: "StoryManager | None" = None

    def __init__(self):
        self.save = None
        self.main_scene = None
        self.flags: dict = {}
        self.triggers: list = []
        self.done: set = set()
        self.loaded = False

    @classmethod
    def instance(cls) -> "StoryManager":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def init(self, save, main_scene):
        if save is not None and save is not self.save:
            self.flags = dict(save.story.get("flags", {}))
            self.done = set(save.story.get("done", []))
        self.save = save
        self.main_scene = main_scene
        if not self.loaded:
            self._load()

    def _persist(self):
        if self.save is None:
            return
        self.save.story = {"flags": self.flags, "done": sorted(self.done)}
        self.save.write(self.save.slot, base=self.save.base, bag=self.save.bag,
                        story=self.save.story)

    def _load(self):
        self.loaded = True
        path = os.path.join(DATA, "triggers.json")
        if not os.path.exists(path):
            return
        try:
            self.triggers = json.load(open(path, encoding="utf-8"))
        except Exception:
            self.triggers = []

    def _host(self, sub_scene=None):
        from .script_host import GameScriptHost

        return GameScriptHost(self.save, self.main_scene, sub_scene, self.flags)

    def run_script(self, script_id: str, sub_scene=None) -> bool:
        base = os.path.join(DATA, "scripts", script_id)
        if os.path.exists(base + ".json"):
            data = json.load(open(base + ".json", encoding="utf-8"))
            ScriptVM(data, self._host(sub_scene), self.flags).run()
            return True
        if os.path.exists(base + ".cifa"):
            from ..framework.cifa import CifaVM

            source = open(base + ".cifa", encoding="utf-8-sig").read()
            CifaVM(source, self._host(sub_scene), {}).run()
            return True
        return False

    def _fire(self, trigger: dict, sub_scene=None):
        if os.environ.get("KYS_NO_STORY"):
            return
        key = trigger.get("id", "")
        if trigger.get("once", False) and key in self.done:
            return
        if self.run_script(trigger.get("script", ""), sub_scene) and trigger.get("once", False):
            self.done.add(key)
        self._persist()

    def on_submap_enter(self, sub_scene):
        submap_id = int(sub_scene.info.get("ID", -1))
        for trigger in self.triggers:
            area = trigger.get("map", {})
            if area.get("type") != "submap" or int(area.get("id", -1)) != submap_id:
                continue
            if trigger.get("trigger", "enter") == "enter":
                self._fire(trigger, sub_scene)

    def on_main_cell(self, main_scene):
        x, y = main_scene.man_x, main_scene.man_y
        for trigger in self.triggers:
            area = trigger.get("map", {})
            if area.get("type") != "main":
                continue
            if [x, y] in trigger.get("cells", []):
                self._fire(trigger)

    def on_main_interact(self, main_scene):
        x, y = main_scene.man_x, main_scene.man_y
        for trigger in self.triggers:
            area = trigger.get("map", {})
            if area.get("type") != "main":
                continue
            if trigger.get("trigger") != "interact":
                continue
            if [x, y] in trigger.get("cells", []):
                self._fire(trigger)
