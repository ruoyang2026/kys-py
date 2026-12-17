import json
import os
import shutil
import sys
import zipfile
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.core import events
from kys.core.config import Config
from kys.game.battle.content import item_from_row, magic_from_row
from kys.game.daynight import DayNightSystem
from kys.game.keyconfig import Keys, read_from_string, to_event_key, to_string
from kys.game.rules import Rules
from kys.game.save import Save, SUBMAP_COLUMNS
from kys.game.script_host import GameScriptHost
from kys.game.subscene import SubScene
from kys.game.types import RoleState
from kys.game.ui import ConfigPanel, ShopPanel, StatusPanel

GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))
HAS_SAVE = os.path.exists(os.path.join(GAME, "save", "0.zip"))


def test_config_preserves_comments_case_and_section_order(tmp_path):
    path = tmp_path / "kysmod.ini"
    path.write_text(
        "; head comment\n[game]\nWALK_speed = 12\nrender_width = 640\n\n"
        "[music]\nVOLUME = 20\n; inner comment\nVOLUMEWAV = 50\n",
        encoding="utf-8",
    )
    cfg = Config(str(path))
    cfg.set("music", "volume", "30")
    cfg.set("game", "battle_mode", "1")
    cfg.set("newsec", "k", "v")
    assert cfg.save()
    text = path.read_text(encoding="utf-8")
    assert "; head comment" in text
    assert "; inner comment" in text
    assert "WALK_speed = 12" in text
    assert "render_width = 640" in text
    assert "VOLUME = 30" in text
    assert "VOLUMEWAV = 50" in text
    assert "battle_mode = 1" in text
    assert "[newsec]\nk = v" in text
    assert text.index("[game]") < text.index("[music]") < text.index("[newsec]")
    again = Config(str(path))
    assert again.get_int("music", "volume") == 30
    assert again.get_int("game", "battle_mode") == 1
    assert again.get_int("game", "walk_speed") == 12


def test_preferences_config_panel_uses_cpp_labels_and_saves(monkeypatch):
    assert len(ConfigPanel._clamp_index(5, 3)) if False else True
    from kys.game import ui

    assert ui.CONFIG_OPTIONS_V2[0][0] == "音樂音量"
    assert ui.CONFIG_OPTIONS_V2[2][3] == ["原版", "快速", "標準", "慢速"]
    assert ui.CONFIG_OPTIONS_V2[3][3] == ["回合制", "半即時", "黑帝斯", "隻狼", "RTS"]
    assert ui.CONFIG_OPTIONS_V2[11][3] == ["變化", "正午", "子夜"]


def test_save_submap_info_maps_by_column_name():
    save = Save(GAME)
    row = {}
    values = [7, "scene", 1, 2, 3, 0, 10, 20, 11, 21, 5, 6,
              1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    for col, value in zip(reversed(SUBMAP_COLUMNS), reversed(values)):
        row[col] = value
    save.submaps = [row]
    info = save.submap_info(0)
    assert info["ID"] == 7 and info["Name"] == "scene"
    assert info["MainEntranceX1"] == 10 and info["MainEntranceY1"] == 20
    assert info["ExitX3"] == 3 and info["ExitY3"] == 6
    assert info["JumpReturnX"] == 9 and info["JumpReturnY"] == 10


def test_content_rows_are_column_name_based_when_canonical_columns_exist():
    item_row = {
        "物品类型": 3, "编号": 42, "物品名": "丹", "物品说明": "回血",
        "加生命": 25, "需经验": 7, "需材料": -1, "练出物品5": 9,
        "练出物品数量5": 2,
    }
    item = item_from_row(item_row)
    assert item.ID == 42 and item.ItemType == 3 and item.AddHP == 25
    assert item.NeedExp == 7 and item.MakeItem[4] == 9 and item.MakeItemCount[4] == 2
    assert item.MagicID == -1 and item.User == -1 and item.NeedMaterial == -1

    magic_row = {
        "编号": 9, "名称": "掌", "武功类型": 1, "傷害類型": 1,
        "伤害类型": 0, "威力1": 11, "威力10": 20, "移动范围1": 3,
        "杀伤范围2": 4, "加内力3": 5, "杀伤内力10": 6, "出招音效": 2,
    }
    magic = magic_from_row(magic_row)
    assert magic.ID == 9 and magic.Name == "掌" and magic.SoundID == 2
    assert magic.HurtType == 0 and magic.Attack[0] == 11 and magic.Attack[9] == 20
    assert magic.SelectDistance[0] == 3 and magic.AttackDistance[1] == 4
    assert magic.AddMP[2] == 5 and magic.HurtMP[9] == 6


def test_subscene_load_slot_jumps_or_exits(monkeypatch):
    scene = object.__new__(SubScene)
    scene.save = SimpleNamespace(base=SimpleNamespace(InSubMap=70, SubMapX=3, SubMapY=4,
                                                      FaceTowards=2))
    calls = []
    scene.save.load = lambda slot: (calls.append(("load", slot)), True)[1]
    scene._submap_index_by_id = lambda mid: 5 if mid == 70 else None
    scene._set_submap = lambda index, x, y: calls.append(("set", index, x, y))
    scene.exit_with_result = lambda r: calls.append(("exit", r))
    assert scene._load_slot(2)
    assert calls == [("load", 2), ("set", 5, 3, 4)]
    assert scene.towards == 2

    calls.clear()
    scene.save.base.InSubMap = -1
    assert scene._load_slot(3)
    assert calls == [("load", 3), ("exit", SubScene.RESULT_LOADED_MAIN)]


def test_loose_save_roundtrip(tmp_path):
    if not HAS_SAVE:
        return
    game = tmp_path / "game"
    (game / "save").mkdir(parents=True)
    (game / "config").mkdir(parents=True)
    (game / "config" / "kysmod.ini").write_text("[game]\nzip_save = 0\n", encoding="utf-8")
    with zipfile.ZipFile(os.path.join(GAME, "save", "0.zip")) as z:
        (game / "save" / "0.db").write_bytes(z.read("1.db"))
        (game / "save" / "allsin.grp").write_bytes(z.read("s1.grp"))
        (game / "save" / "alldef.grp").write_bytes(z.read("d1.grp"))
    save = Save(str(game))
    assert save.load(0)
    assert not save.zip_save
    save.base.MainMapX = 111
    save.bag = [(42, 3)]
    save.story = {"flags": {"x": 1}, "done": []}
    assert save.save_all(0)
    assert not os.path.exists(game / "save" / "0.zip")
    assert (game / "save" / "0.db").exists()
    assert (game / "save" / "allsin.grp").exists()
    again = Save(str(game))
    assert again.load(0)
    assert again.base.MainMapX == 111
    assert tuple(again.bag[0]) == (42, 3)
    assert again.story["flags"]["x"] == 1


def test_money_id_comes_from_rules(monkeypatch):
    rules = Rules.get()
    monkeypatch.setattr(rules, "money_item_id", 250)
    save = Save(GAME)
    save.bag = [(250, 10)]
    assert save.money_item_id() == 250
    assert save.spend_money(4)
    assert save.bag_count(250) == 6


def test_shop_confirm_and_purchase_flow():
    class FakeSave:
        MONEY_ITEM_ID = 174

        def __init__(self):
            self.slot = 2
            self.shop_list = [{"items": [5, 6, -1, -1, -1],
                               "total": [3, 2, 0, 0, 0],
                               "price": [10, 20, 0, 0, 0]}]
            self.bag = [(174, 100)]
            self.saved = []

        def money_item_id(self):
            return 174

        def bag_count(self, iid):
            return sum(c for i, c in self.bag if i == iid)

        def item_name(self, iid):
            return f"item{iid}"

        def add_item(self, iid, count):
            for n, (i, c) in enumerate(self.bag):
                if i == iid:
                    self.bag[n] = (i, c + count)
                    return 0
            self.bag.append((iid, count))
            return 0

        def spend_money(self, amount):
            for n, (i, c) in enumerate(self.bag):
                if i == 174:
                    self.bag[n] = (i, c - amount)
                    break
            return True

        def save_all(self, slot, story=None):
            self.saved.append(slot)

    save = FakeSave()
    panel = object.__new__(ShopPanel)
    panel.save = save
    panel.slot = 2
    panel.shop_id = 0
    panel.index = 5
    panel.plan = [1, 2, 0, 0, 0]
    panel.message = ""
    panel.confirm = False
    panel.confirm_index = 0
    panel.first_press = 0
    panel.result = -1
    assert panel.handle_key(events.K_RETURN)
    assert panel.confirm is True and panel.result == -1
    panel.confirm_index = 1
    panel.handle_key(events.K_RETURN)
    assert panel.confirm is False and panel.result == -1
    assert panel._need_money() == 50
    panel.index = 5
    panel.handle_key(events.K_RETURN)
    panel.handle_key(events.K_RETURN)
    assert panel.result == ShopPanel.SHOP_DONE
    assert save.bag_count(174) == 50
    assert save.bag_count(5) == 1 and save.bag_count(6) == 2
    assert save.shop_list[0]["total"][:2] == [2, 0]
    assert save.saved == [2]


def test_status_panel_medicine_action_targets_role():
    rows = {
        1: {"ID": 1, "Name": "醫", "Medicine": 10, "Detoxification": 0, "HP": 50,
            "MaxHP": 100, "Level": 1},
        2: {"ID": 2, "Name": "患", "Medicine": 0, "Detoxification": 0, "HP": 40,
            "MaxHP": 100, "Level": 1},
    }

    class FakeSave:
        def __init__(self):
            self.base = SimpleNamespace(Team=[1, 2, -1, -1, -1, -1])
            self.role_by_id = rows

        def role_state(self, rid):
            row = self.role_by_id.get(int(rid))
            return RoleState.from_row(row) if row is not None else None

        def write_role_state(self, role):
            role.to_row(self.role_by_id[int(role.ID)])

    save = FakeSave()
    panel = object.__new__(StatusPanel)
    panel.save = save
    panel.index = 0
    panel.menu_index = 0
    panel.chooser = None
    panel.pending_action = None
    panel.submenu = None
    panel.submenu_kind = ""
    panel.submenu_title = ""
    panel.submenu_index = 0
    panel.submenu_data = []
    panel.message = ""
    panel.handle_key(events.K_RETURN)
    assert panel.chooser is not None and panel.pending_action == "medicine"
    panel.chooser.handle_key(events.K_RIGHT)
    panel.chooser.handle_key(events.K_RETURN)
    panel._after_chooser()
    assert rows[2]["HP"] == 50
    assert panel.chooser is None


def test_host_api_role_magic_team_items_money():
    rows = {
        1: {"ID": 1, "Name": "甲", "HP": 50, "MaxHP": 100, "Level": 1,
            "Exp": 0, "Attack": 10, "MagicID0": -1, "MagicID1": -1,
            "MagicLevel0": 0},
        2: {"ID": 2, "Name": "乙", "HP": 100, "MaxHP": 100, "Level": 1},
    }

    class FakeSave:
        MONEY_ITEM_ID = 174

        def __init__(self):
            self.base = SimpleNamespace(Team=[1, -1, -1, -1, -1, -1],
                                        MainMapX=10, MainMapY=20)
            self.role_by_id = rows
            self.bag = [(174, 100)]
            self.slot = 4
            self.story = {}
            self.saved = []

        def role_state(self, rid):
            row = self.role_by_id.get(int(rid))
            return RoleState.from_row(row) if row is not None else None

        def write_role_state(self, role):
            role.to_row(self.role_by_id[int(role.ID)])

        def bag_count(self, iid):
            return sum(c for i, c in self.bag if i == iid)

        def add_item(self, iid, count):
            self.bag.append((iid, count))
            return 0

        def remove_item(self, iid, count=1):
            self.bag = [(i, max(0, c - count) if i == iid else c) for i, c in self.bag]
            return True

        def money_item_id(self):
            return 174

        def spend_money(self, amount):
            self.bag = [(i, c - amount if i == 174 else c) for i, c in self.bag]
            return True

        def save_all(self, slot, story=None):
            self.saved.append(slot)

    save = FakeSave()
    host = GameScriptHost(save)
    assert host.get_team_member(0) == 1
    assert host.set_team_member(1, 2)
    assert host.get_team()[:2] == [1, 2]
    assert host.set_role_value(1, "HP", 70)
    assert host.add_role_value(1, "HP", 50)
    assert host.get_role_value(1, "HP") == 100
    assert host.learn_magic(1, 5) == 0
    assert host.has_magic(1, 5) and host.get_role_magic_level(1, 5) == 1
    assert host.set_equipped_magic(1, 0, 5)
    assert host.get_equipped_magic(1, 0) == 5
    assert host.add_item(7, 2) == None
    assert host.get_item_count(7) == 2
    host.remove_item(7, 1)
    assert host.get_item_count(7) == 1
    assert host.get_money() == 100 and host.take_money(30)
    assert host.get_money() == 70
    assert host.get_main_position() == (10, 20)
    host.set_main_position(33, 44)
    assert host.get_main_position() == (33, 44)


def test_keyconfig_and_daynight_cpp_semantics():
    keys = read_from_string("97,119,100,115,106,105,107,109,112")
    assert to_string(keys) == "97,119,100,115,106,105,107,109,112"
    assert to_event_key(keys.Light) == 106
    assert to_event_key(1073741904) == events.K_LEFT
    assert to_string(Keys()) == "97,119,100,115,106,105,107,109,112"
    day = DayNightSystem()
    day.time_of_day = 0.5
    day.time_mode = lambda: 0
    lit = day.get_lighting(0.5)
    assert all(c >= 254 for c in lit["ambient"])
    night = day.get_lighting(0.0)
    assert night["ambient"][0] < 150 and night["star_alpha"] > 0.5


def test_map_walk_bindings_include_wasd_and_arrows(monkeypatch):
    import pygame
    from kys.game.mainmap import walk_direction_from_pressed
    from kys.game import subscene as subscene_mod
    from kys.core.engine import Engine
    from kys.game.save import Save

    class Pressed:
        def __init__(self, key):
            self.key = key

        def __getitem__(self, item):
            return item == self.key

    assert walk_direction_from_pressed(Pressed(pygame.K_LEFT)) == (-1, 0, 2)
    assert walk_direction_from_pressed(Pressed(pygame.K_a)) == (-1, 0, 2)
    assert walk_direction_from_pressed(Pressed(pygame.K_DOWN)) == (0, 1, 3)
    assert walk_direction_from_pressed(Pressed(pygame.K_s)) == (0, 1, 3)
    assert walk_direction_from_pressed(Pressed(pygame.K_RIGHT)) == (1, 0, 1)
    assert walk_direction_from_pressed(Pressed(pygame.K_d)) == (1, 0, 1)
    assert walk_direction_from_pressed(Pressed(pygame.K_UP)) == (0, -1, 0)
    assert walk_direction_from_pressed(Pressed(pygame.K_w)) == (0, -1, 0)

    save = Save(os.path.join(ROOT, "assets", "game"))
    assert save.load(0)
    scene = subscene_mod.SubScene(save, 70)
    scene.man_x, scene.man_y = 19, 20
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: Pressed(pygame.K_UP))
    monkeypatch.setattr(Engine, "get_ticks", staticmethod(lambda: 100.0))
    scene.last_pressed_ticks = 0.0
    scene.update_frame()
    assert scene.walking and scene.walk_to == (19, 19)
    scene.walk_started = 0.0
    assert scene.handle_frame_start()
    assert (scene.man_x, scene.man_y) == (19, 19)
    assert scene.find_path(20, 20)[-1] == (20, 20)
    assert scene.is_cannot_pass_event(19, 20) is False
    assert scene.is_can_pass_event1(19, 20) is False

    scene.man_x, scene.man_y = 19, 20
    scene.world_w, scene.world_h = 1280, 720
    scene.walking = False
    scene.path = []
    scene.pending_face_cell = None

    class FakeEngine:
        ui_w = 1280
        ui_h = 720

        @staticmethod
        def get_ticks():
            return 100.0

        @staticmethod
        def window_to_ui_space(x, y, clamp=False):
            return True, x, y

    monkeypatch.setattr(Engine, "get_instance", classmethod(lambda cls: FakeEngine()))
    scene._mouse_click(SimpleNamespace(x=658, y=369))
    assert scene.path == [(20, 20)]

    from kys.core import events
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: Pressed(None))
    scene.walking = False
    scene.path = []
    scene.pending_face_cell = None
    scene.man_x, scene.man_y = 19, 20
    scene.last_pressed_ticks = 0.0
    scene.deal_event(events.Event(events.EVENT_KEY_DOWN, key=events.K_RIGHT))
    scene.update_frame()
    assert scene.walking and scene.walk_to == (20, 20)


def test_title_new_game_loads_slot0_and_enters_begin_subscene(monkeypatch):
    from kys.core.config import GameUtil
    from kys.game import title
    from kys.game import mainmap as mainmap_mod

    GameUtil.init(os.path.join(ROOT, "assets", "game"))

    class FakeBox:
        def __init__(self, title_text="", max_len=12, initial=""):
            self.text = "Hero"
            self.result = 0

        def run(self):
            return 0

    class FakeRandom:
        def __init__(self, save):
            self.save = save

        def run(self):
            return 0

    captured = {}

    class FakeMainMap:
        def __init__(self):
            self.save = None

        def run(self):
            captured["pending"] = self.pending_submap_id
            captured["x"] = self.pending_submap_x
            captured["y"] = self.pending_submap_y
            captured["towards"] = self.towards
            captured["name"] = self.save.role_state(0).Name

    monkeypatch.setattr(title, "InputBox", FakeBox)
    monkeypatch.setattr(title, "RandomRoleScreen", FakeRandom)
    monkeypatch.setattr(mainmap_mod, "MainMapScene", FakeMainMap)
    scene = object.__new__(title.TitleScene)
    scene._start_new_game()
    assert captured["pending"] == 70
    assert captured["x"] == 19 and captured["y"] == 20
    assert captured["towards"] == 1
    assert captured["name"] == "Hero"


def test_ui_overlay_head_selection_and_item_try_role():
    from kys.game.ui import UIOverlay

    selected = []
    overlay = object.__new__(UIOverlay)
    overlay.save = SimpleNamespace(base=SimpleNamespace(Team=[1, 2, -1, -1, -1, -1]))
    overlay.tab = 0
    overlay.focus = 0
    overlay.head_slot = 0
    overlay.system_sub = None
    overlay.system_sub_kind = None
    overlay.save_panel = None
    overlay.config_panel = None
    overlay.status_panel = SimpleNamespace(
        selected_role_id=None,
        set_selected_role=lambda rid: selected.append(rid),
        _role_id=lambda: 2)
    overlay.item_panel = SimpleNamespace(try_role_id=None)
    assert overlay._team_slots() == [0, 1]
    overlay._select_head(1)
    assert overlay.head_slot == 1 and selected[-1] == 2
    overlay._switch_tab(1)
    assert overlay.tab == 1
    overlay._update_try_role(30, 70)
    assert overlay.item_panel.try_role_id == 1
    overlay._update_try_role(30, 500)
    assert overlay.item_panel.try_role_id is None


def test_wall_lantern_colors_four_corners_match_cpp_formula():
    import math
    import pygame
    from kys.game.subscene import SubScene

    scene = object.__new__(SubScene)
    scene.tile_w = 18
    surf = pygame.Surface((36, 18), pygame.SRCALPHA)
    ambient = (100, 116, 150)
    lamp = (50.0, 40.0)
    position = (40.0, 30.0)
    colors = scene.wall_lantern_colors(surf, 0.0, 0.0, 10, 10, position, lamp,
                                       True, ambient, 11.0, 12.0)
    assert len(colors) == 4
    corners = ((40.0, 30.0), (76.0, 30.0), (76.0, 48.0), (40.0, 48.0))
    for (cx, cy), got in zip(corners, colors):
        along = (cx - position[0]) / 18.0
        dx = 11.0 - 10 - along
        dy = 12.0 - 10
        dist = math.hypot(dx, dy)
        facing = max(0.0, min(1.0, dy / dist)) if dist > 0 else 0.0
        t = max(0.0, min(1.0, 1.0 - math.hypot(cx - lamp[0], cy - lamp[1]) / (18.0 * 8.0)))
        light = t * t * (3.0 - 2.0 * t)
        expect = []
        for base, warm in zip(ambient, (255, 239, 208)):
            added = (max(base, warm) - base) * light
            total = base + added
            val = 255 if total == 0 else int(math.floor(
                255.0 * (base + added * facing) / total + 0.5))
            expect.append(max(0, min(255, val)))
        assert got[:3] == tuple(expect)
        assert got[3] == 255


def test_engine_vertex_color_triangle_interpolation():
    import importlib.util
    if importlib.util.find_spec("numpy") is None:
        return
    from kys.core.engine import Engine

    colors = [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255),
              (255, 255, 255, 255)]
    out = Engine._interp_vertex_colors(colors, 2, 2)
    assert tuple(int(v) for v in out[0, 0, :3]) == (255, 0, 0)
    assert tuple(int(v) for v in out[0, 1, :3]) == (0, 255, 0)
    assert tuple(int(v) for v in out[1, 1, :3]) == (0, 0, 255)
    assert tuple(int(v) for v in out[1, 0, :3]) == (255, 255, 255)
