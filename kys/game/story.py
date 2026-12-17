"""Story trigger registry + script runner (data-driven, isolated)."""
from __future__ import annotations

import json
import os

from ..framework.script import ScriptVM

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
REPO_CIFA_DIR = os.path.join(DATA, "script", "event-cifa")
REPO_TALK_FILE = os.path.join(DATA, "resource", "talkutf8.txt")


class StoryManager:
    _inst: "StoryManager | None" = None

    def __init__(self):
        self.save = None
        self.main_scene = None
        self.flags: dict = {}
        self.triggers: list = []
        self.done: set = set()
        self.loaded = False
        self._kdef_events = None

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
        slot = self.save.slot if self.save.slot >= 0 else 0
        if slot <= 0:
            # Slot 0 is the new-game template; never overwrite it with story progress.
            return
        saver = getattr(self.save, "save_all", None)
        if callable(saver):
            saver(slot, story=self.save.story)
        else:
            self.save.write(slot, base=self.save.base, bag=self.save.bag,
                            roles=getattr(self.save, "role_list", None),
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

    @staticmethod
    def _read_text(path: str) -> str:
        data = open(path, "rb").read()
        for encoding in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="replace")

    def _host(self, sub_scene=None, context: dict | None = None):
        from .script_host import GameScriptHost

        host = GameScriptHost(self.save, self.main_scene, sub_scene, self.flags)
        if context:
            for key, value in context.items():
                setattr(host, key, value)
        return host

    def run_script(self, script_id: str, sub_scene=None) -> bool:
        base = os.path.join(DATA, "scripts", script_id)
        if os.path.exists(base + ".json"):
            data = json.load(open(base + ".json", encoding="utf-8"))
            ScriptVM(data, self._host(sub_scene), self.flags).run()
            return True
        if os.path.exists(base + ".cifa"):
            from ..framework.cifa import CifaVM

            source = self._read_text(base + ".cifa")
            CifaVM(source, self._host(sub_scene), {}).run()
            return True
        if os.path.isabs(script_id) and os.path.exists(script_id):
            from ..framework.cifa import CifaVM

            source = self._read_text(script_id)
            CifaVM(source, self._host(sub_scene), {}).run()
            return True
        return False

    def run_cifa_file(self, path: str, sub_scene=None, context: dict | None = None) -> bool:
        if not path or not os.path.exists(path):
            return False
        from ..framework.cifa import CifaVM

        source = self._read_text(path)
        host = self._host(sub_scene, context)
        try:
            CifaVM(source, host, {}).run()
        finally:
            if sub_scene is not None and hasattr(sub_scene, "force_man_pic"):
                sub_scene.force_man_pic = -1
        return True

    def find_event_cifa(self, event_id: int):
        roots = [REPO_CIFA_DIR]
        try:
            from ..core.config import GameUtil

            roots.append(os.path.join(GameUtil.PATH(), "script", "event-cifa"))
        except Exception:
            pass
        for root in roots:
            for ext in (".cifa", ".c"):
                path = os.path.join(root, f"{int(event_id)}{ext}")
                if os.path.exists(path):
                    return path
        return None

    def _fire(self, trigger: dict, sub_scene=None) -> bool:
        if os.environ.get("KYS_NO_STORY"):
            return False
        key = trigger.get("id", "")
        if trigger.get("once", False) and key in self.done:
            return False
        ran = self.run_script(trigger.get("script", ""), sub_scene)
        if ran and trigger.get("once", False):
            self.done.add(key)
        self._persist()
        return bool(ran)

    def on_submap_event(self, sub_scene, kind: str, event_id: int,
                        event_slot: int, x: int, y: int,
                        item_id: int = -1) -> bool:
        if os.environ.get("KYS_NO_STORY"):
            return False
        if sub_scene is None:
            return False
        submap_id = int(getattr(sub_scene, "info", {}).get("ID", -1))
        for trigger in self.triggers:
            area = trigger.get("map", {})
            if area.get("type") != "submap" or int(area.get("id", -1)) != submap_id:
                continue
            trigger_kind = trigger.get("trigger", "enter")
            if trigger_kind not in (kind, "event"):
                continue
            if "event_id" in trigger and int(trigger.get("event_id", -1)) != int(event_id):
                continue
            if "slot" in trigger and int(trigger.get("slot", -1)) != int(event_slot):
                continue
            if "cell" in trigger and list(trigger.get("cell", [])) != [x, y]:
                continue
            if "cells" in trigger and [x, y] not in trigger.get("cells", []):
                continue
            if kind == "use_item" and "item" in trigger:
                if int(trigger.get("item", -1)) != int(item_id):
                    continue
            if self._fire(trigger, sub_scene):
                return True
        for script_id in (f"base/event_{event_id}", f"event_{event_id}", str(event_id)):
            if self.run_script(script_id, sub_scene):
                self._persist()
                return True
        path = self.find_event_cifa(event_id) if self.save is not None else None
        if path:
            ctx = {
                "current_submap_id": submap_id,
                "current_event_index": int(event_slot),
                "current_event_x": int(x),
                "current_event_y": int(y),
                "current_item_id": int(item_id),
            }
            if self.run_cifa_file(path, sub_scene, ctx):
                self._persist()
                return True
        if self.save is not None and self.run_kdef_event(event_id, sub_scene, {
            "current_submap_id": submap_id,
            "current_event_index": int(event_slot),
            "current_event_x": int(x),
            "current_event_y": int(y),
            "current_item_id": int(item_id),
        }):
            self._persist()
            return True
        return False

    def run_kdef_event(self, event_id: int, sub_scene=None, context: dict | None = None) -> bool:
        try:
            from ..core.config import GameUtil
            from .event_kdef import load_kdef, run_event

            if self._kdef_events is None:
                self._kdef_events = load_kdef(GameUtil.PATH())
            if not (0 <= int(event_id) < len(self._kdef_events)):
                return False
            code = self._kdef_events[int(event_id)]
            if not code:
                return False
            host = self._host(sub_scene, context)
            return bool(run_event(host, code, int(event_id)))
        except Exception:
            return False

    def call_leave_event(self, role_id: int) -> bool:
        if os.environ.get("KYS_NO_STORY"):
            return False
        role_id = int(role_id)
        ran = False
        for trigger in self.triggers:
            if trigger.get("trigger") != "leave":
                continue
            if "role" in trigger:
                try:
                    if int(trigger.get("role")) != role_id:
                        continue
                except (TypeError, ValueError):
                    continue
            if "map" in trigger:
                area = trigger.get("map") or {}
                if area.get("type") == "submap" and self.main_scene is None:
                    pass
            script = trigger.get("script", "")
            if script and self.run_script(script, None):
                ran = True
        if ran and self.save is not None:
            try:
                self._persist()
            except Exception:
                pass
        return ran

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
