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


class StatusPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "状态")
        self.members = [i for i, t in enumerate(save.base.Team) if t >= 0]

    def _role(self):
        if not self.members:
            return None
        idx = self.members[self.index % len(self.members)]
        return self.save.role_by_id.get(int(self.save.base.Team[idx]))

    def draw(self):
        self.draw_bg()
        if not self.members:
            Font.get_instance().draw("队伍为空", 24, self.x + 40, self.y + 90)
            return
        role = self._role()
        if not role:
            return
        tm = TextureManager.get_instance()
        tm.render_texture("head", int(role.get("HeadID", 0)), self.x + 40, self.y + 90,
                          RenderInfo(), 160, 160)
        x = self.x + 230
        y = self.y + 90
        Font.get_instance().draw(f"{role.get('Name', '')}  等级 {role.get('Level', 0)}", 28, x, y,
                                 (255, 230, 170, 255))
        lines = [
            f"生命 {role.get('HP', 0)} / {role.get('MaxHP', 0)}",
            f"内力 {role.get('MP', 0)} / {role.get('MaxMP', 0)}",
            f"攻击 {role.get('Attack', 0)}   防御 {role.get('Defence', 0)}   轻功 {role.get('Speed', 0)}",
            f"拳掌 {role.get('Fist', 0)}   御剑 {role.get('Sword', 0)}   耍刀 {role.get('Knife', 0)}",
            f"特殊 {role.get('Unusual', 0)}   暗器 {role.get('HiddenWeapon', 0)}   医毒 {role.get('Medicine', 0)}",
            f"用毒 {role.get('UsePoison', 0)}   解毒 {role.get('Detoxification', 0)}   抗毒 {role.get('AntiPoison', 0)}",
            f"资质 {role.get('IQ', 0)}   品德 {role.get('Morality', 0)}   声望 {role.get('Fame', 0)}",
        ]
        for i, text in enumerate(lines):
            Font.get_instance().draw(text, 22, x, y + 44 + i * 30)
        from .types import MAX_MAGIC_LEVEL_INDEX

        magics = []
        for i in range(10):
            mid = _opt_int(role.get(f"MagicID{i}", -1))
            lv = _opt_int(role.get(f"MagicLevel{i}", 0), 0)
            if mid > 0 and mid in self.save.magic_index:
                level_index = max(0, min(MAX_MAGIC_LEVEL_INDEX, int(lv / 100)))
                magics.append(f"{self.save.magic_name(mid)}{level_index + 1}")
        Font.get_instance().draw("武功：" + ("  ".join(magics) if magics else "无"), 22,
                                 x, y + 44 + len(lines) * 30)
        equip_lines = []
        for label, key in (("修炼", "PracticeItem"), ("武器", "Equip0"), ("防具", "Equip1")):
            iid = _opt_int(role.get(key, -1))
            if iid >= 0 and iid in self.save.item_index:
                equip_lines.append(f"{label}: {self.save.item_name(iid)}")
        Font.get_instance().draw("  ".join(equip_lines), 20, x,
                                 y + 44 + len(lines) * 30 + 30,
                                 (220, 220, 200, 255))
        Font.get_instance().draw(f"{self.index + 1}/{len(self.members)}  ↑↓ 切换", 20,
                                 self.x + self.w - 220, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        if key == events.K_UP:
            self.index = (self.index - 1) % max(1, len(self.members))
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % max(1, len(self.members))
            return True
        return False


ITEM_TYPE_NAMES = {0: "剧情", 1: "装备", 2: "秘籍", 3: "药品", 4: "属性"}


class ItemPanel(UIPanel):
    def __init__(self, save, slot: int = -1):
        super().__init__(save, "物品")
        self.slot = slot
        self.entries = []
        self.index = 0
        self.offset = 0
        self.member = 0
        self.members = [i for i, t in enumerate(save.base.Team) if int(t) >= 0]
        self.message = ""
        self.used_item_id = None
        self._rebuild()

    def _role_id(self):
        if not self.members:
            return None
        idx = self.members[self.member % len(self.members)]
        return int(self.save.base.Team[idx])

    def _role_state(self):
        rid = self._role_id()
        if rid is None:
            return None
        return self.save.role_state(rid)

    def _item(self):
        if not self.entries:
            return None, None
        _, item_id, _ = self.entries[self.index]
        item = self.save.item_def(item_id)
        if item is None:
            return None, None
        from .types import ItemState

        return item, ItemState(item, user=self.save.item_user(item_id))

    def _rebuild(self):
        self.entries = [(i, int(iid), int(cnt)) for i, (iid, cnt) in enumerate(self.save.bag)
                        if int(iid) >= 0 and int(cnt) > 0]
        if self.entries:
            self.index %= len(self.entries)
        else:
            self.index = 0

    def _consume(self, item_id: int, count: int = 1):
        self.save.remove_item(item_id, count)
        self._rebuild()

    def _apply(self) -> bool:
        from . import types

        if not self.entries:
            return False
        item, item_state = self._item()
        if item is None:
            self.message = "物品数据不存在"
            return False
        item_type = int(item.ItemType)
        if item_type == 0:
            self.used_item_id = int(item.ID)
            self.result = 1000 + int(item.ID)
            return True
        if item_type == 4:
            self.message = ""
            return True
        role = self._role_state()
        if role is None:
            self.message = "队伍为空"
            return False
        if not types.can_use_item(role, item):
            self.message = f"{role.Name} 无法使用 {item.Name}"
            return False
        if item_type == 3:
            before = role.Name
            types.use_item(role, item)
            self.save.write_role_state(role)
            self._consume(int(item.ID), 1)
            self.message = f"{before} 使用了 {item.Name}"
            return True
        if item_type in (1, 2):
            role_cache = {int(role.ID): role}
            item_cache = {int(item.ID): item_state}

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

            types.equip(role, item_state, get_role, get_item)
            for role_id, state in role_cache.items():
                self.save.write_role_state(state)
            for item_id, proxy in item_cache.items():
                self.save.set_item_user(item_id, proxy.User)
            self._rebuild()
            verb = "装备" if item_type == 1 else "修炼"
            self.message = f"{role.Name} {verb}了 {item.Name}"
            return True
        return False

    def draw(self):
        self.draw_bg()
        tm = TextureManager.get_instance()
        if not self.entries:
            Font.get_instance().draw("背包为空", 24, self.x + 40, self.y + 90)
            return
        visible = 8
        if self.index < self.offset:
            self.offset = self.index
        if self.index >= self.offset + visible:
            self.offset = self.index - visible + 1
        for row in range(visible):
            pos = self.offset + row
            if pos >= len(self.entries):
                break
            item_id, count = self.entries[pos][1], self.entries[pos][2]
            y = self.y + 90 + row * 46
            if pos == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 4, self.w - 60, 44)
            tm.render_texture("item", item_id, self.x + 40, y, RenderInfo(), 40, 40)
            item = self.save.item_def(item_id)
            type_name = ITEM_TYPE_NAMES.get(int(item.ItemType), "?") if item else "?"
            Font.get_instance().draw(self.save.item_name(item_id), 22, self.x + 100, y + 4)
            Font.get_instance().draw(f"[{type_name}]", 20, self.x + 430, y + 6)
            Font.get_instance().draw(f"x{count}", 22, self.x + 560, y + 4)
        item, item_state = self._item()
        role = self._role_state()
        target = role.Name if role else "无"
        if item is not None:
            from . import types

            usable = role is not None and types.can_use_item(role, item)
            info = (f"{item.Name}  [{ITEM_TYPE_NAMES.get(int(item.ItemType), '?')}]  "
                    f"目标: {target}")
            Font.get_instance().draw(info, 22, self.x + 30, self.y + self.h - 130,
                                     (255, 230, 170, 255))
            if int(item.ItemType) in (1, 2, 3):
                state = "可使用" if usable else "不可使用"
                Font.get_instance().draw(state, 20, self.x + self.w - 160,
                                         self.y + self.h - 128,
                                         (160, 255, 160, 255) if usable else (255, 140, 140, 255))
            Font.get_instance().draw(item.Introduction, 20,
                                     self.x + 30, self.y + self.h - 98, (220, 220, 200, 255))
        if self.message:
            Font.get_instance().draw(self.message, 20, self.x + 30, self.y + self.h - 70,
                                     (255, 200, 120, 255))
        Font.get_instance().draw(
            f"{self.index + 1}/{len(self.entries)}  ↑↓ 选择  ←→ 目标({target})  "
            f"Enter 使用  D 丢弃",
            20, self.x + 30, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        self.message = ""
        if key == events.K_UP:
            self.index = (self.index - 1) % max(1, len(self.entries))
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % max(1, len(self.entries))
            return True
        if key in (events.K_LEFT, events.K_RIGHT) and self.members:
            self.member = (self.member + (1 if key == events.K_RIGHT else -1)) % len(self.members)
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            self._apply()
            return True
        if key == ord("d") and self.entries:
            self._consume(self.entries[self.index][1], 1)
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
    CATEGORIES = ["剧情", "武器", "防具", "药品", "属性",
                  "拳掌", "御剑", "耍刀", "特殊", "内功"]

    def __init__(self, save, slot: int = -1, role_id: int | None = None):
        super().__init__(save, "物品")
        self.slot = slot
        self.role_id = role_id
        self.x = 140
        self.y = 20
        self.w = 1000
        self.h = 690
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
        if self.force_item_type and len(self.force_item_type) == 1:
            self.category = int(next(iter(self.force_item_type)))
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
            self.current_state = __import__(
                "kys.game.types", fromlist=["ItemState"]).ItemState(
                self.current_item,
                user=self.save.item_user(self.current_item.ID))
        else:
            self.current_item = None
            self.current_state = None

    def _clamp_cursor(self):
        self.leftup_index = max(0, min(self.leftup_index, self.max_leftup))
        self.active_child = max(0, min(20, self.active_child))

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
        if role is None:
            return False
        if not types.can_use_item(role, item):
            self.message = f"{role.Name} 无法使用 {item.Name}"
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
            for role_id, state in role_cache.items():
                self.save.write_role_state(state)
            for item_id, proxy in item_cache.items():
                self.save.set_item_user(item_id, proxy.User)
            self._check_current_item()
            verb = "装备" if item_type == 1 else "修炼"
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
            self.chooser = TeamMenu(self.save, self.current_state or item, mode=0)
            if not self.chooser.entries:
                self.message = self.chooser.message or "无人可使用"
                self.chooser = None

    def handle_mouse(self, e, ux: int, uy: int) -> bool:
        from ..core import events

        if e.type != events.EVENT_MOUSE_BUTTON_UP or e.button != events.BUTTON_LEFT:
            return False
        if self.chooser is not None:
            self.chooser.handle_mouse(ux, uy, self.x, self.y, self.w, self.h)
            self._after_chooser()
            return True
        self.message = ""
        if self.y + 20 <= uy <= self.y + 60:
            for i in range(len(self.CATEGORIES)):
                tx = self.x + 40 + i * 64
                if tx <= ux <= tx + 64:
                    self.category = i
                    self.focus = 0
                    self._check_current_item()
                    return True
        if self.y + 100 <= uy <= self.y + 100 + 3 * 85:
            col = int((ux - (self.x + 40)) / 85)
            row = int((uy - (self.y + 100)) / 85)
            if 0 <= col < 7 and 0 <= row < 3:
                self.active_child = row * 7 + col
                self.focus = 1
                self._check_current_item()
                if self.current_item is not None:
                    self.on_pressed_ok()
                return True
        return False

    def _after_chooser(self):
        chooser = self.chooser
        if chooser is None:
            return
        if not chooser.done:
            return
        self.chooser = None
        if chooser.cancelled:
            return
        if chooser.mode == 0 and chooser.role_id is not None:
            self._apply_to_role(chooser.role_id)

    def _add_prop(self, props: list, label: str, value: int, signed: bool = True):
        if value != 0:
            props.append(f"{label}{value:+d}" if signed else f"{label}{value}")

    def _draw_props(self, props: list, color, x: int, y: int, size: int = 20) -> int:
        if not props:
            return 0
        line = 1
        cx = 10
        cy = 0
        for text in props:
            length = size * Font.get_text_draw_size(text) // 2 + size
            if cx + length > 700:
                cx = 10
                cy += size + 5
                line += 1
            Font.get_instance().draw(text, size, x + cx, y + cy, color)
            cx += length
        return line

    def _draw_property(self):
        item = self.current_item
        if item is None:
            return
        x, y = self.x, self.y
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        count = self.save.bag_count(int(item.ID))
        font.draw(item.Name, 24, x + 10, y + 370, (255, 255, 255, 255))
        font.draw(str(count), 24, x + 260, y + 370, (255, 255, 255, 255))
        user_role = None
        if int(item.ItemType) in (1, 2):
            uid = self.save.item_user(int(item.ID))
            if uid >= 0:
                user_role = self.save.role_state(uid)
        if user_role is not None:
            tm.render_texture("head", int(user_role.HeadID), x + 660, y + 355,
                              RenderInfo(), 64, 64)
            font.draw(user_role.Name, 18, x + 720, y + 370, (255, 255, 255, 255))
            font.draw("正在使用", 18, x + 720, y + 390, (255, 215, 0, 255))
        lines = font.draw(item.Introduction, 20, x + 20, y + 400,
                          (255, 255, 255, 255))
        bottom_y = 400 + 20 * lines
        cy = 410 + 20 * lines
        compass_id = 182
        if hasattr(self.save, "special_item"):
            compass_id = self.save.special_item("CompassItemID", 182)
        if int(item.ID) == compass_id:
            pos = f"当前坐标 {self.save.base.MainMapX}, {self.save.base.MainMapY}"
            l = self._draw_props([pos], (255, 215, 0, 255), x, y + cy)
            bottom_y = max(bottom_y, cy + l * 20)
            cy += l * 20 + 10
        if int(item.ItemType) == 0:
            return
        gold = []
        for label, attr in (
            ("生命", "AddHP"), ("生命最大值", "AddMaxHP"), ("内力", "AddMP"),
            ("内力最大值", "AddMaxMP"), ("体力", "AddPhysicalPower"),
            ("中毒", "AddPoison"), ("攻击", "AddAttack"), ("轻功", "AddSpeed"),
            ("防御", "AddDefence"), ("医疗", "AddMedicine"),
            ("用毒", "AddUsePoison"), ("解毒", "AddDetoxification"),
            ("抗毒", "AddAntiPoison"), ("拳掌", "AddFist"),
            ("御剑", "AddSword"), ("耍刀", "AddKnife"),
            ("特殊兵器", "AddUnusual"), ("暗器", "AddHiddenWeapon"),
            ("武学常识", "AddKnowledge"), ("品德", "AddMorality"),
            ("攻击带毒", "AddAttackWithPoison"),
        ):
            self._add_prop(gold, label, int(getattr(item, attr, 0) or 0))
        if int(item.ChangeMPType) == 2:
            self._add_prop(gold, "改变内力性质", 1)
        if int(item.AddAttackTwice) == 1:
            self._add_prop(gold, "左右互搏", 1)
        if item.MagicID > 0:
            magic = self.save.magic_def(item.MagicID)
            if magic is not None:
                self._add_prop(gold, f"练出武功{magic.Name}", 1)
        l = self._draw_props(gold, (255, 215, 0, 255), x, y + cy)
        bottom_y = max(bottom_y, cy + l * 20)
        if int(item.ItemType) in (3, 4):
            return
        cy += l * 20 + 10
        purple = []
        if int(item.OnlySuitableRole) >= 0:
            role = self.save.role_by_id.get(int(item.OnlySuitableRole))
            if role is not None:
                self._add_prop(purple, f"仅限{role.get('Name', '')}", 1)
        for label, attr in (
            ("内力", "NeedMP"), ("攻击", "NeedAttack"), ("轻功", "NeedSpeed"),
            ("医疗", "NeedMedicine"), ("用毒", "NeedUsePoison"),
            ("解毒", "NeedDetoxification"), ("拳掌", "NeedFist"),
            ("御剑", "NeedSword"), ("耍刀", "NeedKnife"),
            ("特殊兵器", "NeedUnusual"), ("暗器", "NeedHiddenWeapon"),
            ("资质", "NeedIQ"),
        ):
            value = int(getattr(item, attr, 0) or 0)
            if value != 0:
                purple.append(f"{label}{value}")
        if int(item.NeedMPType) == 0:
            purple.append("需阳性内力")
        if int(item.NeedMPType) == 1:
            purple.append("需阴性内力")
        if int(item.NeedExp) != 0:
            purple.append(f"需要经验{int(item.NeedExp)}")
        if int(item.NeedMaterial) >= 0:
            purple.append(f"需要材料{self.save.item_name(int(item.NeedMaterial))}")
        l = self._draw_props(purple, (224, 170, 255, 255), x, y + cy)
        bottom_y = max(bottom_y, cy + l * 20)
        cy += l * 20 + 10
        cyan = []
        for i in range(5):
            make = int(item.MakeItem[i]) if i < len(item.MakeItem) else -1
            make_count = int(item.MakeItemCount[i]) if i < len(item.MakeItemCount) else 0
            if make >= 0 and make_count != 0:
                cyan.append(self.save.item_name(make))
        self._draw_props(cyan, (51, 250, 255, 255), x, y + cy)

    def draw(self):
        self.nine.draw((self.x, self.y, self.w, self.h))
        if self.chooser is not None:
            self.chooser.draw(self.x, self.y, self.w, self.h)
            return
        font = Font.get_instance()
        tm = TextureManager.get_instance()
        eng = Engine.get_instance()
        x, y = self.x, self.y
        for i, label in enumerate(self.CATEGORIES):
            tx = x + 40 + i * 64
            if i == self.category:
                color = (255, 225, 150, 255) if self.focus == 0 else (220, 200, 130, 255)
                eng.fill_color((90, 70, 20, 150), tx - 4, y + 18, 64, 34)
            else:
                color = (220, 220, 220, 255)
            font.draw(label, 22, tx, y + 22, color)
        for i in range(self.LINE_COUNT * self.ITEM_EACH_LINE):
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
        if self.focus == 1 and self.current_item is not None:
            font.draw(self.CATEGORIES[self.category], 18, x + 40, y + 350,
                      (255, 225, 150, 255))
        self._draw_property()
        if self.message:
            font.draw(self.message, 20, x + 20, y + self.h - 62,
                      (255, 200, 120, 255))
        hint = "←→ 切换分类 / 移动  ↑↓ 移动/进入  Enter 确认  Esc 返回"
        if self.focus == 0:
            hint = "←→ 切换分类  ↓ 进入物品  Esc 返回"
        font.draw(hint, 18, x + 20, y + self.h - 32, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        if self.chooser is not None:
            self.chooser.handle_key(key)
            self._after_chooser()
            return True
        self.message = ""
        if self.focus == 0:
            if key in (events.K_LEFT, ord("a")):
                self.category = (self.category - 1) % len(self.CATEGORIES)
                self._check_current_item()
            elif key in (events.K_RIGHT, ord("d")):
                self.category = (self.category + 1) % len(self.CATEGORIES)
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
        elif key == events.K_DELETE and self.current_item is not None:
            self._consume(int(self.current_item.ID), 1)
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
    def __init__(self, save):
        super().__init__(save, "存档")
        self.index = 0

    def _exists(self, slot: int) -> bool:
        return os.path.exists(self.save.slot_archive(slot)) or \
            (os.path.exists(self.save.slot_database(slot)) and
             os.path.getsize(self.save.slot_database(slot)) > 0)

    def _label(self, slot: int) -> str:
        return "自动" if slot == 11 else f"{slot:02d}"

    def draw(self):
        self.draw_bg()
        import time

        for slot in range(12):
            row, col = slot % 4, slot // 4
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
        Font.get_instance().draw("Enter 读取   S 写入(00-10)   ↑↓←→ 选择   Esc 返回", 20,
                                 self.x + 30, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        if key == events.K_UP:
            self.index = (self.index - 4) % 12
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 4) % 12
            return True
        if key == events.K_LEFT:
            self.index = (self.index - 1) % 12
            return True
        if key == events.K_RIGHT:
            self.index = (self.index + 1) % 12
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            if self._exists(self.index):
                self.result = self.index
                return True
        if key == ord("s") and self.index <= 10:
            self.save.arrange_bag()
            self.result = 100 + self.index
            return True
        return False


class ShopPanel(UIPanel):
    def __init__(self, save, slot: int = -1, shop_index: int = 0):
        super().__init__(save, "商店")
        self.slot = slot
        self.shop = int(shop_index) % len(save.shop_list) if save.shop_list else 0
        self.index = 0
        self.plan = [0] * 5
        self.message = ""

    def _shop(self):
        return self.save.shop_list[self.shop % len(self.save.shop_list)]

    def _need_money(self) -> int:
        shop = self._shop()
        return sum(shop["price"][i] * self.plan[i] for i in range(5))

    def _buy(self):
        if not self.save.shop_list:
            return
        shop = self._shop()
        need = self._need_money()
        if need <= 0:
            return
        if need > self.save.bag_count(self.save.MONEY_ITEM_ID):
            self.message = "银两不足"
            return
        for i in range(5):
            if self.plan[i] > 0:
                self.save.add_item(shop["items"][i], self.plan[i])
                shop["total"][i] = max(0, shop["total"][i] - self.plan[i])
        self.save.spend_money(need)
        if self.slot >= 0:
            self.save.write(self.slot, bag=self.save.bag, shops=self.save.shop_list)
        self.plan = [0] * 5
        self.message = f"购买成功，花费 {need} 两"

    def draw(self):
        self.draw_bg()
        if not self.save.shop_list:
            Font.get_instance().draw("没有商店数据", 24, self.x + 40, self.y + 90)
            return
        shop = self._shop()
        tm = TextureManager.get_instance()
        Font.get_instance().draw("名称                 价格    存货    现有   计划", 20,
                                 self.x + 40, self.y + 70, (200, 170, 90, 255))
        for i in range(5):
            item_id = shop["items"][i]
            y = self.y + 100 + i * 54
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 6, self.w - 60, 50)
            if item_id >= 0:
                tm.render_texture("item", item_id, self.x + 40, y, RenderInfo(), 44, 44)
                Font.get_instance().draw(self.save.item_name(item_id), 22, self.x + 100, y + 6)
                owned = self.save.bag_count(item_id)
                Font.get_instance().draw(f"{shop['price'][i]:>6}", 22, self.x + 440, y + 6)
                Font.get_instance().draw(f"{shop['total'][i]:>6}", 22, self.x + 540, y + 6)
                Font.get_instance().draw(f"{owned:>6}", 22, self.x + 640, y + 6)
                Font.get_instance().draw(f"{self.plan[i]:>6}", 22, self.x + 740, y + 6)
        need = self._need_money()
        money = self.save.bag_count(self.save.MONEY_ITEM_ID)
        color = (255, 120, 120, 255) if money < need else (220, 220, 200, 255)
        Font.get_instance().draw(f"合计 {need}    现有银两 {money}", 22,
                                 self.x + 40, self.y + 400, color)
        Font.get_instance().draw(self.message, 20, self.x + 40, self.y + 436, (180, 255, 180, 255))
        Font.get_instance().draw(
            f"商店 {self.shop + 1}/{len(self.save.shop_list)}  PgUp/PgDn 切店  "
            f"↑↓ 选择  ←→ 数量  Enter 购买  C 清空",
            18, self.x + 30, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        if not self.save.shop_list:
            return False
        shop = self._shop()
        if key in (events.K_PAGEUP, events.K_PAGEDOWN):
            self.shop = (self.shop + (1 if key == events.K_PAGEDOWN else -1)) % len(self.save.shop_list)
            self.plan = [0] * 5
            self.index = 0
            return True
        if key == events.K_UP:
            self.index = (self.index - 1) % 5
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % 5
            return True
        if key == events.K_LEFT:
            self.plan[self.index] = max(0, self.plan[self.index] - 1)
            return True
        if key == events.K_RIGHT:
            self.plan[self.index] = min(shop["total"][self.index],
                                        self.plan[self.index] + 1)
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            self._buy()
            return True
        if key == ord("c"):
            self.plan = [0] * 5
            self.message = ""
            return True
        return False


VOLUME_OPTIONS = [str(v) for v in range(0, 101, 10)]
CONFIG_OPTIONS = [
    ("音乐音量", "music", "volume", VOLUME_OPTIONS, 50),
    ("音效音量", "music", "volumewav", VOLUME_OPTIONS, 50),
    ("移动方式", "game", "smooth_walking", ["原版", "平滑", "特快", "慢速"], 2),
    ("战斗方式", "game", "battle_mode", ["回合制", "半即时", "即时", "挂机", "RTS"], 0),
    ("远征33", "game", "expedition33", ["关闭", "开启"], 0),
    ("战斗表现", "game", "battle_presentation", ["原版", "影片"], 0),
    ("简单格挡", "game", "easy_block", ["关闭", "开启"], 0),
    ("直接胜利", "game", "battle_debug_win", ["关闭", "开启"], 0),
    ("简体显示", "game", "simplified_chinese", ["繁体", "简体"], 0),
    ("手柄震动", "game", "controller_rumble", ["关闭", "开启"], 0),
    ("虚拟手柄", "game", "use_virtual_stick", ["关闭", "开启"], 0),
    ("时间系统", "game", "time_mode", ["动态", "白天", "黑夜"], 0),
    ("左上高亮", "game", "texture_top_left_highlight", ["关闭", "开启"], 1),
    ("全屏", "game", "fullscreen", ["关闭", "开启"], 0),
]


class ConfigPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "设置")
        self.index = 0
        self.values = [0] * len(CONFIG_OPTIONS)
        self._load()

    def _load(self):
        from ..core.config import GameUtil

        game = GameUtil.get_instance()
        for i, (label, section, key, options, default) in enumerate(CONFIG_OPTIONS):
            if key in ("volume", "volumewav"):
                raw = game.get_int(section, key, default)
                value = max(0, min(len(options) - 1, int(raw / 10)))
            else:
                raw = game.get_int(section, key, default)
                if key == "smooth_walking" and raw == 2:
                    value = 2
                else:
                    value = max(0, min(len(options) - 1, raw))
            self.values[i] = value

    def _apply(self, index: int):
        from ..core.audio import Audio
        from ..core.config import GameUtil

        label, section, key, options, default = CONFIG_OPTIONS[index]
        game = GameUtil.get_instance()
        value = self.values[index]
        raw = value * 10 if key in ("volume", "volumewav") else value
        game.config.set(section, key, raw)
        if key == "volume":
            try:
                Audio.get_instance().set_volume(raw)
            except Exception:
                pass
        elif key == "volumewav":
            try:
                Audio.get_instance().set_volume_wav(raw)
            except Exception:
                pass
        elif key == "simplified_chinese":
            Font.get_instance().set_simplified(value)
            Font.get_instance().clear_buffer()
        elif key == "fullscreen":
            fn = getattr(Engine.get_instance(), "set_fullscreen", None)
            if callable(fn):
                fn(value != 0)
        game.config.save()

    def draw(self):
        self.draw_bg()
        for i, (label, section, key, options, default) in enumerate(CONFIG_OPTIONS):
            y = self.y + 70 + i * 30
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 4, self.w - 60, 28)
            color = (255, 225, 150, 255) if i == self.index else (230, 230, 230, 255)
            value = options[self.values[i]]
            Font.get_instance().draw(f"{label}    {value}", 20, self.x + 50, y, color)
        Font.get_instance().draw("↑↓ 选择   ←→ 修改   Esc 返回", 20,
                                 self.x + 50, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        if key == events.K_UP:
            self.index = (self.index - 1) % len(CONFIG_OPTIONS)
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % len(CONFIG_OPTIONS)
            return True
        if key not in (events.K_LEFT, events.K_RIGHT):
            return False
        count = len(CONFIG_OPTIONS[self.index][3])
        delta = 1 if key == events.K_RIGHT else -1
        self.values[self.index] = (self.values[self.index] + delta) % count
        self._apply(self.index)
        return True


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
    def __init__(self, save, slot: int = -1, shop_index: int | None = None):
        super().__init__()
        self.save = save
        self.slot = slot
        self.dark_ = 1
        self.menu_index = 0
        self.focus = 0
        self.panels = [StatusPanel(save), ItemPanel(save, slot), TeamPanel(save),
                       ShopPanel(save, slot, shop_index or 0), SavePanel(save),
                       ConfigPanel(save), KeyPanel(save)]
        self.used_item_id = None
        self.menu_rects = []
        if shop_index is not None:
            self.menu_index = 3
            self.focus = 1
        else:
            page = int(os.environ.get("KYS_UI_PAGE", "0") or 0)
            if 0 <= page < len(self.panels):
                self.menu_index = page
                self.focus = 1

    def current_panel(self):
        return self.panels[self.menu_index] if self.menu_index < len(self.panels) else None

    def draw(self):
        Font.get_instance().draw("系统菜单", 30, 60, 70, (255, 230, 170, 255))
        self.menu_rects = []
        for i, name in enumerate(MENU_ITEMS):
            y = 140 + i * 46
            rect = pygame.Rect(50, y - 6, 220, 40)
            self.menu_rects.append(rect)
            if i == self.menu_index:
                Engine.get_instance().fill_color((90, 70, 20, 180), rect.x, rect.y, rect.w, rect.h)
            color = (255, 225, 150, 255) if i == self.menu_index else (220, 220, 220, 255)
            Font.get_instance().draw(name, 26, 70, y, color)
        panel = self.current_panel()
        if panel is not None:
            panel.draw()
        hint = "↑↓ 选择  Enter 进入  Esc 关闭" if self.focus == 0 else "↑↓ 浏览  ←/Esc 返回"
        Font.get_instance().draw(hint, 20, 60, 690, (180, 220, 255, 255))

    def deal_event(self, e):
        if e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT:
            inside, ux, uy = Engine.get_instance().window_to_ui_space(e.x, e.y, False)
            if inside:
                for i, rect in enumerate(self.menu_rects):
                    if rect.collidepoint(ux, uy):
                        self.menu_index = i
                        self.focus = 0
                        if i == len(MENU_ITEMS) - 1:
                            self.exit_with_result(-1)
                        return
        if self.focus == 1 and e.type in (
                events.EVENT_MOUSE_BUTTON_UP, events.EVENT_MOUSE_BUTTON_DOWN):
            inside, ux, uy = Engine.get_instance().window_to_ui_space(e.x, e.y, False)
            panel = self.current_panel()
            if inside and panel is not None and hasattr(panel, "handle_mouse"):
                panel.handle_mouse(e, ux, uy)
                if panel.result >= 0:
                    if hasattr(panel, "used_item_id"):
                        self.used_item_id = panel.used_item_id
                    self.exit_with_result(panel.result)
                return
        if e.type != events.EVENT_KEY_DOWN:
            return
        key = e.key
        if self.focus == 0:
            if key in (events.K_UP, events.K_LEFT):
                self.menu_index = (self.menu_index - 1) % len(MENU_ITEMS)
            elif key in (events.K_DOWN, events.K_RIGHT):
                self.menu_index = (self.menu_index + 1) % len(MENU_ITEMS)
            elif key in (events.K_RETURN, events.K_SPACE):
                if self.menu_index == len(MENU_ITEMS) - 1:
                    self.exit_with_result(-1)
                else:
                    self.focus = 1
            elif key == events.K_ESCAPE:
                self.exit_with_result(-1)
        else:
            panel = self.current_panel()
            if key == events.K_ESCAPE:
                self.focus = 0
                return
            if key in (events.K_LEFT, events.K_PAGEUP):
                self.focus = 0
                return
            if panel is not None:
                panel.handle_key(key)
                if panel.result >= 0:
                    if hasattr(panel, "used_item_id"):
                        self.used_item_id = panel.used_item_id
                    self.exit_with_result(panel.result)
