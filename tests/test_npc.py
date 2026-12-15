import os
import sys
from array import array
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.npc import (
    NpcDef,
    NpcInteraction,
    NpcRenderer,
    NpcStore,
    facing_cell,
)
from kys.game.story import StoryManager


class FakeSave:
    def __init__(self, submap_id=70):
        self.info = {"ID": submap_id, "Name": "测试场景", "EntranceX": 5, "EntranceY": 5}
        self.submap_layers = [[array("h", [0] * 4096) for _ in range(6)]]
        self.submap_layers[0][3] = array("h", [-1] * 4096)
        self.submap_events = [array("h", [0] * (200 * 11))]

    def submap_info(self, index):
        return self.info


def test_npc_store_define_render_and_collision_are_separated():
    save = FakeSave()
    store = NpcStore(save, 0)
    npc = store.define(NpcDef(x=10, y=12, skin=102, cannot_walk=0,
                             event1=0, event2=0, event3=0))
    assert npc.slot == 0
    assert store.event_slot_at(10, 12) == 0
    assert store.event_slot_at(11, 12) is None
    inst = store.npc_at_cell(10, 12)
    assert inst is not None
    assert inst.current_pic == 102
    assert inst.event1 == 0 and inst.event2 == 0 and inst.event3 == 0
    assert store.is_blocked_at(10, 12) is False

    renderer = NpcRenderer(store)
    vis = renderer.visible_at(10, 12)
    assert vis is not None
    assert renderer.texture_for(vis) == ("smap", 51)
    assert [n.slot for n in renderer.visible_npcs()] == [0]

    store.set_block(0, 1)
    assert store.is_blocked_at(10, 12) is True
    store.set_block(0, 0)
    assert store.is_blocked_at(10, 12) is False

    moved = store.move(0, 20, 21)
    assert moved.x == 20 and moved.y == 21
    assert store.event_slot_at(10, 12) is None
    assert store.event_slot_at(20, 21) == 0
    store.set_pic(0, 200)
    inst2 = store.npc_at_cell(20, 21)
    assert inst2.current_pic == 200
    assert renderer.texture_for(inst2) == ("smap", 100)


def test_npc_animation_and_slot_allocation():
    save = FakeSave()
    store = NpcStore(save, 0)
    n1 = store.define(NpcDef(x=1, y=1, skin=10, begin_pic=10, end_pic=14,
                             pic_delay=1))
    n2 = store.define(NpcDef(x=2, y=2, skin=20))
    assert n1.slot == 0 and n2.slot == 1
    store.init_animations()
    assert store.npc_at_cell(1, 1).current_pic == 12
    seen = []
    for _ in range(5):
        seen.append(store.npc_at_cell(1, 1).current_pic)
        store.update_animations()
    assert seen == [12, 13, 14, 10, 11]
    store.set_anim(1, 30, 32, 2)
    assert store.npc_at_cell(2, 2).current_pic == 30
    store.set_pic(1, 40)
    inst = store.npc_at_cell(2, 2)
    assert inst.current_pic == 40
    assert inst.begin_pic == 40 and inst.end_pic == 40


def test_npc_interaction_only_fires_positive_events():
    save = FakeSave()
    store = NpcStore(save, 0)
    store.define(NpcDef(x=5, y=5, skin=30, cannot_walk=1))
    calls = []
    interaction = NpcInteraction(
        store, lambda kind, eid, npc, item=-1: calls.append(
            (kind, eid, npc.slot, npc.x, npc.y, item)) or True)
    assert facing_cell(5, 6, 0) == (5, 5)
    assert facing_cell(5, 5, 4) == (5, 5)
    assert interaction.check_enter(5, 6, 0) is False
    assert interaction.check_item(5, 6, 0, 9) is False
    assert interaction.check_pass(5, 5) is False
    assert calls == []

    store.set_events(0, 101, 102, 103)
    assert interaction.check_enter(5, 6, 0) is True
    assert interaction.check_item(5, 6, 0, 9) is True
    assert interaction.check_pass(5, 5) is True
    assert calls == [
        ("interact", 101, 0, 5, 5, -1),
        ("use_item", 102, 0, 5, 5, 9),
        ("pass", 103, 0, 5, 5, -1),
    ]


def test_skin_resolution_for_future_custom_npcs():
    save = FakeSave()
    store = NpcStore(save, 0)
    renderer = NpcRenderer(store, skin_resolver=lambda s: ("npc_skin", 7))
    from kys.game.npc import NpcInstance
    inst = NpcInstance(slot=0, map_id=70, x=1, y=1, current_pic=100,
                       begin_pic=100, end_pic=100, pic_delay=0,
                       cannot_walk=0, event1=0, event2=0, event3=0,
                       skin="hero_a")
    assert renderer.texture_for(inst) == ("npc_skin", 7)
    inst2 = NpcInstance(slot=0, map_id=70, x=1, y=1, current_pic=100,
                        begin_pic=100, end_pic=100, pic_delay=0,
                        cannot_walk=0, event1=0, event2=0, event3=0,
                        skin="head:12")
    renderer2 = NpcRenderer(store)
    assert renderer2.texture_for(inst2) == ("head", 12)
    assert renderer2.texture_for(inst) is None


def test_subscene_collision_uses_npc_store_without_rendering():
    from kys.game.subscene import SubScene

    save = FakeSave()
    store = NpcStore(save, 0)
    store.define(NpcDef(x=5, y=5, skin=30, cannot_walk=1))
    scene = SubScene(save, 0)
    assert scene.can_walk(5, 5) is False
    scene.npcs.set_block(0, 0)
    assert scene.can_walk(5, 5) is True
    assert scene.npc_renderer.visible_at(5, 5) is not None


def test_story_manager_dispatches_submap_event_without_new_cifa(monkeypatch):
    monkeypatch.delenv("KYS_NO_STORY", raising=False)
    sm = StoryManager()
    sm.save = None
    sm.loaded = True
    sm.done = set()
    calls = []

    def fake_run_script(script_id, sub_scene=None):
        calls.append((script_id, sub_scene))
        return script_id in ("base/npc1", "base/npc2")

    sm.run_script = fake_run_script
    sm.triggers = [
        {"id": "npc1", "map": {"type": "submap", "id": 70},
         "trigger": "interact", "event_id": 101, "script": "base/npc1"},
        {"id": "npc2", "map": {"type": "submap", "id": 70},
         "trigger": "use_item", "event_id": 102, "item": 9,
         "script": "base/npc2"},
    ]
    scene = SimpleNamespace(info={"ID": 70})
    assert sm.on_submap_event(scene, "interact", 101, 0, 5, 5) is True
    assert calls == [("base/npc1", scene)]
    assert sm.on_submap_event(scene, "use_item", 102, 0, 5, 5, 9) is True
    assert calls[-1] == ("base/npc2", scene)
    assert sm.on_submap_event(scene, "use_item", 102, 0, 5, 5, 8) is False
    assert sm.on_submap_event(scene, "pass", 999, 0, 5, 5) is False

    sm.triggers = []
    calls.clear()
    sm.run_script = lambda sid, sub_scene=None: (calls.append(sid) or sid == "base/event_555")
    assert sm.on_submap_event(scene, "interact", 555, 0, 1, 1) is True
    assert calls == ["base/event_555"]
