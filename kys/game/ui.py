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
        magics = []
        for i in range(10):
            mid = int(role.get(f"MagicID{i}", -1) or -1)
            lv = int(role.get(f"MagicLevel{i}", 0) or 0)
            if mid >= 0 and lv > 0:
                magics.append(f"{self.save.magic_name(mid)} {lv}")
        Font.get_instance().draw("武功：" + ("、".join(magics) if magics else "无"), 22,
                                 x, y + 44 + len(lines) * 30)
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


class ItemPanel(UIPanel):
    def __init__(self, save, slot: int = -1):
        super().__init__(save, "物品")
        self.slot = slot
        self.entries = []
        self.index = 0
        self.offset = 0
        self.member = 0
        self.members = [i for i, t in enumerate(save.base.Team) if int(t) >= 0]
        self._rebuild()

    def _role(self):
        if not self.members:
            return None
        idx = self.members[self.member % len(self.members)]
        return self.save.role_by_id.get(int(self.save.base.Team[idx]))

    def _rebuild(self):
        self.entries = [(i, int(iid), int(cnt)) for i, (iid, cnt) in enumerate(self.save.bag)
                        if int(iid) >= 0 and int(cnt) > 0]
        if self.entries:
            self.index %= len(self.entries)
        else:
            self.index = 0

    def _consume(self, bag_index: int, item_id: int, count: int):
        self.save.bag[bag_index] = (-1, 0) if count <= 1 else (item_id, count - 1)
        if self.slot >= 0:
            self.save.write(self.slot, bag=self.save.bag, roles=self.save.role_list)
        self._rebuild()

    def _use(self) -> bool:
        if not self.entries:
            return False
        bag_index, item_id, count = self.entries[self.index]
        role = self._role()
        if role is None:
            return False
        eff = self.save.item_effect(item_id)
        changed = False
        if eff["MaxHP"]:
            role["MaxHP"] = int(role.get("MaxHP", 0)) + eff["MaxHP"]
            changed = True
        if eff["MaxMP"]:
            role["MaxMP"] = int(role.get("MaxMP", 0)) + eff["MaxMP"]
            changed = True
        if eff["HP"]:
            role["HP"] = int(role.get("HP", 0)) + eff["HP"]
            changed = True
        if eff["MP"]:
            role["MP"] = int(role.get("MP", 0)) + eff["MP"]
            changed = True
        if changed:
            role["HP"] = min(int(role.get("HP", 0)), int(role.get("MaxHP", 0)))
            role["MP"] = min(int(role.get("MP", 0)), int(role.get("MaxMP", 0)))
        if eff["Magic"] >= 0:
            for i in range(10):
                if int(role.get(f"MagicID{i}", -1) or -1) < 0:
                    role[f"MagicID{i}"] = eff["Magic"]
                    role[f"MagicLevel{i}"] = 1
                    changed = True
                    break
        if changed:
            self._consume(bag_index, item_id, count)
        return changed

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
            Font.get_instance().draw(self.save.item_name(item_id), 22, self.x + 100, y + 4)
            Font.get_instance().draw(f"x{count}", 22, self.x + 560, y + 4)
        item_id = self.entries[self.index][1]
        role = self._role()
        target = role.get("Name", "") if role else "无"
        Font.get_instance().draw(self.save.item_intro(item_id), 20,
                                 self.x + 30, self.y + self.h - 90, (220, 220, 200, 255))
        Font.get_instance().draw(
            f"{self.index + 1}/{len(self.entries)}  ↑↓ 选择  ←→ 目标({target})  Enter 使用  D 丢弃",
            20, self.x + 30, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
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
            self._use()
            return True
        if key == ord("d") and self.entries:
            bag_index, item_id, count = self.entries[self.index]
            self._consume(bag_index, item_id, count)
            return True
        return False


class TeamPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "队伍")
        self.members = [int(t) for t in save.base.Team if int(t) >= 0]

    def draw(self):
        self.draw_bg()
        tm = TextureManager.get_instance()
        for row, rid in enumerate(self.members):
            role = self.save.role_by_id.get(rid)
            if not role:
                continue
            y = self.y + 90 + row * 66
            tm.render_texture("head", int(role.get("HeadID", 0)), self.x + 40, y,
                              RenderInfo(), 64, 64)
            Font.get_instance().draw(
                f"{role.get('Name', '')}  等级 {role.get('Level', 0)}  "
                f"生命 {role.get('HP', 0)}/{role.get('MaxHP', 0)}  "
                f"内力 {role.get('MP', 0)}/{role.get('MaxMP', 0)}",
                22, self.x + 130, y + 18)


class SavePanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "存档")
        self.index = 0

    def _exists(self, slot: int) -> bool:
        return os.path.exists(self.save.slot_archive(slot)) or \
            (os.path.exists(self.save.slot_database(slot)) and
             os.path.getsize(self.save.slot_database(slot)) > 0)

    def draw(self):
        self.draw_bg()
        for slot in range(12):
            row, col = slot % 6, slot // 6
            x = self.x + 40 + col * 430
            y = self.y + 90 + row * 54
            if slot == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170), x - 8, y - 6, 410, 46)
            state = "有存档" if self._exists(slot) else "空"
            Font.get_instance().draw(f"{slot:2d}   {state}", 24, x, y)
        Font.get_instance().draw("Enter 读取   S 写入   ↑↓ 选择   ← 返回", 20,
                                 self.x + 30, self.y + self.h - 36, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        if key == events.K_UP:
            self.index = (self.index - 1) % 12
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % 12
            return True
        if key in (events.K_RETURN, events.K_SPACE):
            if self._exists(self.index):
                self.result = self.index
                return True
        if key == ord("s"):
            self.result = 100 + self.index
            return True
        return False


class ShopPanel(UIPanel):
    def __init__(self, save, slot: int = -1):
        super().__init__(save, "商店")
        self.slot = slot
        self.shop = 0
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


class ConfigPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "设置")
        self.index = 0

    def _rows(self):
        from ..core.config import GameUtil

        g = GameUtil.get_instance()
        return [
            ("战斗模式", str(g.get_int("game", "battle_mode", 0))),
            ("音乐音量", str(g.get_int("music", "volume", 50))),
            ("音效音量", str(g.get_int("music", "volumewav", 50))),
            ("简体中文", "开" if g.get_int("game", "simplified_chinese", 0) else "关"),
            ("逻辑分辨率", f"{g.get_int('game', 'render_width', 1280)} x "
                          f"{g.get_int('game', 'render_height', 720)}"),
            ("贴图缩放", str(g.get_int("game", "tile_scale", 1))),
        ]

    def draw(self):
        self.draw_bg()
        for i, (key, value) in enumerate(self._rows()):
            y = self.y + 100 + i * 46
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 170),
                                                 self.x + 30, y - 6, self.w - 60, 44)
            color = (255, 225, 150, 255) if i == self.index else (230, 230, 230, 255)
            Font.get_instance().draw(f"{key}    {value}", 24, self.x + 50, y, color)
        Font.get_instance().draw("↑↓ 选择   ←→ 修改（前 4 项可改）", 20,
                                 self.x + 50, self.y + self.h - 50, (180, 220, 255, 255))

    def handle_key(self, key: int) -> bool:
        from ..core.audio import Audio
        from ..core.config import GameUtil

        rows = self._rows()
        if key == events.K_UP:
            self.index = (self.index - 1) % len(rows)
            return True
        if key == events.K_DOWN:
            self.index = (self.index + 1) % len(rows)
            return True
        if key not in (events.K_LEFT, events.K_RIGHT):
            return False
        delta = 1 if key == events.K_RIGHT else -1
        game = GameUtil.get_instance()
        if self.index == 0:
            value = (game.get_int("game", "battle_mode", 0) + delta) % 4
            game.config.set("game", "battle_mode", value)
        elif self.index == 1:
            value = max(0, min(100, game.get_int("music", "volume", 50) + delta * 10))
            game.config.set("music", "volume", value)
            Audio.get_instance().set_volume(value)
        elif self.index == 2:
            value = max(0, min(100, game.get_int("music", "volumewav", 50) + delta * 10))
            game.config.set("music", "volumewav", value)
            Audio.get_instance().set_volume_wav(value)
        elif self.index == 3:
            value = 0 if game.get_int("game", "simplified_chinese", 0) else 1
            game.config.set("game", "simplified_chinese", value)
            Font.get_instance().set_simplified(value)
            Font.get_instance().clear_buffer()
        else:
            return False
        game.config.save()
        return True


class KeyPanel(UIPanel):
    def __init__(self, save):
        super().__init__(save, "按键")
        self.lines = [
            "移动        ← ↑ → ↓  或  A W D S",
            "确认 / 交互  Enter / Space / 鼠标左键",
            "取消 / 菜单  Esc / 鼠标右键",
            "系统菜单     Esc（主地图）",
            "调试信息     F1",
            "退出游戏     F12",
            "鼠标        左键点击地图寻路",
        ]

    def draw(self):
        self.draw_bg()
        for i, text in enumerate(self.lines):
            Font.get_instance().draw(text, 24, self.x + 50, self.y + 100 + i * 46)
        Font.get_instance().draw("G1 只保证键盘 + 鼠标这一条路径", 20,
                                 self.x + 50, self.y + self.h - 70, (180, 220, 255, 255))


class UIOverlay(RunNode):
    def __init__(self, save, slot: int = -1):
        super().__init__()
        self.save = save
        self.slot = slot
        self.dark_ = 1
        self.menu_index = 0
        self.focus = 0
        self.panels = [StatusPanel(save), ItemPanel(save, slot), TeamPanel(save),
                       ShopPanel(save, slot), SavePanel(save), ConfigPanel(save), KeyPanel(save)]
        self.menu_rects = []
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
                    self.exit_with_result(panel.result)
