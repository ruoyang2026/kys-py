import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.framework.script import ScriptVM


class FakeHost:
    def __init__(self, choice_result=0):
        self.calls = []
        self.choice_result = choice_result

    def say(self, speaker, text):
        self.calls.append(("say", speaker, text))

    def choice(self, options):
        self.calls.append(("choice", tuple(options)))
        return self.choice_result

    def enter_submap(self, submap_id):
        self.calls.append(("enter_submap", submap_id))

    def exit_submap(self):
        self.calls.append(("exit_submap",))

    def teleport(self, x, y):
        self.calls.append(("teleport", x, y))

    def give_item(self, item_id, count):
        self.calls.append(("give_item", item_id, count))

    def take_item(self, item_id, count):
        self.calls.append(("take_item", item_id, count))

    def add_team(self, role_id):
        self.calls.append(("add_team", role_id))

    def remove_team(self, role_id):
        self.calls.append(("remove_team", role_id))

    def wait(self, ms):
        self.calls.append(("wait", ms))


def test_vm_flow_and_flags():
    data = {
        "nodes": [
            {"op": "set_flag", "name": "intro", "value": 1},
            {"op": "if_flag", "name": "intro", "value": 0, "label": "skip"},
            {"op": "say", "speaker": "A", "text": "should not print"},
            {"op": "label", "name": "skip"},
            {"op": "say", "speaker": "A", "text": "hello"},
            {"op": "give_item", "item": 5, "count": 2},
            {"op": "end"},
            {"op": "say", "speaker": "A", "text": "after end"},
        ]
    }
    host = FakeHost()
    state = {}
    ScriptVM(data, host, state).run()
    assert state["intro"] == 1
    assert host.calls == [("say", "A", "hello"), ("give_item", 5, 2)]


def test_vm_choice_branch():
    data = {
        "nodes": [
            {"op": "choice", "options": [
                {"text": "yes", "label": "yes"},
                {"text": "no", "label": "no"},
            ]},
            {"op": "label", "name": "yes"},
            {"op": "say", "speaker": "A", "text": "picked yes"},
            {"op": "jump", "label": "end"},
            {"op": "label", "name": "no"},
            {"op": "say", "speaker": "A", "text": "picked no"},
            {"op": "label", "name": "end"},
            {"op": "end"},
        ]
    }
    host = FakeHost(choice_result=1)
    ScriptVM(data, host, {}).run()
    assert ("say", "A", "picked no") in host.calls
    assert ("say", "A", "picked yes") not in host.calls


def test_vm_battle_and_shop_stubs():
    data = {"nodes": [
        {"op": "battle", "id": 1},
        {"op": "open_shop", "shop": 2},
        {"op": "end"},
    ]}
    host = FakeHost()
    host.battle = lambda battle_id=0: host.calls.append(("battle", battle_id))
    host.open_shop = lambda shop_id=0: host.calls.append(("open_shop", shop_id))
    ScriptVM(data, host, {}).run()
    assert host.calls == [("battle", 1), ("open_shop", 2)]
