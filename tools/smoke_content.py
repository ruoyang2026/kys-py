"""Headless smoke: run every trigger script with a mock host."""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.framework.cifa import CifaVM
from kys.framework.script import ScriptVM

DATA = os.path.join(ROOT, "data")


class MockHost:
    def __init__(self):
        self.calls = []
        self.flags = {}

    def say(self, speaker="", text=""):
        self.calls.append(("say", speaker, text))

    def choice(self, options, *rest):
        self.calls.append(("choice", options, rest))
        return 0

    def enter_submap(self, submap_id):
        self.calls.append(("enter_submap", submap_id))

    def exit_submap(self):
        self.calls.append(("exit_submap",))

    def teleport(self, x, y):
        self.calls.append(("teleport", x, y))

    def give_item(self, item_id, count=1):
        self.calls.append(("give_item", item_id, count))

    def take_item(self, item_id, count=1):
        self.calls.append(("take_item", item_id, count))

    def add_team(self, role_id):
        self.calls.append(("add_team", role_id))

    def remove_team(self, role_id):
        self.calls.append(("remove_team", role_id))

    def battle(self, battle_id=0):
        self.calls.append(("battle", battle_id))

    def open_shop(self, shop_id=0):
        self.calls.append(("open_shop", shop_id))

    def wait(self, ms):
        self.calls.append(("wait", ms))

    def set_flag(self, name, value=1):
        self.flags[str(name)] = value
        return value

    def get_flag(self, name):
        return self.flags.get(str(name), 0)


def run_script(path: str, host: MockHost) -> str:
    if path.endswith(".json"):
        ScriptVM(json.load(open(path, encoding="utf-8")), host, host.flags).run()
        return "json"
    source = open(path, encoding="utf-8-sig").read()
    CifaVM(source, host, {}).run()
    return "cifa"


def main():
    triggers = json.load(open(os.path.join(DATA, "triggers.json"), encoding="utf-8"))
    errors = 0
    for trigger in triggers:
        script = trigger.get("script", "")
        path = None
        for ext in (".json", ".cifa"):
            candidate = os.path.join(DATA, "scripts", script + ext)
            if os.path.exists(candidate):
                path = candidate
                break
        if path is None:
            print(f"ERROR {trigger.get('id')}: script not found: {script}")
            errors += 1
            continue
        host = MockHost()
        try:
            kind = run_script(path, host)
            print(f"OK   {trigger.get('id')} [{kind}] calls={len(host.calls)} flags={host.flags}")
        except Exception as exc:
            print(f"ERROR {trigger.get('id')}: {exc}")
            errors += 1
    print(f"triggers={len(triggers)} errors={errors}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
