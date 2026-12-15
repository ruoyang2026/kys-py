"""Ported from src/UI*.cpp (first batch: status / items / team / save)."""
from __future__ import annotations

import os

import pygame

from ..core import events
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import RenderInfo, TextureManager
from ..framework.node import RunNode
from ..framework.ui import NinePatch

MENU_ITEMS = ["状态", "物品", "队伍", "商店", "存档", "设置", "按键", "返回"]


def _opt_int(value, default: int = -1) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class UIPanel:
    def __init__(self, save, title: str):
        self.save = save
        self.title = title
        self.x = 320
        self.y = 110
        self.w = 900
        self.h = 520
        self.nine = NinePatch(TextureManager.get_instance().image("ui/panel"), 26)
        self.index = 0
        self.result = -1

    def draw_bg(self):
        self.nine.draw((self.x, self.y, self.w, self.h))
        Font.get_instance().draw(self.title, 28, self.x + 28, self.y + 20, (255, 230, 170, 255))

    def draw(self):
        self.draw_bg()

    def handle_key(self, key: int) -> bool:
        return False








class ItemModal(RunNode):
    """Runs a fixed-role ItemPanel as a modal UI (UIStatus::uiitem_for_role)."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.full_window_ = 1

    def draw(self):
        self.panel.draw()

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN:
            if e.key == events.K_ESCAPE:
                self.exit_with_result(-1 if self.panel.result < 0 else self.panel.result)
                return
            self.panel.handle_key(e.key)
        elif e.type in (events.EVENT_MOUSE_BUTTON_UP, events.EVENT_MOUSE_BUTTON_DOWN):
            inside, ux, uy = Engine.get_instance().window_to_ui_space(e.x, e.y, False)
            if inside:
                self.panel.handle_mouse(e, ux, uy)
        if self.panel.result >= 0:
            self.exit_with_result(self.panel.result)




class StatusPanel(UIPanel):
    """Ported from src/UIStatus.cpp."""

    def __init__(self, save):
        super().__init__(save, "状态")
        self.x = 300
        self.y = 0
        self.w = 960
        self.h = 710
        self.index = 0
        self.menu_index = 0
        self.chooser = None
        self.pending_action = None
        self.submenu = None
        self.submenu_kind = ""
        self.submenu_title = ""
        self.submenu_index = 0
        self.submenu_data = []
        self.message = ""
        self.show_random_properties = False
        self.show_actions = True
        self.forced_role_id = None
        self.selected_role_id = None

    def _member_ids(self):
        return [int(t) for t in self.save.base.Team if int(t) >= 0]

    def set_selected_role(self, role_id):
        members = self._member_ids()
        if role_id is None or int(role_id) not in members:
            self.selected_role_id = None
            return
        self.selected_role_id = int(role_id)
        self.index = members.index(int(role_id))

    def _role_id(self):
        forced = getattr(self, "forced_role_id", None)
        if forced is not None:
            return int(forced)
        members = self._member_ids()
        if not members:
            return None
        selected = getattr(self, "selected_role_id", None)
        if selected in members:
            return selected
        self.selected_role_id = None
        self.index %= len(members)
        return members[self.index]

    def _role_state(self):
        rid = self._role_id()
        return self.save.role_state(rid) if rid is not None else None

    def _actions(self, role) -> list[str]:
        actions = []
        if role.Medicine > 0:
            actions.append("medicine")
        if role.Detoxification > 0:
            actions.append("detox")
        if int(role.ID) != 0:
            actions.append("leave")
        if int(role.ID) == 0:
            actions.extend(["magic0", "magic1", "magic2", "magic3", "equip_item"])
        actions.extend(["equip0", "equip1", "book"])
        return actions

    def _action_index(self, role) -> int:
        actions = self._actions(role)
        if not actions:
            self.menu_index = 0
            return -1
        self.menu_index %= len(actions)
        return self.menu_index

    def _write_role(self, role):
        self.save.write_role_state(role)

    @staticmethod
    def _color1(value: int, max_value: int):
        if value >= max_value * 0.9:
            return (255, 90, 60, 255)
        if value >= max_value * 0.8:
            return (255, 165, 79, 255)
        if value >= max_value * 0.7:
            return (255, 255, 50, 255)
        if value < 0:
            return (208, 152, 208, 255)
        return (255, 255, 255, 255)

    @staticmethod
    def _color2(value: int):
        if value > 0:
            return (255, 90, 60, 255)
        if value < 0:
            return (208, 152, 208, 255)
        return (255, 255, 255, 255)

    def _execute(self, action: str):
        from . import types

        role = self._role_state()
        if role is None:
            return
        if action in ("medicine", "detox"):
            self.pending_action = action
            self.chooser = TeamMenu(self.save, None, mode=0)
            return
        if action == "leave":
            from .story import StoryManager

            sm = StoryManager.instance()
            ran = False
            if hasattr(sm, "call_leave_event"):
                try:
                    ran = sm.call_leave_event(int(role.ID))
                except Exception:
                    ran = False
            if not ran:
                team = self.save.base.Team
                for i in range(1, 6):
                    if int(team[i]) == int(role.ID):
                        for j in range(i, 5):
                            team[j] = team[j + 1]
                        team[5] = -1
                        break
                saver = getattr(self.save, "save_all", None)
                if callable(saver):
                    saver(self.save.slot if int(getattr(self.save, "slot", -1)) >= 0 else 0)
                self.message = f"{role.Name} 已离队"
            return
        if action.startswith("magic"):
            self.submenu_kind = "magic"
            self.submenu_title = f"选择武學 {action[-1]}"
            self.submenu_data = []
            for mid in role.MagicID:
                if int(mid) > 0:
                    magic = self.save.magic_def(int(mid))
                    if magic is not None:
                        self.submenu_data.append(
                            (int(mid), magic.Name, role.get_magic_level_index(int(mid)) + 1))
            self.submenu = True
            self.submenu_index = 0
            return
        if action == "equip_item":
            self.submenu_kind = "equip_item"
            self.submenu_title = "選擇裝備物品"
            self.submenu_data = []
            for iid, cnt in self.save.bag:
                iid, cnt = int(iid), int(cnt)
                if iid < 0 or cnt <= 0:
                    continue
                item = self.save.item_def(iid)
                if item is not None and int(item.ItemType) == 4:
                    self.submenu_data.append((iid, item.Name, cnt))
            self.submenu = True
            self.submenu_index = 0
            return
        force_map = {"equip0": {1}, "equip1": {2}, "book": {5, 6, 7, 8, 9}}
        if action in force_map:
            panel = ItemPanel(self.save, getattr(self.save, "slot", -1), role_id=int(role.ID))
            panel.force_item_type = set(force_map[action])
            panel.focus = 1
            panel._check_current_item()
            modal = ItemModal(panel)
            modal.run()
            if panel.used_item_id is not None:
                item = self.save.item_def(int(panel.used_item_id))
                if item is not None:
                    self.message = f"{role.Name} 已裝備 {item.Name}"

    def _after_chooser(self):
        chooser = self.chooser
        if chooser is None or not chooser.done:
            return
        self.chooser = None
        action = self.pending_action
        self.pending_action = None
        if chooser.cancelled or chooser.role_id is None or action is None:
            return
        actor = self._role_state()
        target = self.save.role_state(chooser.role_id)
        if actor is None or target is None:
            return
        from . import types

        if action == "medicine":
            types.medicine(actor, target)
            self.message = f"{target.Name} 接受了 {actor.Name} 的醫療"
        elif action == "detox":
            types.detoxification(actor, target)
            self.message = f"{target.Name} 接受了 {actor.Name} 的解毒"
        self._write_role(target)

    def _after_submenu(self):
        if not self.submenu:
            return
        self.submenu = None
        role = self._role_state()
        if role is None or not self.submenu_data:
            return
        data = self.submenu_data[self.submenu_index]
        if self.submenu_kind == "magic":
            magic_id = int(data[0])
            actions = self._actions(role)
            idx = self._action_index(role)
            action = actions[idx] if idx >= 0 else ""
            if action.startswith("magic"):
                for i in range(4):
                    if int(role.EquipMagic[i]) == magic_id:
                        role.EquipMagic[i] = -1
                role.EquipMagic[int(action[-1])] = magic_id
                self._write_role(role)
        elif self.submenu_kind == "equip_item":
            role.EquipItem = int(data[0])
            self._write_role(role)

    def _draw_slot(self, x, y, item, details=None):
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        if item is None:
            tm.render_texture("title", 127, x, y, RenderInfo(), 64, 64)
            return
        tm.render_texture("item", int(item.ID), x, y, RenderInfo(), 64, 64)
        font.draw(item.Name, 22, x + 90, y, (255, 215, 0, 255))
        if details:
            for i, (text, color) in enumerate(details):
                font.draw(text, 18, x + 90, y + 25 + i * 20, color)

    def draw(self):
        self.nine.draw((self.x, self.y, self.w, self.h))
        if self.chooser is not None:
            self.chooser.draw(self.x, self.y, self.w, self.h)
            return
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        eng = Engine.get_instance()
        role = self._role_state()
        if role is None:
            font.draw("隊伍為空", 24, self.x + 40, self.y + 90)
            return
        from . import types
        from .types import INT_MAX, max_values

        x, y = self.x, self.y
        white = (255, 255, 255, 255)
        gold = (255, 215, 0, 255)
        ability = (255, 250, 205, 255)
        red = (255, 90, 60, 255)
        purple = (208, 152, 208, 255)
        magic_color = (236, 200, 40, 255)
        limits = max_values()
        tm.render_texture("head", int(role.HeadID), x + 10, y + 20, RenderInfo(), 160, 160)
        fx, fy = x + 200, y + 50
        font.draw(role.Name, 30, fx - 10, fy, gold)
        font.draw("等級", 22, fx, fy + 50, ability)
        font.draw(f"{role.Level:5d}", 22, fx + 66, fy + 50, white)
        font.draw("經驗", 22, fx, fy + 75, ability)
        font.draw(f"{role.Exp:5d}", 22, fx + 66, fy + 75, white)
        font.draw("升級", 22, fx, fy + 100, ability)
        exp_up = types.get_level_up_exp(role)
        font.draw(f"{exp_up:6d}" if exp_up != INT_MAX else "------", 22,
                  fx + 55, fy + 100, white)
        for label, lx, vx, value, mdef in (
            ("生命", fx + 175, fx + 219, role.HP, fx + 285),
        ):
            pass
        font.draw("生命", 22, fx + 175, fy + 50, ability)
        font.draw(f"{max(0, role.HP):5d}/", 22, fx + 219, fy + 50, white)
        font.draw(f"{role.MaxHP:5d}", 22, fx + 285, fy + 50, white)
        font.draw("內力", 22, fx + 175, fy + 75, ability)
        mp_color = purple if role.MPType == 0 else (magic_color if role.MPType == 1 else white)
        font.draw(f"{role.MP:5d}/", 22, fx + 219, fy + 75, mp_color)
        font.draw(f"{role.MaxMP:5d}", 22, fx + 285, fy + 75, mp_color)
        font.draw("體力", 22, fx + 175, fy + 100, ability)
        font.draw(f"{role.PhysicalPower:5d}/", 22, fx + 219, fy + 100, white)
        font.draw(f"{100:5d}", 22, fx + 285, fy + 100, white)

        ax, ay = x + 20, y + 200
        font.draw("攻擊", 22, ax, ay, ability)
        font.draw(f"{role.Attack:5d}", 22, ax + 44, ay,
                  self._color1(role.Attack, limits["Attack"]))
        font.draw("防禦", 22, ax + 200, ay, ability)
        font.draw(f"{role.Defence:5d}", 22, ax + 244, ay,
                  self._color1(role.Defence, limits["Defence"]))
        font.draw("輕功", 22, ax + 400, ay, ability)
        font.draw(f"{role.Speed:5d}", 22, ax + 444, ay,
                  self._color1(role.Speed, limits["Speed"]))
        if self.show_random_properties:
            font.draw("資質", 22, ax + 600, ay, ability)
            font.draw(f"{role.IQ:5d}", 22, ax + 644, ay, white)
        font.draw("醫療", 22, ax, ay + 25, ability)
        font.draw(f"{role.Medicine:5d}", 22, ax + 44, ay + 25,
                  self._color1(role.Medicine, limits["Medicine"]))
        font.draw("解毒", 22, ax + 200, ay + 25, ability)
        font.draw(f"{role.Detoxification:5d}", 22, ax + 244, ay + 25,
                  self._color1(role.Detoxification, limits["Detoxification"]))
        font.draw("用毒", 22, ax + 400, ay + 25, ability)
        font.draw(f"{role.UsePoison:5d}", 22, ax + 444, ay + 25,
                  self._color1(role.UsePoison, limits["UsePoison"]))
        if self.show_random_properties:
            font.draw("體質", 22, ax + 600, ay + 25, ability)
            font.draw(f"{role.IncLife:5d}", 22, ax + 644, ay + 25, white)

        sx, sy = x + 20, y + 270
        font.draw("技能", 25, sx - 10, sy, gold)
        for i, (label, attr) in enumerate((
            ("拳掌", "Fist"), ("御劍", "Sword"), ("耍刀", "Knife"),
            ("特殊", "Unusual"), ("暗器", "HiddenWeapon"),
        )):
            value = int(getattr(role, attr))
            font.draw(label, 22, sx, sy + 30 + i * 25, ability)
            font.draw(f"{value:5d}", 22, sx + 44, sy + 30 + i * 25,
                      self._color1(value, limits[attr]))

        mx, my = x + 220, y + 270
        font.draw("武學", 25, mx - 10, my, gold)
        for i in range(10):
            mx1 = mx + (i % 2) * 200
            my1 = my + 30 + (i // 2) * 25
            mid = _opt_int(role.MagicID[i])
            magic = self.save.magic_def(mid) if mid > 0 else None
            if magic is not None:
                font.draw(magic.Name, 22, mx1, my1, ability)
                level = role.get_role_magic_level_index(i) + 1
                font.draw(f"{level:3d}", 22, mx1 + 100, my1, red if level > 9 else purple)

        bx, by = x + 420, y + 445
        font.draw("修煉", 25, bx - 10, by, gold)
        book = self.save.item_def(role.PracticeItem) if role.PracticeItem >= 0 else None
        if book is not None:
            finish = types.get_finished_exp_for_item(role, book)
            details = [(f"經驗{role.ExpForItem:5d}", ability),
                       (("升級 ----" if finish == INT_MAX else f"升級{finish:5d}"), ability)]
            self._draw_slot(bx, by + 30, book, details)
        x0, y0 = x + 20, y + 445
        font.draw("武器", 25, x0 - 10, y0, gold)
        equip0 = self.save.item_def(role.Equip0) if role.Equip0 >= 0 else None
        if equip0 is not None:
            self._draw_slot(x0, y0 + 30, equip0, [
                (f"攻擊{equip0.AddAttack:+d}", self._color2(equip0.AddAttack)),
                (f"防禦{equip0.AddDefence:+d}", self._color2(equip0.AddDefence)),
                (f"輕功{equip0.AddSpeed:+d}", self._color2(equip0.AddSpeed))])
        x1, y1 = x + 220, y + 445
        font.draw("防具", 25, x1 - 10, y1, gold)
        equip1 = self.save.item_def(role.Equip1) if role.Equip1 >= 0 else None
        if equip1 is not None:
            self._draw_slot(x1, y1 + 30, equip1, [
                (f"攻擊{equip1.AddAttack:+d}", self._color2(equip1.AddAttack)),
                (f"防禦{equip1.AddDefence:+d}", self._color2(equip1.AddDefence)),
                (f"輕功{equip1.AddSpeed:+d}", self._color2(equip1.AddSpeed))])
        ex, ey = x + 20, y + 575
        if int(role.ID) == 0:
            font.draw("裝備武學", 25, ex - 10, ey, gold)
            positions = ((40, 620), (160, 610), (280, 620), (160, 635))
            for i in range(4):
                px, py = positions[i]
                mid = _opt_int(role.EquipMagic[i])
                magic = self.save.magic_def(mid) if mid > 0 else None
                text = "__________"
                if magic is not None and role.get_magic_of_role_index(mid) >= 0:
                    text = magic.Name
                font.draw(text, 22, x + px, y + py, ability)
            font.draw("裝備物品", 25, x + 400, ey, gold)
            eitem = self.save.item_def(role.EquipItem) if role.EquipItem >= 0 else None
            font.draw(eitem.Name if eitem is not None else "__________", 22,
                      x + 420, y + 620, ability)

        actions = self._actions(role) if self.show_actions else []
        active = self._action_index(role) if self.show_actions else -1
        labels = {"medicine": "醫療", "detox": "解毒", "leave": "離隊",
                  "magic0": "武學1", "magic1": "武學2", "magic2": "武學3",
                  "magic3": "武學4", "equip_item": "裝備物品",
                  "equip0": "武器", "equip1": "防具", "book": "修煉"}
        bx0 = x + 320
        for i, action in enumerate(actions):
            label = labels.get(action, action)
            if i == active:
                eng.fill_color((90, 70, 20, 180), bx0 + i * 52 - 4, y + 4, 52, 28)
            font.draw(label, 20, bx0 + i * 52, y + 8, gold if i == active else ability)
        if self.message:
            font.draw(self.message, 20, x + 20, y + 670, (255, 200, 120, 255))
        if self.show_actions:
            font.draw(f"{self.index + 1}/{len(self._member_ids())}  左右切換角色  "
                      f"↑↓ 選擇操作  Enter 確認", 18, x + 20, y + self.h - 28,
                      (180, 220, 255, 255))
        if self.submenu:
            eng.fill_color((0, 0, 0, 180), x + 260, y + 200, 420, 340)
            font.draw(self.submenu_title, 24, x + 280, y + 220, gold)
            if not self.submenu_data:
                font.draw("無可選項", 22, x + 300, y + 270, ability)
            for i, entry in enumerate(self.submenu_data):
                yy = y + 260 + i * 34
                if i == self.submenu_index:
                    eng.fill_color((90, 70, 20, 190), x + 270, yy - 4, 400, 30)
                text = (f"{entry[1]}  等級{entry[2]}" if self.submenu_kind == "magic"
                        else f"{entry[1]}  x{entry[2]}")
                font.draw(text, 22, x + 290, yy, gold if i == self.submenu_index else white)
            font.draw("↑↓ 選擇  Enter 確定  Esc 取消", 18, x + 280, y + 520,
                      (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        self.message = ""
        if self.chooser is not None:
            self.chooser.handle_key(key)
            self._after_chooser()
            return True
        if self.submenu:
            if key in (events.K_UP, ord("w")):
                self.submenu_index = (self.submenu_index - 1) % max(1, len(self.submenu_data))
                return True
            if key in (events.K_DOWN, ord("s")):
                self.submenu_index = (self.submenu_index + 1) % max(1, len(self.submenu_data))
                return True
            if key in (events.K_RETURN, events.K_SPACE):
                self._after_submenu()
                return True
            if key == events.K_ESCAPE:
                self.submenu = None
                return True
        role = self._role_state()
        if role is None:
            return False
        members = self._member_ids()
        if key in (events.K_LEFT, events.K_PAGEUP, ord("q")) and len(members) > 1:
            self.selected_role_id = None
            self.index = (self.index - 1) % len(members)
            self.menu_index = 0
            return True
        if key in (events.K_RIGHT, events.K_PAGEDOWN, ord("e")) and len(members) > 1:
            self.selected_role_id = None
            self.index = (self.index + 1) % len(members)
            self.menu_index = 0
            return True
        actions = self._actions(role)
        if not actions:
            return False
        if key in (events.K_UP, ord("w")):
            self.menu_index = (self.menu_index - 1) % len(actions)
            return True
        if key in (events.K_DOWN, ord("s")):
            self.menu_index = (self.menu_index + 1) % len(actions)
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            idx = self._action_index(role)
            if idx >= 0:
                self._execute(actions[idx])
            return True
        return False


class TeamMenu:
    """Ported from src/TeamMenu.cpp (single-choice role picker / multi choice)."""

    def __init__(self, save, item=None, mode: int = 0, force_main: bool = False):
        self.save = save
        self.item = item
        self.mode = int(mode)
        self.force_main = bool(force_main)
        self.entries = []
        self.cursor = 0
        self.selected = set()
        self.role_id = None
        self.role_ids = []
        self.done = False
        self.cancelled = False
        self.message = ""
        self._build()

    def _build(self):
        from . import types

        has_usable = False
        item = self.item
        team = getattr(self.save.base, "Team", [])
        rows = getattr(self.save, "role_by_id", {})
        for index, rid in enumerate(team):
            rid = int(rid)
            if rid < 0:
                continue
            row = rows.get(rid)
            if row is None:
                continue
            role = types.RoleState.from_row(row)
            text = ""
            visible = True
            if self.mode == 0 and item is not None:
                usable = types.can_use_item(role, item)
                if usable:
                    has_usable = True
                else:
                    text = "不能使用"
                if role.PracticeItem == item.ID or role.Equip0 == item.ID \
                        or role.Equip1 == item.ID:
                    text = "使用中"
                if int(item.ItemType) in (1, 2) and not usable:
                    visible = False
            if visible:
                self.entries.append({
                    "index": len(self.entries), "team_index": index, "rid": rid,
                    "row": row, "role": role, "text": text,
                })
        if self.mode == 0 and item is not None and not has_usable:
            self.message = "无人可使用"
        if self.mode == 1 and self.force_main and self.entries:
            self.selected.add(self.entries[0]["rid"])

    def total_rows(self) -> int:
        return len(self.entries) + (2 if self.mode == 1 else 0)

    def handle_key(self, key: int) -> bool:
        from ..core import events

        if not self.entries and self.mode == 0:
            if key in (events.K_ESCAPE, events.K_RETURN, events.K_SPACE):
                self.cancelled = True
                self.done = True
            return True
        if self.mode == 0:
            count = len(self.entries)
            if key in (events.K_LEFT, ord("a")):
                self.cursor = (self.cursor - 1) % max(1, count)
            elif key in (events.K_RIGHT, ord("d")):
                self.cursor = (self.cursor + 1) % max(1, count)
            elif key in (events.K_UP, ord("w")):
                self.cursor = (self.cursor - 2) % max(1, count)
            elif key in (events.K_DOWN, ord("s")):
                self.cursor = (self.cursor + 2) % max(1, count)
            elif key in (events.K_RETURN, events.K_SPACE):
                entry = self.entries[self.cursor]
                from . import types

                role = entry["role"]
                if self.item is None or types.can_use_item(role, self.item):
                    self.role_id = entry["rid"]
                    self.done = True
            elif key == events.K_ESCAPE:
                self.role_id = None
                self.cancelled = True
                self.done = True
            return True
        count = len(self.entries)
        cursor = self.cursor
        if key == ord("a"):
            all_selected = count > 0 and all(
                e["rid"] in self.selected for e in self.entries)
            if all_selected:
                self.selected.clear()
            else:
                self.selected.update(e["rid"] for e in self.entries)
            return True
        if key in (events.K_LEFT,):
            if cursor < count:
                cursor = max(0, cursor - 1)
            self.cursor = cursor
            return True
        if key in (events.K_RIGHT, ord("d")):
            if cursor < count:
                cursor = min(max(0, count - 1), cursor + 1)
            self.cursor = cursor
            return True
        if key in (events.K_UP, ord("w")):
            if cursor < count:
                cursor = max(0, cursor - 2)
            elif cursor == count + 1:
                cursor = count
            self.cursor = cursor
            return True
        if key in (events.K_DOWN, ord("s")):
            if cursor < count:
                cursor = min(count, cursor + 2)
            elif cursor == count:
                cursor = count + 1
            self.cursor = cursor
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            if cursor < count:
                rid = self.entries[cursor]["rid"]
                if rid in self.selected:
                    self.selected.remove(rid)
                else:
                    self.selected.add(rid)
            elif cursor == count:
                all_selected = count > 0 and all(
                    e["rid"] in self.selected for e in self.entries)
                if all_selected:
                    self.selected.clear()
                else:
                    self.selected.update(e["rid"] for e in self.entries)
            elif cursor == count + 1:
                if self.selected:
                    self.role_ids = [e["rid"] for e in self.entries
                                     if e["rid"] in self.selected]
                    self.done = True
            return True
        if key == ord("o"):
            if self.selected:
                self.role_ids = [e["rid"] for e in self.entries if e["rid"] in self.selected]
                self.done = True
            return True
        if key == events.K_ESCAPE:
            self.role_ids = []
            self.cancelled = True
            self.done = True
            return True
        return True

    def handle_mouse(self, ux: int, uy: int, x: int, y: int, w: int, h: int):
        from ..core import events

        for entry in self.entries:
            ex = x + 20 + (entry["index"] % 2) * 250
            ey = y + 70 + (entry["index"] // 2) * 100
            if ex <= ux <= ex + 230 and ey <= uy <= ey + 92:
                self.cursor = entry["index"]
                self.handle_key(events.K_RETURN)
                return True
        if self.mode == 1:
            count = len(self.entries)
            if x + 200 <= ux <= x + 300 and y + 370 <= uy <= y + 410:
                self.cursor = count
                self.handle_key(events.K_RETURN)
                return True
            if x + 300 <= ux <= x + 400 and y + 370 <= uy <= y + 410:
                self.cursor = count + 1
                self.handle_key(events.K_RETURN)
                return True
        return False

    def draw(self, x: int, y: int, w: int, h: int):
        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        eng.fill_color((0, 0, 0, 160), 0, 0, 4096, 4096)
        from . import types

        count = len(self.entries)
        for entry in self.entries:
            i = entry["index"]
            ex = x + 20 + (i % 2) * 250
            ey = y + 70 + (i // 2) * 100
            selected = entry["rid"] in self.selected
            cursor = (i == self.cursor) or (self.mode == 0 and i == self.cursor)
            if cursor:
                eng.fill_color((90, 70, 20, 190), ex, ey, 230, 92)
            row = entry["row"]
            role = entry["role"]
            tm.render_texture("head", int(row.get("HeadID", 0) or 0), ex + 10, ey + 10,
                              RenderInfo(), 64, 64)
            color = (255, 230, 170, 255) if cursor else (225, 225, 225, 255)
            Font.get_instance().draw(role.Name, 22, ex + 84, ey + 6, color)
            Font.get_instance().draw(f"等级 {role.Level}", 18, ex + 84, ey + 32,
                                     (200, 220, 255, 255))
            text = entry["text"]
            if self.mode == 1 and selected:
                text = "已选择"
            if text:
                Font.get_instance().draw(text, 18, ex + 84, ey + 54,
                                         (160, 255, 160, 255) if "使用中" in text
                                         or text == "已选择" else (255, 150, 150, 255))
        if self.mode == 1:
            for j, (label, offset) in enumerate((("全选", 200), ("确定", 300))):
                by = y + 370
                if self.cursor == count + j:
                    eng.fill_color((90, 70, 20, 190), x + offset, by, 100, 40)
                Font.get_instance().draw(label, 26, x + offset + 20, by + 4)
        if self.message:
            Font.get_instance().draw(self.message, 24, x + 20, y + 330,
                                     (255, 200, 120, 255))
        hint = "方向键选择  Enter 确认  Esc 取消" if self.mode == 0 else \
            "Enter 勾选  A 全选  O 确定  Esc 取消"
        Font.get_instance().draw(hint, 20, x + 20, y + h - 30, (180, 220, 255, 255))




class ItemPanel(UIPanel):
    """Ported from src/UIItem.cpp with 10 categories and 7x3 icon grid."""

    ITEM_EACH_LINE = 7
    LINE_COUNT = 3
    CATEGORIES = ["劇情", "武器", "防具", "藥品", "屬性",
                  "拳掌", "御劍", "耍刀", "特殊", "內功"]

    def __init__(self, save, slot: int = -1, role_id: int | None = None):
        super().__init__(save, "物品")
        self.slot = slot
        self.role_id = role_id
        self.x = 300
        self.y = 0
        self.w = 960
        self.h = 710
        self.focus = 0
        self.active_child = 0
        self.leftup_index = 0
        self.max_leftup = 0
        self.category = 0
        self.available = []
        self.current_item = None
        self.current_state = None
        self.chooser = None
        self.message = ""
        self.used_item_id = None
        self.force_item_type = set()
        self.drag_item_id = -1
        self.drag_slot = -1
        self.drag_pos = (0, 0)
        self.drag_start = (0, 0)
        self.drag_moved = False
        self.dropped_item_id = None
        self.clear_current_item_after_drag_ok = False
        self.try_role_id = None
        self._check_current_item()

    def get_item_detail_type(self, item) -> int:
        if item is None:
            return -1
        item_type = int(item.ItemType)
        if item_type == 0:
            return 0
        if item_type == 1:
            return 1 if int(item.EquipType) == 0 else 2
        if item_type == 3:
            return 3
        if item_type == 4:
            return 4
        if item_type == 2:
            magic = self.save.magic_def(item.MagicID) if item.MagicID > 0 else None
            if magic is not None and int(magic.HurtType) == 0:
                detail = int(magic.MagicType) + 4
                return detail if 0 <= detail < len(self.CATEGORIES) else 9
            return 9
        return 0

    def _visible_categories(self) -> list[int]:
        if not self.force_item_type:
            return list(range(len(self.CATEGORIES)))
        allowed = [i for i in range(len(self.CATEGORIES)) if i in self.force_item_type]
        return allowed or list(range(len(self.CATEGORIES)))

    def ge_items_by_type(self, item_type: int):
        from . import types

        self.available = []
        role = self.save.role_state(self.role_id) if self.role_id is not None else None
        for iid, cnt in self.save.bag:
            iid, cnt = int(iid), int(cnt)
            if iid < 0 or cnt <= 0:
                continue
            item = self.save.item_def(iid)
            if item is None or self.get_item_detail_type(item) != item_type:
                continue
            if role is None or types.can_use_item(role, item):
                self.available.append(item)

    def _check_current_item(self):
        allowed = self._visible_categories()
        if self.category not in allowed:
            self.category = allowed[0]
        self.category = max(0, min(len(self.CATEGORIES) - 1, self.category))
        self.ge_items_by_type(self.category)
        count = len(self.available)
        self.max_leftup = ((count + self.ITEM_EACH_LINE - 1) // self.ITEM_EACH_LINE
                           - self.LINE_COUNT) * self.ITEM_EACH_LINE
        if self.max_leftup < 0:
            self.max_leftup = 0
        self.leftup_index = max(0, min(self.leftup_index, self.max_leftup))
        self.active_child = max(0, min(20, self.active_child))
        index = self.active_child + self.leftup_index
        if 0 <= index < count:
            self.current_item = self.available[index]
            from . import types

            self.current_state = types.ItemState(
                self.current_item, user=self.save.item_user(self.current_item.ID))
        else:
            self.current_item = None
            self.current_state = None

    def move_item_cursor(self, direct: str):
        if direct == "left":
            if self.active_child > 0:
                self.active_child -= 1
            elif self.leftup_index > 0:
                self.leftup_index -= self.ITEM_EACH_LINE
                self.active_child = self.ITEM_EACH_LINE - 1
        elif direct == "right":
            if self.active_child < self.LINE_COUNT * self.ITEM_EACH_LINE - 1:
                self.active_child += 1
            else:
                self.leftup_index += self.ITEM_EACH_LINE
                if self.leftup_index <= self.max_leftup:
                    self.active_child = self.ITEM_EACH_LINE * (self.LINE_COUNT - 1)
        elif direct == "up":
            if self.active_child < self.ITEM_EACH_LINE and self.leftup_index == 0:
                self.focus = 0
            elif self.active_child < self.ITEM_EACH_LINE:
                self.leftup_index -= self.ITEM_EACH_LINE
            else:
                self.active_child -= self.ITEM_EACH_LINE
        elif direct == "down":
            if self.active_child < self.ITEM_EACH_LINE * (self.LINE_COUNT - 1):
                self.active_child += self.ITEM_EACH_LINE
            else:
                self.leftup_index += self.ITEM_EACH_LINE
        self._check_current_item()

    def _consume(self, item_id: int, count: int = 1):
        self.save.remove_item(item_id, count)
        self._check_current_item()

    def _apply_to_role(self, rid: int) -> bool:
        from . import types

        item = self.current_item
        if item is None:
            return False
        role = self.save.role_state(rid)
        if role is None or not types.can_use_item(role, item):
            if role is not None:
                self.message = f"{role.Name} 無法使用 {item.Name}"
            return False
        item_type = int(item.ItemType)
        if item_type == 3:
            types.use_item(role, item)
            self.save.write_role_state(role)
            self._consume(int(item.ID), 1)
            self.message = f"{role.Name} 使用了 {item.Name}"
            return True
        if item_type in (1, 2):
            role_cache = {int(role.ID): role}
            item_cache = {int(item.ID): types.ItemState(
                item, user=self.save.item_user(item.ID))}

            def get_role(role_id):
                role_id = int(role_id)
                if role_id < 0:
                    return None
                if role_id not in role_cache:
                    state = self.save.role_state(role_id)
                    if state is None:
                        return None
                    role_cache[role_id] = state
                return role_cache[role_id]

            def get_item(item_id):
                item_id = int(item_id)
                if item_id < 0:
                    return None
                if item_id not in item_cache:
                    base = self.save.item_def(item_id)
                    if base is None:
                        return None
                    item_cache[item_id] = types.ItemState(
                        base, user=self.save.item_user(item_id))
                return item_cache[item_id]

            types.equip(role, item_cache[int(item.ID)], get_role, get_item)
            for state in role_cache.values():
                self.save.write_role_state(state)
            for item_id, proxy in item_cache.items():
                self.save.set_item_user(item_id, proxy.User)
            self._check_current_item()
            verb = "裝備" if item_type == 1 else "修煉"
            self.message = f"{role.Name} {verb}了 {item.Name}"
            return True
        return False

    def on_pressed_ok(self):
        item = self.current_item
        if item is None:
            return
        self.message = ""
        item_type = int(item.ItemType)
        if item_type == 0:
            self.used_item_id = int(item.ID)
            self.result = 1000 + int(item.ID)
            return
        if item_type == 4:
            return
        if item_type in (1, 2, 3):
            try_role_id = getattr(self, "try_role_id", None)
            if try_role_id is not None:
                from . import types

                role = self.save.role_state(try_role_id)
                if role is not None and types.can_use_item(
                        role, self.current_state or item):
                    self._apply_to_role(try_role_id)
                return
            if self.role_id is not None:
                if self._apply_to_role(self.role_id):
                    self.used_item_id = int(item.ID)
                    self.result = 0
                return
            self.chooser = TeamMenu(self.save, self.current_state or item, mode=0)
            if not self.chooser.entries:
                self.message = self.chooser.message or "無人可使用"
                self.chooser = None

    def _slot_at(self, ux: int, uy: int):
        if self.y + 100 <= uy <= self.y + 100 + 3 * 85:
            col = int((ux - (self.x + 40)) / 85)
            row = int((uy - (self.y + 100)) / 85)
            if 0 <= col < 7 and 0 <= row < 3:
                return row * 7 + col
        return None

    def handle_mouse(self, e, ux: int, uy: int) -> bool:
        if self.chooser is not None:
            if e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT:
                self.chooser.handle_mouse(ux, uy, self.x, self.y, self.w, self.h)
                self._after_chooser()
            return True
        if e.type == events.EVENT_MOUSE_MOTION:
            if self.drag_item_id >= 0:
                self.drag_pos = (ux, uy)
                if abs(ux - self.drag_start[0]) > 4 or abs(uy - self.drag_start[1]) > 4:
                    self.drag_moved = True
                return True
            return False
        if e.type == events.EVENT_MOUSE_BUTTON_DOWN and e.button == events.BUTTON_LEFT:
            slot = self._slot_at(ux, uy)
            if slot is not None:
                self.active_child = slot
                self.focus = 1
                self._check_current_item()
                if self.current_item is not None:
                    self.drag_item_id = int(self.current_item.ID)
                    self.drag_slot = slot
                    self.drag_start = (ux, uy)
                    self.drag_pos = (ux, uy)
                    self.drag_moved = False
                    self.dropped_item_id = None
                    return True
            if self.y + 20 <= uy <= self.y + 60:
                for n, cat in enumerate(self._visible_categories()):
                    tx = self.x + 40 + n * 64
                    if tx <= ux <= tx + 64:
                        self.category = cat
                        self.focus = 0
                        self._check_current_item()
                        return True
            return False
        if e.type != events.EVENT_MOUSE_BUTTON_UP or e.button != events.BUTTON_LEFT:
            return False
        if self.drag_item_id >= 0:
            item_id = self.drag_item_id
            moved = self.drag_moved
            inside = (self.x <= ux <= self.x + self.w and
                      self.y <= uy <= self.y + self.h)
            self.drag_item_id = -1
            self.drag_slot = -1
            self.drag_moved = False
            if moved:
                self.dropped_item_id = item_id
                if inside and self.current_item is not None:
                    self.clear_current_item_after_drag_ok = True
                    self.on_pressed_ok()
                    self.clear_current_item_after_drag_ok = False
                return True
            self.on_pressed_ok()
            return True
        return False

    def _after_chooser(self):
        chooser = self.chooser
        if chooser is None or not chooser.done:
            return
        self.chooser = None
        if chooser.cancelled:
            return
        if chooser.mode == 0 and chooser.role_id is not None:
            self._apply_to_role(chooser.role_id)

    @staticmethod
    def _signed(label: str, value: int):
        return f"{label}{value:+d}"

    def _wrap_props(self, props, color, x, y, size=20):
        if not props:
            return 0
        lines = 1
        cx = 10
        cy = 0
        for text in props:
            length = size * Font.get_text_draw_size(text) // 2 + size
            if cx + length > 700:
                cx = 10
                cy += size + 5
                lines += 1
            Font.get_instance().draw(text, size, x + cx, y + cy, color)
            cx += length
        return lines

    def _draw_property(self):
        item = self.current_item
        if item is None:
            return
        x, y = self.x, self.y
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        font.draw(item.Name, 24, x + 10, y + 370, (255, 255, 255, 255))
        font.draw(str(self.save.bag_count(int(item.ID))), 24, x + 260, y + 370,
                  (255, 255, 255, 255))
        uid = self.save.item_user(int(item.ID)) if int(item.ItemType) in (1, 2) else -1
        user = self.save.role_state(uid) if uid >= 0 else None
        if user is not None:
            tm.render_texture("head", int(user.HeadID), x + 660, y + 355,
                              RenderInfo(), 64, 64)
            font.draw(user.Name, 18, x + 720, y + 370, (255, 255, 255, 255))
            font.draw("正在使用", 18, x + 720, y + 390, (255, 215, 0, 255))
        lines = font.draw(item.Introduction, 20, x + 20, y + 400, (255, 255, 255, 255))
        cy = 410 + 20 * lines
        compass_id = self.save.special_item("CompassItemID", 182) \
            if hasattr(self.save, "special_item") else 182
        if int(item.ID) == compass_id:
            pos = f"當前坐標 {self.save.base.MainMapX}, {self.save.base.MainMapY}"
            ln = self._wrap_props([pos], (255, 215, 0, 255), x, y + cy)
            cy += ln * 20 + 10
        if int(item.ItemType) == 0:
            return
        gold = []
        for label, attr in (
            ("生命", "AddHP"), ("生命最大值", "AddMaxHP"), ("內力", "AddMP"),
            ("內力最大值", "AddMaxMP"), ("體力", "AddPhysicalPower"),
            ("中毒", "AddPoison"), ("攻擊", "AddAttack"), ("輕功", "AddSpeed"),
            ("防禦", "AddDefence"), ("醫療", "AddMedicine"),
            ("用毒", "AddUsePoison"), ("解毒", "AddDetoxification"),
            ("抗毒", "AddAntiPoison"), ("拳掌", "AddFist"),
            ("御劍", "AddSword"), ("耍刀", "AddKnife"),
            ("特殊兵器", "AddUnusual"), ("暗器", "AddHiddenWeapon"),
            ("武學常識", "AddKnowledge"), ("品德", "AddMorality"),
            ("攻擊帶毒", "AddAttackWithPoison"),
        ):
            value = int(getattr(item, attr, 0) or 0)
            if value:
                gold.append(self._signed(label, value))
        if int(item.ChangeMPType) == 2:
            gold.append("改變內力性質+1")
        if int(item.AddAttackTwice) == 1:
            gold.append("左右互搏+1")
        if item.MagicID > 0:
            magic = self.save.magic_def(item.MagicID)
            if magic is not None:
                gold.append(f"練出武功{magic.Name}")
        ln = self._wrap_props(gold, (255, 215, 0, 255), x, y + cy)
        if int(item.ItemType) in (3, 4):
            return
        cy += ln * 20 + 10
        purple = []
        if int(item.OnlySuitableRole) >= 0:
            r = self.save.role_by_id.get(int(item.OnlySuitableRole))
            if r is not None:
                purple.append(f"僅限{r.get('Name', '')}")
        for label, attr in (
            ("內力", "NeedMP"), ("攻擊", "NeedAttack"), ("輕功", "NeedSpeed"),
            ("醫療", "NeedMedicine"), ("用毒", "NeedUsePoison"),
            ("解毒", "NeedDetoxification"), ("拳掌", "NeedFist"),
            ("御劍", "NeedSword"), ("耍刀", "NeedKnife"),
            ("特殊兵器", "NeedUnusual"), ("暗器", "NeedHiddenWeapon"),
            ("資質", "NeedIQ"),
        ):
            value = int(getattr(item, attr, 0) or 0)
            if value:
                purple.append(f"{label}{value}")
        if int(item.NeedMPType) == 0:
            purple.append("需陽性內力")
        if int(item.NeedMPType) == 1:
            purple.append("需陰性內力")
        if int(item.NeedExp) != 0:
            purple.append(f"需要經驗{int(item.NeedExp)}")
        if int(item.NeedMaterial) >= 0:
            purple.append(f"需要材料{self.save.item_name(int(item.NeedMaterial))}")
        ln = self._wrap_props(purple, (224, 170, 255, 255), x, y + cy)
        cy += ln * 20 + 10
        cyan = []
        for i in range(5):
            make = int(item.MakeItem[i]) if i < len(item.MakeItem) else -1
            count = int(item.MakeItemCount[i]) if i < len(item.MakeItemCount) else 0
            if make >= 0 and count != 0:
                cyan.append(self.save.item_name(make))
        self._wrap_props(cyan, (51, 250, 255, 255), x, y + cy)

    def draw(self):
        self.nine.draw((self.x, self.y, self.w, self.h))
        if self.chooser is not None:
            self.chooser.draw(self.x, self.y, self.w, self.h)
            return
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        eng = Engine.get_instance()
        x, y = self.x, self.y
        for n, cat in enumerate(self._visible_categories()):
            label = self.CATEGORIES[cat]
            tx = x + 40 + n * 64
            if cat == self.category:
                color = (255, 225, 150, 255) if self.focus == 0 else (220, 200, 130, 255)
                eng.fill_color((90, 70, 20, 150), tx - 4, y + 18, 64, 34)
            else:
                color = (220, 220, 220, 255)
            font.draw(label, 22, tx, y + 22, color)
        for i in range(21):
            bx = x + 40 + (i % 7) * 85
            by = y + 100 + (i // 7) * 85
            index = i + self.leftup_index
            item = self.available[index] if 0 <= index < len(self.available) else None
            if self.focus == 1 and i == self.active_child:
                eng.fill_color((90, 70, 20, 160), bx, by, 80, 80)
                eng.fill_color((255, 225, 150, 255), bx, by + 78, 80, 3)
            if item is not None:
                tm.render_texture("item", int(item.ID), bx + 8, by + 8,
                                  RenderInfo(), 64, 64)
        self._draw_property()
        if self.message:
            font.draw(self.message, 20, x + 20, y + self.h - 62, (255, 200, 120, 255))
        hint = ("←→ 切換分類  ↓ 進入物品  Esc 返回" if self.focus == 0
                else "←→↑↓ 移動  Enter 確認  拖拽圖標可選目標  Esc 返回")
        font.draw(hint, 18, x + 20, y + self.h - 32, (180, 220, 255, 255))
        if self.drag_item_id >= 0:
            tm.render_texture("item", int(self.drag_item_id),
                              int(self.drag_pos[0]) - 32, int(self.drag_pos[1]) - 32,
                              RenderInfo(alpha=128), 64, 64)

    def handle_key(self, key: int) -> bool:
        if self.chooser is not None:
            self.chooser.handle_key(key)
            self._after_chooser()
            return True
        self.message = ""
        if self.focus == 0:
            allowed = self._visible_categories()
            if key in (events.K_LEFT, ord("a")):
                pos = allowed.index(self.category) if self.category in allowed else 0
                self.category = allowed[(pos - 1) % len(allowed)]
                self._check_current_item()
            elif key in (events.K_RIGHT, ord("d")):
                pos = allowed.index(self.category) if self.category in allowed else 0
                self.category = allowed[(pos + 1) % len(allowed)]
                self._check_current_item()
            elif key in (events.K_DOWN, ord("s")):
                self.focus = 1
                self._check_current_item()
            return True
        if key in (events.K_LEFT, ord("a")):
            self.move_item_cursor("left")
        elif key in (events.K_RIGHT, ord("d")):
            self.move_item_cursor("right")
        elif key in (events.K_UP, ord("w")):
            self.move_item_cursor("up")
        elif key in (events.K_DOWN, ord("s")):
            self.move_item_cursor("down")
        elif key in (events.K_RETURN, events.K_SPACE):
            self.on_pressed_ok()
        return True


class TeamPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "队伍")
        self.slot = 0
        self.message = ""

    def _persist(self):
        slot = getattr(self.save, "slot", -1)
        try:
            slot = int(slot)
        except (TypeError, ValueError):
            slot = -1
        if hasattr(self.save, "save_all"):
            self.save.save_all(slot if slot >= 0 else 0)
        elif hasattr(self.save, "write"):
            self.save.write(0, base=self.save.base)

    def _swap(self, a: int, b: int) -> bool:
        if not (0 <= a < 6 and 0 <= b < 6):
            return False
        team = self.save.base.Team
        if int(team[a]) < 0 or int(team[b]) < 0:
            return False
        team[a], team[b] = team[b], team[a]
        self._persist()
        return True

    def handle_key(self, key: int) -> bool:
        self.message = ""
        if key == events.K_UP:
            self.slot = (self.slot - 1) % 6
            return True
        if key == events.K_DOWN:
            self.slot = (self.slot + 1) % 6
            return True
        if key in (events.K_LEFT, ord("a")):
            if self._swap(self.slot, self.slot - 1):
                self.slot -= 1
            else:
                self.message = "该位置无法换位"
            return True
        if key in (events.K_RIGHT, ord("d")):
            if self._swap(self.slot, self.slot + 1):
                self.slot += 1
            else:
                self.message = "该位置无法换位"
            return True
        if key == events.K_DELETE and self.slot > 0:
            team = self.save.base.Team
            if int(team[self.slot]) >= 0:
                for i in range(self.slot, 5):
                    team[i] = team[i + 1]
                team[5] = -1
                self._persist()
                self.message = "已移出队伍"
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            self.message = "物品目标请在“物品”面板选择"
            return True
        return False

    def draw(self):
        self.draw_bg()
        tm = TextureManager.get_instance()
        team = self.save.base.Team
        for slot in range(6):
            y = self.y + 80 + slot * 68
            if slot == self.slot:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 6, self.w - 60, 62)
            rid = int(team[slot])
            if rid < 0:
                Font.get_instance().draw(f"{slot + 1}. 空位", 22, self.x + 50, y + 16,
                                         (170, 170, 170, 255))
                continue
            role = self.save.role_by_id.get(rid)
            if not role:
                continue
            tm.render_texture("head", int(role.get("HeadID", 0) or 0), self.x + 40, y,
                              RenderInfo(), 56, 56)
            Font.get_instance().draw(
                f"{slot + 1}. {role.get('Name', '')}  等级 {role.get('Level', 0)}  "
                f"生命 {role.get('HP', 0)}/{role.get('MaxHP', 0)}  "
                f"内力 {role.get('MP', 0)}/{role.get('MaxMP', 0)}",
                21, self.x + 112, y + 16)
        if self.message:
            Font.get_instance().draw(self.message, 20, self.x + 30, self.y + self.h - 64,
                                     (255, 200, 120, 255))
        Font.get_instance().draw("↑↓ 选择  ←→ 与相邻队员换位  Delete 移出  Esc 返回", 20,
                                 self.x + 30, self.y + self.h - 32, (180, 220, 255, 255))


class SavePanel(UIPanel):
    def __init__(self, save, mode: int = 0):
        super().__init__(save, "存档")
        self.mode = int(mode)
        self.index = 1 if self.mode in (0, 1) else 0

    def _exists(self, slot: int) -> bool:
        return os.path.exists(self.save.slot_archive(slot)) or \
            (os.path.exists(self.save.slot_database(slot)) and
             os.path.getsize(self.save.slot_database(slot)) > 0)

    def _label(self, slot: int) -> str:
        return "自动" if slot == 11 else f"{slot:02d}"

    def _slot_range(self):
        if self.mode == 1:
            return 1, 10
        return 1, 11

    def draw(self):
        self.draw_bg()
        import time

        lo, hi = self._slot_range()
        count = hi - lo + 1
        for n in range(count):
            slot = lo + n
            row, col = n % 4, n // 4
            x = self.x + 40 + col * 210
            y = self.y + 90 + row * 64
            if slot == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170), x - 8, y - 6, 200, 54)
            state = "空"
            archive = self.save.slot_archive(slot)
            db = self.save.slot_database(slot)
            stamp = archive if os.path.exists(archive) else (db if os.path.exists(db) else "")
            if stamp and os.path.getsize(stamp) > 0:
                state = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(stamp)))
            Font.get_instance().draw(f"存档{self._label(slot)}  {state}", 20, x, y)
        hint = ("Enter 读取 / Esc 返回" if self.mode == 0
                else "Enter 写入 / Esc 返回")
        Font.get_instance().draw(f"{hint}   ↑↓←→ 选择", 20,
                                 self.x + 30, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        lo, hi = self._slot_range()
        count = hi - lo + 1
        pos = max(0, min(count - 1, self.index - lo))
        if key == events.K_UP:
            pos = (pos - 4) % count
        elif key == events.K_DOWN:
            pos = (pos + 4) % count
        elif key == events.K_LEFT:
            pos = (pos - 1) % count
        elif key == events.K_RIGHT:
            pos = (pos + 1) % count
        elif key in (events.K_RETURN, events.K_SPACE):
            if self.mode == 1:
                self.save.arrange_bag()
                self.result = 100 + self.index
            elif self._exists(self.index):
                self.result = self.index
            return True
        else:
            return False
        self.index = lo + pos
        return True










CONFIG_OPTIONS_V2 = [
    ("音樂音量", "music", "volume", [str(v) for v in range(0, 101, 10)]),
    ("戰鬥音效", "music", "volumewav", [str(v) for v in range(0, 101, 10)]),
    ("行走模式", "game", "smooth_walking", ["原版", "快速", "標準", "慢速"]),
    ("戰鬥模式", "game", "battle_mode", ["回合制", "半即時", "黑帝斯", "隻狼", "RTS"]),
    ("遠征隊規則", "game", "expedition33", ["關閉", "開啟"]),
    ("戰鬥畫法", "game", "battle_presentation", ["經典", "紙片"]),
    ("格擋輔助", "game", "easy_block", ["關閉", "開啟"]),
    ("直接勝利", "game", "battle_debug_win", ["關閉", "開啟"]),
    ("文字顯示", "game", "simplified_chinese", ["繁體", "簡體"]),
    ("手柄震動", "game", "controller_rumble", ["關閉", "開啟"]),
    ("虛擬手柄", "game", "use_virtual_stick", ["關閉", "開啟"]),
    ("時間系統", "game", "time_mode", ["變化", "正午", "子夜"]),
    ("貼圖左上高光", "game", "texture_top_left_highlight", ["關閉", "開啟"]),
    ("全屏", "game", "fullscreen", ["關閉", "開啟"]),
]




class ShopPanel(UIPanel):
    """Ported from src/UIShop.cpp."""

    SHOP_DONE = 2000
    SHOP_CANCEL = 2001

    def __init__(self, save, slot: int = -1, shop_index: int = 0):
        super().__init__(save, "商店")
        self.x = 300
        self.y = 120
        self.w = 680
        self.h = 430
        self.slot = slot
        self.shop_id = int(shop_index)
        self.index = 0
        self.plan = [0] * 5
        self.message = ""
        self.confirm = False
        self.confirm_index = 0
        self.first_press = 0

    def _shop(self):
        if not self.save.shop_list:
            return None
        if 0 <= self.shop_id < len(self.save.shop_list):
            return self.save.shop_list[self.shop_id]
        return None

    def _need_money(self) -> int:
        shop = self._shop()
        if shop is None:
            return 0
        return sum(int(shop["price"][i]) * int(self.plan[i]) for i in range(5))

    def _persist(self):
        saver = getattr(self.save, "save_all", None)
        if callable(saver):
            slot = self.slot if int(self.slot) >= 0 else int(getattr(self.save, "slot", -1))
            saver(slot if slot >= 0 else 0)
        elif hasattr(self.save, "write"):
            self.save.write(self.slot if int(self.slot) >= 0 else 0,
                            bag=self.save.bag, shops=self.save.shop_list)

    def _buy(self):
        shop = self._shop()
        if shop is None:
            return
        need = self._need_money()
        money_id = self.save.money_item_id() if hasattr(self.save, "money_item_id") \
            else self.save.MONEY_ITEM_ID
        if need > self.save.bag_count(money_id):
            self.message = "銀兩不足"
            return
        for i in range(5):
            count = int(self.plan[i])
            if count > 0:
                self.save.add_item(int(shop["items"][i]), count)
                shop["total"][i] = max(0, int(shop["total"][i]) - count)
        if need > 0:
            self.save.spend_money(need)
        self._persist()
        self.plan = [0] * 5
        self.result = self.SHOP_DONE

    def draw(self):
        self.draw_bg()
        font = Font.get_instance()
        eng = Engine.get_instance()
        x, y = self.x, self.y
        shop = self._shop()
        if shop is None:
            font.draw("沒有商店數據", 24, x + 40, y + 90)
            return
        gold = (255, 225, 150, 255)
        font.draw("物品                    價格    存貨    現有    計劃", 20,
                  x + 40, y + 68, (200, 170, 90, 255))
        money_id = self.save.money_item_id() if hasattr(self.save, "money_item_id") \
            else self.save.MONEY_ITEM_ID
        for i in range(5):
            item_id = int(shop["items"][i])
            row_y = y + 100 + i * 36
            if i == self.index:
                eng.fill_color((90, 70, 20, 170), x + 30, row_y - 5, self.w - 60, 34)
            name = self.save.item_name(item_id) if item_id >= 0 else ""
            owned = self.save.bag_count(item_id)
            text = (f"{name:<20.20} {int(shop['price'][i]):>6} "
                    f"{int(shop['total'][i]):>6} {owned:>6} {int(self.plan[i]):>6}")
            font.draw(text, 20, x + 44, row_y, gold if i == self.index else (230, 230, 230, 255))
        need = self._need_money()
        money = self.save.bag_count(money_id)
        font.draw(f"合計銀兩 {need:8d}", 22, x + 70, y + 292, (220, 220, 200, 255))
        color = (255, 110, 110, 255) if money < need else (220, 220, 200, 255)
        font.draw(f"現有銀兩 {money:8d}", 22, x + 70, y + 322, color)
        for j, label in enumerate(("確認", "取消", "清空")):
            bx = x + 350 + j * 82
            if self.index == 5 + j:
                eng.fill_color((90, 70, 20, 190), bx - 6, y + 270, 72, 34)
            font.draw(label, 22, bx, y + 276, gold if self.index == 5 + j else (225, 225, 225, 255))
        if self.message:
            font.draw(self.message, 22, x + 70, y + 356, (255, 180, 120, 255))
        font.draw("↑↓ 選擇  ←→ 數量  Enter 確認/按鈕（取消/清空）  Esc 返回", 18,
                  x + 20, y + self.h - 28, (180, 220, 255, 255))
        if self.confirm:
            eng.fill_color((0, 0, 0, 160), x + 150, y + 150, 380, 140)
            font.draw("確認購買？", 24, x + 250, y + 168, gold)
            for j, label in enumerate(("確認", "取消")):
                bx = x + 240 + j * 140
                if j == self.confirm_index:
                    eng.fill_color((90, 70, 20, 190), bx - 10, y + 220, 90, 36)
                font.draw(label, 24, bx, y + 226, gold if j == self.confirm_index else (230, 230, 230, 255))
            font.draw("←→ 選擇  Enter 確定  Esc 取消", 18, x + 210, y + 266,
                      (180, 220, 255, 255))

    def handle_key_up(self, key: int) -> bool:
        if key in (events.K_LEFT, events.K_RIGHT):
            self.first_press = 0
            return True
        return False

    def handle_key(self, key: int) -> bool:
        shop = self._shop()
        if shop is None:
            return False
        self.message = ""
        if self.confirm:
            if key in (events.K_LEFT, events.K_RIGHT, events.K_UP, events.K_DOWN):
                self.confirm_index = 1 - self.confirm_index
                return True
            if key in (events.K_RETURN, events.K_SPACE):
                if self.confirm_index == 0:
                    self.confirm = False
                    self._buy()
                else:
                    self.confirm = False
                return True
            if key == events.K_ESCAPE:
                self.confirm = False
            return True
        money_id = self.save.money_item_id() if hasattr(self.save, "money_item_id") \
            else self.save.MONEY_ITEM_ID
        if key in (events.K_LEFT, events.K_RIGHT) and self.index < 5:
            if self.first_press == 0 or self.first_press > 5:
                if key == events.K_LEFT:
                    if self.plan[self.index] > 0:
                        self.plan[self.index] -= 1
                else:
                    if self.plan[self.index] < int(shop["total"][self.index]):
                        self.plan[self.index] += 1
            self.first_press += 1
            return True
        if key in (events.K_UP, ord("w")):
            self.index = (self.index - 1) % 8
            return True
        if key in (events.K_DOWN, ord("s")):
            self.index = (self.index + 1) % 8
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            if self.index == 5:
                if self._need_money() > self.save.bag_count(money_id):
                    self.message = "銀兩不足"
                else:
                    self.confirm = True
                    self.confirm_index = 0
            elif self.index == 6:
                self.result = self.SHOP_CANCEL
            elif self.index == 7:
                self.plan = [0] * 5
            return True
        if key == events.K_ESCAPE:
            self.result = self.SHOP_CANCEL
            return True
        return False

    def handle_mouse(self, e, ux: int, uy: int) -> bool:
        if e.type != events.EVENT_MOUSE_BUTTON_UP or e.button != events.BUTTON_LEFT:
            return False
        x, y = self.x, self.y
        if self.confirm:
            if y + 210 <= uy <= y + 266:
                self.confirm_index = 0 if ux < x + 340 else 1
                return self.handle_key(events.K_RETURN)
            return True
        for i in range(5):
            if x + 30 <= ux <= x + self.w - 30 and y + 95 + i * 36 <= uy <= y + 130 + i * 36:
                self.index = i
                return True
        for j in range(3):
            bx = x + 344 + j * 82
            if bx <= ux <= bx + 72 and y + 270 <= uy <= y + 306:
                self.index = 5 + j
                return self.handle_key(events.K_RETURN)
        return False


class ConfigPanel(UIPanel):
    """Ported from src/UIConfig.cpp."""

    RESULT_CLOSE = 2002

    def __init__(self, save):
        super().__init__(save, "設置")
        self.x = 320
        self.y = 20
        self.w = 720
        self.h = 700
        self.index = 0
        self.values = [0] * len(CONFIG_OPTIONS_V2)
        self.initial_values = [0] * len(CONFIG_OPTIONS_V2)
        self.first_press = 0
        self._load_config()

    @staticmethod
    def _clamp_index(value: int, count: int) -> int:
        return max(0, min(value, count - 1))

    def _load_config(self):
        from ..core.config import GameUtil

        game = GameUtil.get_instance()
        for i, (label, section, key, options) in enumerate(CONFIG_OPTIONS_V2):
            default = 1 if (section == "game" and key == "texture_top_left_highlight") else 0
            if section == "game" and key == "smooth_walking":
                default = 2
            if section == "game" and key == "time_mode":
                default = 0 if game.get_int("game", "dynamic_day_night", 1) != 0 else 1
            value = game.get_int(section, key, default)
            if section == "music" and key in ("volume", "volumewav"):
                value //= 10
            value = self._clamp_index(value, len(options))
            if section == "game" and key == "battle_mode":
                raw = game.get_int("game", "battle_mode", 0)
                if raw != value:
                    game.config.set("game", "battle_mode", value)
            if section == "game" and key == "battle_debug_win":
                value = 1 if game.get_int("game", "battle_debug_win", 0) != 0 else 0
            self.values[i] = value
        self.initial_values = list(self.values)

    def _save_config(self):
        from ..core.audio import Audio
        from ..core.config import GameUtil
        from ..framework.node import RunNode

        game = GameUtil.get_instance()
        for i, (label, section, key, options) in enumerate(CONFIG_OPTIONS_V2):
            value = self.values[i]
            raw = value * 10 if section == "music" and key in ("volume", "volumewav") else value
            game.config.set(section, key, str(raw))
            if section == "music" and key == "volume":
                Audio.get_instance().set_volume(raw)
            elif section == "music" and key == "volumewav":
                Audio.get_instance().set_volume_wav(raw)
            elif section == "game" and key == "simplified_chinese":
                Font.get_instance().set_simplified(raw)
            elif section == "game" and key == "fullscreen":
                Engine.get_instance().set_fullscreen(raw != 0)
            elif section == "game" and key == "texture_top_left_highlight":
                Engine.get_instance().set_texture_top_left_highlight_enabled(raw != 0)
            elif section == "game" and key == "use_virtual_stick":
                RunNode.set_use_virtual_stick(raw)
        game.config.save()

    def _change_option(self, index: int, delta: int):
        if not (0 <= index < len(CONFIG_OPTIONS_V2)):
            return
        count = len(CONFIG_OPTIONS_V2[index][3])
        self.values[index] = (self.values[index] + delta) % count

    def draw(self):
        self.nine.draw((self.x, self.y, self.w, self.h))
        font = Font.get_instance()
        eng = Engine.get_instance()
        x, y = self.x, self.y
        for i, (label, section, key, options) in enumerate(CONFIG_OPTIONS_V2):
            row_y = y + 20 + i * 40
            if i == self.index:
                eng.fill_color((90, 70, 20, 180), x + 30, row_y - 4, self.w - 60, 34)
            color = (255, 225, 150, 255) if i == self.index else (230, 230, 230, 255)
            font.draw(label, 24, x + 50, row_y, color)
            value_x = x + 380
            font.draw("<", 24, value_x - 24, row_y, color)
            font.draw(options[self.values[i]], 24, value_x + 40, row_y, color)
            font.draw(">", 24, value_x + 180, row_y, color)
        for j, label in enumerate(("確認", "取消")):
            bx = x + 240 + j * 140
            idx = len(CONFIG_OPTIONS_V2) + j
            if idx == self.index:
                eng.fill_color((90, 70, 20, 190), bx - 10,
                               y + 16 + len(CONFIG_OPTIONS_V2) * 40, 96, 36)
            font.draw(label, 26, bx + 14, y + 20 + len(CONFIG_OPTIONS_V2) * 40,
                      (255, 225, 150, 255) if idx == self.index else (230, 230, 230, 255))
        font.draw("↑↓ 選擇  ←→ 修改  Enter 確認/取消", 20, x + 50, y + self.h - 32,
                  (180, 220, 255, 255))

    def handle_key_up(self, key: int) -> bool:
        if key in (events.K_LEFT, events.K_RIGHT):
            self.first_press = 0
            return True
        return False

    def handle_key(self, key: int) -> bool:
        total = len(CONFIG_OPTIONS_V2) + 2
        if key in (events.K_UP, ord("w")):
            self.index = (self.index - 1) % total
            return True
        if key in (events.K_DOWN, ord("s")):
            self.index = (self.index + 1) % total
            return True
        if key in (events.K_LEFT, events.K_RIGHT) and self.index < len(CONFIG_OPTIONS_V2):
            if self.first_press == 0 or self.first_press > 5:
                self._change_option(self.index, -1 if key == events.K_LEFT else 1)
            self.first_press += 1
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            if self.index == len(CONFIG_OPTIONS_V2):
                self._save_config()
                self.result = self.RESULT_CLOSE
            elif self.index == len(CONFIG_OPTIONS_V2) + 1:
                self.result = self.RESULT_CLOSE
            else:
                self._change_option(self.index, 1)
            return True
        return False

    def handle_mouse(self, e, ux: int, uy: int) -> bool:
        if e.type != events.EVENT_MOUSE_BUTTON_UP or e.button != events.BUTTON_LEFT:
            return False
        x, y = self.x, self.y
        for i in range(len(CONFIG_OPTIONS_V2)):
            row_y = y + 16 + i * 40
            if x + 30 <= ux <= x + self.w - 30 and row_y <= uy <= row_y + 36:
                if x + 360 <= ux < x + 420:
                    self._change_option(i, -1)
                elif ux >= x + 600:
                    self._change_option(i, 1)
                else:
                    self.index = i
                return True
        for j in range(2):
            bx = x + 230 + j * 140
            by = y + 16 + len(CONFIG_OPTIONS_V2) * 40
            if bx <= ux <= bx + 110 and by <= uy <= by + 40:
                self.index = len(CONFIG_OPTIONS_V2) + j
                return self.handle_key(events.K_RETURN)
        return False


KEY_FIELDS = [
    ("Left", "左"), ("Up", "上"), ("Right", "右"), ("Down", "下"),
    ("Light", "轻"), ("Heavy", "重"), ("Long", "远"), ("Slash", "劈"),
    ("Item", "物品"),
]


class KeyPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "按键")
        from .keyconfig import load_keys

        self.keys = load_keys()
        self.index = 0
        self.capture = None
        self.message = ""

    def draw(self):
        self.draw_bg()
        from .keyconfig import key_to_display

        for i, (field, label) in enumerate(KEY_FIELDS):
            y = self.y + 80 + i * 42
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 4, self.w - 60, 38)
            text = f"{label}    {key_to_display(getattr(self.keys, field))}"
            Font.get_instance().draw(text, 24, self.x + 60, y)
        for i, text in ((9, "保存"), (10, "取消")):
            y = self.y + 80 + i * 42
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 4, self.w - 60, 38)
            Font.get_instance().draw(text, 24, self.x + 60, y)
        if self.message:
            Font.get_instance().draw(self.message, 22, self.x + 50, self.y + self.h - 72,
                                     (255, 220, 140, 255))
        Font.get_instance().draw("↑↓ 选择  Enter 改键/保存/取消", 20,
                                 self.x + 50, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        from .keyconfig import from_pygame_code, save_keys

        if self.capture is not None:
            idx = self.capture
            self.capture = None
            field = KEY_FIELDS[idx][0]
            setattr(self.keys, field, from_pygame_code(key))
            self.message = "已修改，选择“保存”生效"
            return True
        if key == events.K_UP:
            self.index = (self.index - 1) % 11
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % 11
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            if self.index < len(KEY_FIELDS):
                self.capture = self.index
                self.message = "请按下新的按键"
            elif self.index == 9:
                save_keys(self.keys)
                self.message = "按键已保存"
            else:
                self.message = ""
        return True


class UIOverlay(RunNode):
    """Ported from src/UI.cpp: top tabs, six left Head cards and system menu."""

    TABS = ["狀態", "物品", "系統"]
    TAB_TEXTURES = [122, 124, 125]
    SYSTEM_ITEMS = ["讀取進度", "保存進度", "遊戲配置", "離開遊戲"]
    EXIT_ITEMS = ["我點錯了", "離開遊戲", "返回開頭"]
    RESULT_QUIT = 2003
    RESULT_RETURN_TITLE = 2004

    def __init__(self, save, slot: int = -1, shop_index: int | None = None):
        super().__init__()
        self.save = save
        self.slot = slot
        self.dark_ = 1
        self.used_item_id = None
        self.shop_mode = shop_index is not None
        self.shop_panel = ShopPanel(save, slot, shop_index or 0) if self.shop_mode else None
        self.status_panel = StatusPanel(save)
        self.item_panel = ItemPanel(save, slot)
        self.team_panel = TeamPanel(save)
        self.save_panel = None
        self.config_panel = None
        self.key_panel = KeyPanel(save)
        self.panels = [self.status_panel, self.item_panel, self.team_panel,
                       self.shop_panel or ShopPanel(save, slot, 0),
                       SavePanel(save, 0), ConfigPanel(save), self.key_panel]
        self.tab = 0
        self.focus = 0
        self.system_index = 0
        self.system_sub = None
        self.system_sub_kind = None
        self.exit_index = 0
        self.menu_rects = []
        self.tab_rects = []
        self.head_rects = []
        self.mouse_ui = None
        self.load_panel = None
        slots = self._team_slots()
        self.head_slot = slots[0] if slots else -1
        if not self.shop_mode:
            page = int(os.environ.get("KYS_UI_PAGE", "0") or 0)
            if page in (0, 1):
                self.tab = page
                self.focus = 1
            elif page >= 2:
                self.tab = 2
                self.focus = 0
        self._sync_status_head()

    def _team_slots(self):
        return [i for i, t in enumerate(self.save.base.Team) if int(t) >= 0]

    def _rid_at(self, slot: int):
        if slot is None or not (0 <= int(slot) < 6):
            return None
        rid = int(self.save.base.Team[int(slot)])
        return rid if rid >= 0 else None

    def _sync_status_head(self):
        if self.tab == 0 and self.focus == 1:
            rid = self.status_panel._role_id()
            slots = self._team_slots()
            if rid is not None and rid in slots:
                self.head_slot = slots.index(rid)
        rid = self._rid_at(self.head_slot)
        if self.tab == 0:
            self.status_panel.set_selected_role(rid)
        else:
            self.status_panel.set_selected_role(None)

    def _select_head(self, slot: int):
        if slot not in self._team_slots():
            return
        self.head_slot = int(slot)
        if self.tab == 0:
            self.status_panel.set_selected_role(self._rid_at(slot))
        try:
            from ..core.trace import record

            record("ui.head", slot=int(slot), role_id=self._rid_at(slot), tab=self.tab)
        except Exception:
            pass

    def _switch_tab(self, tab: int):
        if not (0 <= tab < 3):
            return
        self.tab = tab
        try:
            from ..core.trace import record

            record("ui.tab", tab=tab)
        except Exception:
            pass
        self.system_sub = None
        self.system_sub_kind = None
        self.save_panel = None
        self.config_panel = None
        self.focus = 1 if tab in (0, 1) else 0
        self.item_panel.try_role_id = None
        self._sync_status_head()

    def current_panel(self):
        if self.shop_mode:
            return self.shop_panel
        if self.tab == 0:
            return self.status_panel
        if self.tab == 1:
            return self.item_panel
        if self.system_sub is not None:
            return self.system_sub
        return None

    def _head_rect(self, slot: int):
        return pygame.Rect(20, 60 + slot * 90, 250, 90)

    def _head_under(self, ux: int, uy: int):
        for slot in self._team_slots():
            if self._head_rect(slot).collidepoint(ux, uy):
                return slot
        return None

    def _update_try_role(self, ux, uy):
        self.mouse_ui = (ux, uy) if ux is not None else None
        if self.tab == 1:
            slot = self._head_under(ux, uy) if self.mouse_ui else None
            self.item_panel.try_role_id = self._rid_at(slot) if slot is not None else None
        else:
            self.item_panel.try_role_id = None

    def _draw_tabs(self):
        tm = TextureManager.get_instance()
        font = Font.get_instance()
        eng = Engine.get_instance()
        self.tab_rects = []
        for i, name in enumerate(self.TABS):
            x, y = 10 + 80 * i, 10
            rect = pygame.Rect(x, y, 72, 34)
            self.tab_rects.append(rect)
            if i == self.tab and not self.shop_mode:
                eng.fill_color((90, 70, 20, 190), x - 2, y - 2, 74, 38)
            tex = tm.get_texture("title", self.TAB_TEXTURES[i])
            if tex is not None:
                tm.render_texture(tex, x, y, RenderInfo(alpha=192 if i != self.tab else 255))
            font.draw(name, 18, x + 4, y + 6,
                      (255, 225, 150, 255) if i == self.tab else (220, 220, 220, 255))

    def _draw_head(self, slot: int):
        from . import types
        from .types import max_values

        rid = self._rid_at(slot)
        if rid is None:
            return
        role = self.save.role_state(rid)
        if role is None:
            return
        x, y = 20, 60 + slot * 90
        font = Font.get_instance()
        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        dim = False
        text = ""
        if self.tab == 0:
            dim = slot != self.head_slot
        elif self.tab == 1:
            item = self.item_panel.current_item
            if item is not None:
                if role.Equip0 == item.ID or role.Equip1 == item.ID \
                        or role.PracticeItem == item.ID:
                    text = "使用中"
                if types.can_use_item(role, item):
                    dim = False
                else:
                    dim = True
            else:
                dim = True
        elif self.tab == 2:
            dim = False
        color = (128, 128, 128) if dim else (255, 255, 255)
        alpha = 128 if dim else 255
        if role.HP <= 0:
            color = (color[0] // 4, color[1] // 4, color[2] // 4)
        color = (max(0, color[0] - 2 * max(0, role.Poison)),
                 color[1],
                 max(0, color[2] - 2 * max(0, role.Poison)))
        tex = tm.get_texture("title", 102)
        if tex is not None:
            tm.render_texture(tex, x, y, RenderInfo(c=(color[0], color[1], color[2], 255)))
        else:
            eng.fill_color((*color, 180), x, y, 250, 90)
        tm.render_texture("head", int(role.HeadID), x + 10, y,
                          RenderInfo(c=(color[0], color[1], color[2], 255)), 64, 64)
        if text:
            font.draw_with_box(text, 18, x + 20, y + 65,
                               (255, 255, 255, 255), 255, 192)
        font.draw(role.Name, 16, x + 117, y + 9, (255, 255, 255, 255), alpha)
        font.draw(str(role.Level), 16, x + 99, y + 5, (250, 200, 50, 255), alpha)
        hp = max(0, min(role.HP, role.MaxHP))
        if role.MaxHP > 0:
            eng.fill_color((196, 25, 16, alpha), x + 96, y + 32,
                           max(0, 138 * hp // role.MaxHP), 9)
        font.draw(f"{hp:3d}/{role.MaxHP:3d}", 16, x + 138, y + 28,
                  (250, 200, 50, 255), alpha)
        if role.MaxMP > 0:
            c = (200, 200, 200)
            c_text = (255, 255, 255)
            if role.MPType == 0:
                c, c_text = (112, 12, 112), (240, 150, 240)
            elif role.MPType == 1:
                c, c_text = (224, 180, 32), (250, 200, 50)
            eng.fill_color((*c, alpha), x + 96, y + 48,
                           max(0, 138 * role.MP // role.MaxMP), 9)
            font.draw(f"{role.MP:3d}/{role.MaxMP:3d}", 16, x + 138, y + 44,
                      (*c_text, 255), alpha)
        pp = max(0, min(100, role.PhysicalPower))
        eng.fill_color((128, 128, 255, alpha), x + 115, y + 65,
                       max(0, 83 * pp // 100), 9)
        font.draw(str(role.PhysicalPower), 16, x + 154, y + 61,
                  (250, 200, 50, 255), alpha)

    def draw(self):
        if self.shop_mode:
            self.shop_panel.draw()
            return
        self._draw_tabs()
        for slot in self._team_slots():
            self._draw_head(slot)
        if self.tab == 0:
            self._sync_status_head()
            self.status_panel.draw()
            hint = "↑↓ 選擇角色  Enter 進入操作  Esc 關閉"
        elif self.tab == 1:
            self.item_panel.draw()
            hint = "滑鼠懸停頭像選目標  Enter 確認  Esc 關閉"
        else:
            self._draw_system()
            hint = "←→ 選擇  Enter 確認  Esc 關閉"
        Font.get_instance().draw(hint, 20, 20, 700, (180, 220, 255, 255))

    def _draw_system(self):
        font = Font.get_instance()
        eng = Engine.get_instance()
        if self.system_sub is not None:
            self.system_sub.draw()
            return
        if self.system_sub_kind == "exit":
            for i, label in enumerate(self.EXIT_ITEMS):
                y = 100 + i * 40
                if i == self.exit_index:
                    eng.fill_color((90, 70, 20, 190), 756, y - 4, 190, 36)
                font.draw(label, 24, 760, y,
                          (255, 225, 150, 255) if i == self.exit_index else (230, 230, 230, 255))
            return
        for i, label in enumerate(self.SYSTEM_ITEMS):
            x, y = 400 + 120 * i, 50
            if i == self.system_index:
                eng.fill_color((90, 70, 20, 180), x - 8, y - 6, 112, 38)
            font.draw(label, 24, x, y,
                      (255, 225, 150, 255) if i == self.system_index else (230, 230, 230, 255))

    def _open_system_sub(self, index: int):
        if index == 0:
            self.save_panel = SavePanel(self.save, mode=0)
            self.system_sub = self.save_panel
            self.system_sub_kind = "load"
        elif index == 1:
            self.save_panel = SavePanel(self.save, mode=1)
            self.system_sub = self.save_panel
            self.system_sub_kind = "save"
        elif index == 2:
            self.config_panel = ConfigPanel(self.save)
            self.system_sub = self.config_panel
            self.system_sub_kind = "config"
        elif index == 3:
            self.system_sub = None
            self.system_sub_kind = "exit"
            self.exit_index = 0

    def _close_system_sub(self):
        self.system_sub = None
        self.system_sub_kind = None
        self.save_panel = None
        self.config_panel = None

    def _finish_panel(self, panel):
        if panel is None or panel.result < 0:
            return False
        if hasattr(panel, "used_item_id"):
            self.used_item_id = panel.used_item_id
        self.exit_with_result(panel.result)
        return True

    def _handle_sub_result(self):
        sub = self.system_sub
        if sub is None or sub.result < 0:
            return False
        if isinstance(sub, ConfigPanel):
            if sub.result == ConfigPanel.RESULT_CLOSE:
                self._close_system_sub()
                return True
        if isinstance(sub, SavePanel):
            result = sub.result
            if 100 <= result < 200 or 0 <= result < 100:
                self.exit_with_result(result)
                return True
        return False

    def _deal_system_key(self, key: int):
        if self.system_sub is not None:
            if key == events.K_ESCAPE:
                self._close_system_sub()
                return
            self.system_sub.handle_key(key)
            self._handle_sub_result()
            return
        if self.system_sub_kind == "exit":
            if key in (events.K_UP, ord("w")):
                self.exit_index = (self.exit_index - 1) % len(self.EXIT_ITEMS)
            elif key in (events.K_DOWN, ord("s")):
                self.exit_index = (self.exit_index + 1) % len(self.EXIT_ITEMS)
            elif key in (events.K_RETURN, events.K_SPACE):
                if self.exit_index == 0:
                    self.system_sub_kind = None
                elif self.exit_index == 1:
                    Engine.get_instance().stop = True
                    self.exit_with_result(self.RESULT_QUIT)
                else:
                    self.exit_with_result(self.RESULT_RETURN_TITLE)
            elif key == events.K_ESCAPE:
                self.system_sub_kind = None
            return
        if key in (events.K_LEFT, events.K_UP, ord("a"), ord("w")):
            self.system_index = (self.system_index - 1) % len(self.SYSTEM_ITEMS)
        elif key in (events.K_RIGHT, events.K_DOWN, ord("d"), ord("s")):
            self.system_index = (self.system_index + 1) % len(self.SYSTEM_ITEMS)
        elif key in (events.K_RETURN, events.K_SPACE):
            self._open_system_sub(self.system_index)
        elif key == events.K_ESCAPE:
            self.exit_with_result(-1)

    def _deal_system_mouse(self, e, ux: int, uy: int):
        if self.system_sub is not None:
            if hasattr(self.system_sub, "handle_mouse"):
                self.system_sub.handle_mouse(e, ux, uy)
                self._handle_sub_result()
            return
        if e.type != events.EVENT_MOUSE_BUTTON_UP or e.button != events.BUTTON_LEFT:
            return
        if self.system_sub_kind == "exit":
            for i in range(len(self.EXIT_ITEMS)):
                if 756 <= ux <= 950 and 96 + i * 40 <= uy <= 132 + i * 40:
                    self.exit_index = i
                    self._deal_system_key(events.K_RETURN)
                    return
            return
        for i in range(len(self.SYSTEM_ITEMS)):
            x, y = 392 + 120 * i, 44
            if x <= ux <= x + 112 and y <= uy <= y + 38:
                self.system_index = i
                self._deal_system_key(events.K_RETURN)
                return

    def deal_event(self, e):
        if self.shop_mode:
            if e.type == events.EVENT_KEY_DOWN:
                if e.key == events.K_ESCAPE:
                    self.exit_with_result(-1)
                    return
                self.shop_panel.handle_key(e.key)
            elif e.type == events.EVENT_KEY_UP:
                self.shop_panel.handle_key_up(e.key)
            elif e.type in (events.EVENT_MOUSE_BUTTON_UP, events.EVENT_MOUSE_BUTTON_DOWN,
                            events.EVENT_MOUSE_MOTION):
                inside, ux, uy = Engine.get_instance().window_to_ui_space(e.x, e.y, False)
                if inside:
                    self.shop_panel.handle_mouse(e, ux, uy)
            if self.shop_panel.result >= 0:
                if self.shop_panel.result == ShopPanel.SHOP_CANCEL:
                    self.exit_with_result(-1)
                else:
                    self.exit_with_result(0)
            return
        key = e.key if e.type in (events.EVENT_KEY_DOWN, events.EVENT_KEY_UP) else 0
        if e.type == events.EVENT_KEY_DOWN and key in (ord("1"), ord("2"), ord("3")):
            self._switch_tab(key - ord("1"))
            return
        if e.type in (events.EVENT_MOUSE_BUTTON_UP, events.EVENT_MOUSE_BUTTON_DOWN,
                      events.EVENT_MOUSE_MOTION):
            inside, ux, uy = Engine.get_instance().window_to_ui_space(e.x, e.y, False)
            if not inside:
                return
            if e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT:
                for i, rect in enumerate(self.tab_rects):
                    if rect.collidepoint(ux, uy):
                        self._switch_tab(i)
                        return
            self._update_try_role(ux, uy)
            if e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT \
                    and self.tab == 0:
                slot = self._head_under(ux, uy)
                if slot is not None:
                    self._select_head(slot)
                    self.focus = 0
                    return
            if self.tab == 0:
                if self.status_panel.chooser is not None or self.status_panel.submenu:
                    self.status_panel.handle_key(events.K_UNKNOWN)
                return
            if self.tab == 1:
                self.item_panel.handle_mouse(e, ux, uy)
                self._finish_panel(self.item_panel)
                return
            if self.tab == 2:
                self._deal_system_mouse(e, ux, uy)
            return
        if e.type == events.EVENT_KEY_UP:
            if self.tab == 2 and self.system_sub is not None \
                    and hasattr(self.system_sub, "handle_key_up"):
                self.system_sub.handle_key_up(key)
            elif self.tab == 1:
                self.item_panel.handle_key_up(key) if hasattr(self.item_panel, "handle_key_up") else None
            return
        if e.type != events.EVENT_KEY_DOWN:
            return
        if self.tab == 0:
            if self.focus == 0:
                slots = self._team_slots()
                if not slots:
                    return
                try:
                    pos = slots.index(self.head_slot)
                except ValueError:
                    pos = 0
                if key in (events.K_UP, ord("w")):
                    self._select_head(slots[(pos - 1) % len(slots)])
                elif key in (events.K_DOWN, ord("s")):
                    self._select_head(slots[(pos + 1) % len(slots)])
                elif key in (events.K_RETURN, events.K_SPACE, events.K_RIGHT):
                    self.focus = 1
                    self._sync_status_head()
                elif key == events.K_ESCAPE:
                    self.exit_with_result(-1)
            else:
                if key == events.K_ESCAPE:
                    self.focus = 0
                    self._sync_status_head()
                else:
                    self.status_panel.handle_key(key)
                    self._sync_status_head()
            return
        if self.tab == 1:
            if key == events.K_ESCAPE:
                if self.item_panel.chooser is not None:
                    self.item_panel.handle_key(key)
                    return
                self.exit_with_result(-1)
                return
            self.item_panel.handle_key(key)
            self._finish_panel(self.item_panel)
            return
        if self.tab == 2:
            self._deal_system_key(key)

