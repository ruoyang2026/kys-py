import os
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.core import events
from kys.game.battle.model import ItemDef, MagicDef
from kys.game.types import ItemState, RoleState
from kys.game.ui import ItemPanel, TeamMenu, TeamPanel


class FakeSave:
    def __init__(self, team=None, roles=None, items=None, magics=None, bag=None):
        self.slot = 3
        self.base = SimpleNamespace(Team=list(team or [1, 2, -1, -1, -1, -1]),
                                    MainMapX=10, MainMapY=20)
        self.role_by_id = roles or {}
        self.items = items or {}
        self.magics = magics or {}
        self.bag = list(bag or [])
        self.saved = []
        self.story = {}
        self.item_users = {iid: int(item.User) for iid, item in self.items.items()}

    def role_state(self, rid):
        row = self.role_by_id.get(int(rid))
        return RoleState.from_row(row) if row is not None else None

    def write_role_state(self, role):
        row = self.role_by_id.get(int(role.ID))
        if row is not None:
            role.to_row(row)

    def item_def(self, iid):
        return self.items.get(int(iid))

    def magic_def(self, mid):
        return self.magics.get(int(mid))

    def item_user(self, iid):
        if int(iid) in self.item_users:
            return int(self.item_users[int(iid)])
        return int(self.items[int(iid)].User)

    def set_item_user(self, iid, user):
        self.item_users[int(iid)] = int(user)

    def bag_count(self, iid):
        return sum(c for i, c in self.bag if int(i) == int(iid))

    def remove_item(self, iid, count=1):
        left = count
        for n, (i, c) in enumerate(self.bag):
            if int(i) == int(iid):
                take = min(left, int(c))
                rest = int(c) - take
                self.bag[n] = (int(iid), rest) if rest > 0 else (-1, 0)
                left -= take
                if left <= 0:
                    break
        self.bag.sort(key=lambda pair: (pair[0] < 0, pair[0]))
        return left <= 0

    def save_all(self, slot, story=None):
        self.saved.append(("all", slot))


def _role_rows():
    base = {"ID": 1, "Name": "甲", "HeadID": 1, "Level": 1, "HP": 50,
            "MaxHP": 100, "MP": 10, "MaxMP": 20, "Fist": 20, "IQ": 100,
            "Speed": 80, "Equip0": -1, "Equip1": -1, "PracticeItem": -1}
    row2 = dict(base, ID=2, Name="乙", Fist=5, Speed=10)
    return {1: base, 2: row2}


def test_team_menu_filters_equipment_and_marks_equipped():
    rows = _role_rows()
    rows[1]["Equip0"] = 50
    sword = ItemDef(ID=50, Name="剑", ItemType=1, EquipType=0, NeedFist=10)
    save = FakeSave(roles=rows, items={50: sword})
    menu = TeamMenu(save, sword, mode=0)
    assert [e["rid"] for e in menu.entries] == [1]
    assert menu.entries[0]["text"] == "使用中"
    menu.handle_key(events.K_RETURN)
    assert menu.done and menu.role_id == 1

    rows[2]["Fist"] = 30
    menu2 = TeamMenu(save, sword, mode=0)
    assert [e["rid"] for e in menu2.entries] == [1, 2]
    assert menu2.entries[1]["text"] == ""


def test_team_menu_medicine_lists_all_and_selects_target():
    rows = _role_rows()
    pill = ItemDef(ID=60, Name="药", ItemType=3)
    save = FakeSave(roles=rows, items={60: pill})
    menu = TeamMenu(save, pill, mode=0)
    assert [e["rid"] for e in menu.entries] == [1, 2]
    menu.handle_key(events.K_RIGHT)
    menu.handle_key(events.K_RETURN)
    assert menu.role_id == 2


def test_team_menu_multi_select_force_main_and_confirm():
    rows = _role_rows()
    save = FakeSave(roles=rows)
    menu = TeamMenu(save, None, mode=1, force_main=True)
    assert 1 in menu.selected
    menu.handle_key(events.K_RIGHT)
    menu.handle_key(events.K_RETURN)
    assert menu.selected == {1, 2}
    menu.handle_key(ord("o"))
    assert menu.done and menu.role_ids == [1, 2]

    menu2 = TeamMenu(save, None, mode=1, force_main=True)
    menu2.handle_key(ord("a"))
    assert menu2.selected == {1, 2}
    menu2.handle_key(ord("a"))
    assert menu2.selected == set()


def test_item_detail_categories_follow_cpp():
    magic_attack = MagicDef(ID=10, Name="拳", MagicType=1, HurtType=0)
    magic_other = MagicDef(ID=11, Name="内", MagicType=1, HurtType=1)
    rows = _role_rows()
    save = FakeSave(roles=rows, magics={10: magic_attack, 11: magic_other})
    panel = object.__new__(ItemPanel)
    panel.save = save
    cases = [
        (ItemDef(ID=1, ItemType=0), 0),
        (ItemDef(ID=2, ItemType=1, EquipType=0), 1),
        (ItemDef(ID=3, ItemType=1, EquipType=1), 2),
        (ItemDef(ID=4, ItemType=3), 3),
        (ItemDef(ID=5, ItemType=4), 4),
        (ItemDef(ID=6, ItemType=2, MagicID=10), 5),
        (ItemDef(ID=7, ItemType=2, MagicID=11), 9),
        (ItemDef(ID=8, ItemType=2, MagicID=999), 9),
    ]
    for item, expected in cases:
        assert panel.get_item_detail_type(item) == expected


def test_item_panel_grid_paging_and_category_filter():
    rows = _role_rows()
    items = {}
    bag = []
    for n in range(25):
        iid = 100 + n
        items[iid] = ItemDef(ID=iid, Name=f"药{n}", ItemType=3)
        bag.append((iid, 1))
    save = FakeSave(roles=rows, items=items, bag=bag)
    panel = object.__new__(ItemPanel)
    panel.save = save
    panel.slot = 3
    panel.role_id = None
    panel.focus = 0
    panel.active_child = 0
    panel.leftup_index = 0
    panel.max_leftup = 0
    panel.category = 3
    panel.available = []
    panel.current_item = None
    panel.current_state = None
    panel.chooser = None
    panel.message = ""
    panel.used_item_id = None
    panel.force_item_type = set()
    panel._check_current_item()
    assert len(panel.available) == 25
    assert panel.leftup_index == 0
    assert panel.current_item.ID == 100
    for _ in range(7):
        panel.move_item_cursor("right")
    assert panel.active_child == 7
    for _ in range(6):
        panel.move_item_cursor("down")
    assert panel.leftup_index == 7
    assert panel.max_leftup == 7
    assert panel.current_item is not None

    panel.category = 0
    panel._check_current_item()
    assert panel.available == []
    assert panel.current_item is None


def test_item_panel_uses_medicine_through_target_role():
    rows = _role_rows()
    rows[2]["HP"] = 30
    pill = ItemDef(ID=60, Name="药", ItemType=3, AddHP=25)
    save = FakeSave(roles=rows, items={60: pill}, bag=[(60, 2)])
    panel = object.__new__(ItemPanel)
    panel.save = save
    panel.slot = 3
    panel.force_item_type = set()
    panel.category = 3
    panel.leftup_index = 0
    panel.max_leftup = 0
    panel.active_child = 0
    panel.role_id = None
    panel.available = []
    panel.current_item = pill
    panel.current_state = ItemState(pill, user=-1)
    panel.chooser = None
    panel.message = ""
    panel.used_item_id = None
    panel.focus = 1
    assert panel._apply_to_role(2)
    assert rows[2]["HP"] == 55
    assert save.bag_count(60) == 1


def test_item_panel_equips_through_target_role():
    rows = _role_rows()
    sword = ItemDef(ID=50, Name="剑", ItemType=1, EquipType=0, NeedFist=10)
    old = ItemDef(ID=51, Name="旧剑", ItemType=1, EquipType=0, User=2)
    save = FakeSave(roles=rows, items={50: sword, 51: old},
                    bag=[(50, 1), (51, 1)])
    rows[2]["Equip0"] = 51
    rows[2]["Fist"] = 30
    panel = object.__new__(ItemPanel)
    panel.save = save
    panel.slot = 3
    panel.force_item_type = set()
    panel.category = 1
    panel.leftup_index = 0
    panel.max_leftup = 0
    panel.active_child = 0
    panel.role_id = None
    panel.available = []
    panel.current_item = None
    panel.current_state = None
    panel.chooser = None
    panel.message = ""
    panel.used_item_id = None
    panel.focus = 1
    panel._check_current_item()
    # first weapon in bag order is item 50
    assert panel.current_item.ID == 50
    assert panel._apply_to_role(2)
    assert rows[2]["Equip0"] == 50
    assert rows[2]["Equip1"] == -1
    assert save.item_user(50) == 2
    assert save.item_user(51) == -1


def test_team_panel_swaps_and_removes_members():
    rows = _role_rows()
    save = FakeSave(team=[1, 2, -1, -1, -1, -1], roles=rows)
    panel = object.__new__(TeamPanel)
    panel.save = save
    panel.slot = 1
    panel.message = ""
    assert panel.handle_key(events.K_LEFT)
    assert list(save.base.Team[:2]) == [2, 1]
    assert panel.slot == 0
    assert save.saved
    panel.slot = 1
    assert panel.handle_key(events.K_DELETE)
    assert list(save.base.Team[:2]) == [2, -1]
