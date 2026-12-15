import os
import shutil
import struct
import sys
from array import array
from types import SimpleNamespace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle.model import ItemDef
from kys.game.save import Save
from kys.game.types import (
    INT_MAX,
    ItemState,
    RoleState,
    can_finished_item,
    can_use_item,
    equip,
    get_finished_exp_for_item,
    level_up,
    limit,
    use_item,
)

GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))


def _role(**kwargs):
    role = RoleState(ID=1, Name="甲", Level=1, HP=100, MaxHP=100, MP=50,
                     MaxMP=50, IQ=100, ExpForItem=0)
    for key, value in kwargs.items():
        setattr(role, key, value)
    return role


def test_shared_item_exp_and_use_item_follow_cpp():
    item = ItemDef(ID=5, ItemType=2, MagicID=10, NeedExp=10, AddHP=20,
                   AddAttack=3, ChangeMPType=2, AddAttackTwice=1)
    role = _role(IQ=100, ExpForItem=25, HP=80, MaxHP=150)
    role.MagicID[0] = 10
    role.MagicLevel[0] = 200
    assert get_finished_exp_for_item(role, item) == 20
    use_item(role, item)
    assert role.HP == 100
    assert role.MaxHP == 150
    assert role.Attack == 3
    assert role.MPType == 2
    assert role.AttackTwice == 1
    assert role.MagicID[0] == 10 and role.MagicLevel[0] == 300
    assert role.ExpForItem == 5
    assert can_finished_item(role, item) is False
    assert can_use_item(role, item) is True

    item2 = ItemDef(ID=6, ItemType=2, MagicID=10, NeedExp=5)
    role.ExpForItem = 5
    assert get_finished_exp_for_item(role, item2) == 15
    assert can_use_item(role, item2) is True
    role.MagicLevel[0] = 900
    assert get_finished_exp_for_item(role, item2) == INT_MAX
    assert can_use_item(role, item2) is False


def test_shared_equip_switches_old_user_and_old_book():
    old_book = ItemState(ItemDef(ID=20, ItemType=2, User=2), user=2)
    new_book = ItemState(ItemDef(ID=21, ItemType=2, User=1), user=1)
    role1 = _role(ID=1, PracticeItem=21)
    role2 = _role(ID=2, PracticeItem=20)
    roles = {1: role1, 2: role2}
    items = {20: old_book, 21: new_book}
    equip(role2, new_book, roles.get, items.get)
    assert role2.PracticeItem == 21
    assert new_book.User == 2
    assert old_book.User == -1
    assert role1.PracticeItem == -1

    same = ItemState(ItemDef(ID=21, ItemType=2, User=2), user=2)
    role2_copy = _role(ID=2, PracticeItem=21)
    equip(role2_copy, same, lambda rid: role2_copy if rid == 2 else None, items.get)
    assert role2_copy.PracticeItem == 21


def test_shared_level_up_matches_cpp_sequence():
    class FixedRng:
        def __init__(self):
            self.values = [5, 4, 3, 2, 1, 0, 6, 5, 4, 3]

        def rand_int(self, n):
            value = self.values.pop(0)
            return value % n

    role = _role(Level=1, Exp=100, IncLife=2, PhysicalPower=10,
                 MaxHP=100, HP=80, MaxMP=50, MP=40, Attack=10, Speed=10,
                 Defence=10, Medicine=1, Fist=11)
    values = {
        "Level": 30, "Exp": 999999, "HP": 999, "MP": 999,
        "PhysicalPower": 100, "Poison": 100, "Attack": 100, "Defence": 100,
        "Speed": 100, "Medicine": 100, "UsePoison": 100,
        "Detoxification": 100, "AntiPoison": 100, "Fist": 100,
        "Sword": 100, "Knife": 100, "Unusual": 100, "HiddenWeapon": 100,
        "Knowledge": 100, "Morality": 100, "AttackWithPoison": 100,
        "Fame": 100, "IQ": 100,
    }
    level_up(role, FixedRng(), values, [50] * 30)
    assert role.Level == 2
    assert role.Exp == 50
    assert role.PhysicalPower == 100
    assert role.MaxHP == 100 + 2 * 3 + 5
    assert role.HP == role.MaxHP
    assert role.MaxMP == 50 + 20 + 4
    assert role.MP == role.MaxMP
    assert role.Attack == 10 + 3
    assert role.Medicine == 1 + 1 + 0
    assert role.Fist == 11 + 1 + 0


def test_arrange_bag_and_remove_compact_follow_cpp():
    save = Save(GAME)
    save.bag = [(5, 2), (-1, 0), (3, 1), (5, 3), (9, 1)]
    save.arrange_bag()
    assert save.bag[:3] == [(3, 1), (5, 5), (9, 1)]
    assert all(pair == (-1, 0) for pair in save.bag[3:])
    assert save.remove_item(5, 2)
    assert save.bag[:3] == [(3, 1), (5, 3), (9, 1)]
    save.bag = [(5, 2), (-1, 0)]
    save.add_item(5, -1)
    assert save.bag[:2] == [(5, 1), (-1, 0)]
    assert save.add_item(7, 2) == 0
    assert save.bag[:2] == [(5, 1), (7, 2)]


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_save_all_roundtrip_roles_items_story_layers(tmp_path):
    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    shutil.copy(os.path.join(GAME, "save", "0.zip"), game / "save" / "0.zip")
    save = Save(str(game))
    assert save.load(0)
    rid = next(iter(save.role_by_id))
    state = save.role_state(rid)
    state.HP = 17
    state.MaxHP = 77
    save.write_role_state(state)
    item_id = next(iter(save.item_rows))
    save.set_item_user(item_id, rid)
    story = {"flags": {"a": 1}, "done": ["x"]}
    save.story = story
    save.bag = [(item_id, 1)]
    save.submap_layers[0][0][0] = 321
    assert save.save_all(5)
    again = Save(str(game))
    assert again.load(5)
    assert int(again.role_by_id[rid]["HP"]) == 17
    assert int(again.role_by_id[rid]["MaxHP"]) == 77
    assert again.item_user(item_id) == rid
    assert again.story == story
    assert tuple(again.bag[0]) == (item_id, 1)
    assert int(again.submap_layers[0][0][0]) == 321


def _map_layer(tmp_path, name, values, divide=True):
    from kys.game.mainmap import MapLayer

    path = tmp_path / name
    if divide:
        raw = [v * 2 for v in values]
    else:
        raw = values
    path.write_bytes(struct.pack("<" + "h" * len(raw), *raw))
    return MapLayer(str(path), 8, divide=divide)


def test_mainmap_is_building_canwalk_and_entrance_condition(tmp_path):
    from kys.game.mainmap import MainMapScene

    scene = MainMapScene()
    count = 8 * 8
    earth = [0] * count
    earth[0] = 300
    building = [0] * count
    building[2 + 3 * 8] = 1
    bx = [0] * count
    by = [0] * count
    bx[4 + 4 * 8] = 2
    by[4 + 4 * 8] = 3
    scene.earth = _map_layer(tmp_path, "earth.bin", earth)
    scene.surface = _map_layer(tmp_path, "surface.bin", [0] * count)
    scene.building = _map_layer(tmp_path, "building.bin", building)
    scene.build_x = _map_layer(tmp_path, "bx.bin", bx, divide=False)
    scene.build_y = _map_layer(tmp_path, "by.bin", by, divide=False)
    scene.is_out_line = lambda x, y: not (0 <= x < 8 and 0 <= y < 8)
    assert scene.is_building(4, 4) is True
    assert scene.can_walk(4, 4) is False
    assert scene.can_walk(0, 0) is True

    class FakeSave:
        def __init__(self):
            self.base = SimpleNamespace(Team=[1, -1, -1, -1, -1, -1])
            self.role_by_id = {1: {"Speed": 69}}
            self.submaps = [{"ID": 7, "MainEntranceX1": 10, "MainEntranceY1": 20,
                             "MainEntranceX2": 11, "MainEntranceY2": 21,
                             "EntranceCondition": 2}]

        def submap_info(self, index):
            return self.submaps[index]

    scene.save = FakeSave()
    assert scene._can_enter(scene.save.submap_info(0)) is False
    scene.save.role_by_id[1]["Speed"] = 70
    assert scene._can_enter(scene.save.submap_info(0)) is True
    assert scene._check_entrance(10, 20, only_check=True) is True
    assert scene._check_entrance(12, 20, only_check=True) is False


def test_subscene_water_building_exact_cpp():
    from kys.game.npc import NpcDef, NpcStore
    from kys.game.subscene import SubScene

    class FakeSave:
        def __init__(self):
            self.info = {"ID": 70, "Name": "t", "EntranceX": 5, "EntranceY": 5}
            self.submap_layers = [[array("h", [0] * 4096) for _ in range(6)]]
            self.submap_layers[0][3] = array("h", [-1] * 4096)
            self.submap_events = [array("h", [0] * (200 * 11))]

        def submap_info(self, index):
            return self.info

    save = FakeSave()
    scene = SubScene(save, 0)
    scene.layers[0][1] = 179 * 2
    assert scene.is_water(1, 0) is True
    assert scene.can_walk(1, 0) is False
    scene.layers[0][1] = 0
    scene.layers[1][1] = 1
    assert scene.is_building(1, 0) is True
    assert scene.can_walk(1, 0) is False
    scene.layers[1][1] = 9999
    assert scene.is_building(1, 0) is False
    assert scene.can_walk(1, 0) is True
    store = NpcStore(save, 0)
    store.define(NpcDef(x=2, y=2, skin=1, cannot_walk=1))
    scene.npcs = store
    assert scene.can_walk(2, 2) is False
