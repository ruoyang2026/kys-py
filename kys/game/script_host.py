"""Host API: the only bridge between story scripts and the game."""
from __future__ import annotations

import os
import random as _random
import time

import pygame

from ..core import events
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import TextureManager
from ..framework.node import RunNode
from ..framework.ui import NinePatch


class SayBox(RunNode):
    def __init__(self, speaker: str, text: str):
        super().__init__()
        self.speaker = speaker
        self.text = text
        self.dark_ = 1
        self.frames = 0
        self.set_size(1040, 190)

    def draw(self):
        eng = Engine.get_instance()
        self.set_position((eng.ui_w - self.w_) // 2, eng.ui_h - self.h_ - 40)
        nine = NinePatch(TextureManager.get_instance().image("ui/panel"), 20)
        nine.draw((self.x_, self.y_, self.w_, self.h_))
        if self.speaker:
            Font.get_instance().draw(self.speaker, 24, self.x_ + 30, self.y_ + 20,
                                     (255, 225, 150, 255))
        Font.get_instance().draw(self.text, 24, self.x_ + 30, self.y_ + 66)
        Font.get_instance().draw("Enter / 左键 继续", 18, self.x_ + self.w_ - 240,
                                 self.y_ + self.h_ - 34, (180, 220, 255, 255))

    def update_frame(self):
        import os

        self.frames += 1
        if os.environ.get("KYS_AUTO_DIALOG") and self.frames > 10:
            self.exit_with_result(0)

    def deal_event(self, e):
        if RunNode.is_press_ok(e):
            self.exit_with_result(0)


class TalkBox(RunNode):
    """Ported from src/Talk.cpp: 4-line pages, portrait and left/right style."""

    def __init__(self, text: str, head_id: int = -1, style: int = 0,
                 voice: int = -1):
        super().__init__()
        self.text = str(text)
        self.head_id = int(head_id)
        self.style = int(style)
        self.voice = int(voice)
        if self.style in (2, 3):
            self.head_id = -1
        if self.style in (0, 5):
            self.head_style = 0
        elif self.style in (1, 4):
            self.head_style = 1
        else:
            self.head_style = 0
        self.y_ = 400 if (self.style % 2 != 0) else 0
        self.lines: list[str] = []
        self.current_line = 0
        self.page_height = 4
        self.frames = 0
        self.dark_ = 1

    @staticmethod
    def wrap_text(text: str, width: int = 40) -> list[str]:
        lines = []
        for paragraph in str(text).replace("\r", "").split("\n"):
            current = ""
            units = 0
            for ch in paragraph:
                w = 2 if ord(ch) >= 128 else 1
                if units + w > width and current:
                    lines.append(current)
                    current = ""
                    units = 0
                current += ch
                units += w
            lines.append(current)
        if not lines:
            lines = [""]
        return lines

    def on_entrance(self):
        if self.voice >= 0:
            try:
                from ..core.audio import Audio

                Audio.get_instance().play_voice(str(self.voice))
            except Exception:
                pass
        self.lines = self.wrap_text(self.text)
        self.current_line = 0

    def draw(self):
        if not self.text:
            return
        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        font = Font.get_instance()
        w, h = eng.ui_w, eng.ui_h
        dialog_width, portrait_width, margin = 530, 200, 20
        max_dialog_x = max(margin, w - dialog_width - margin)
        left_dialog_x = max(margin, min(w // 2 - 390, max_dialog_x))
        right_dialog_x = max(margin, min(w // 2 - 140, max_dialog_x))
        x = left_dialog_x
        x_text = x + 25
        if self.head_id >= 0:
            if self.head_style == 0:
                x = left_dialog_x
                tm.render_texture("head", self.head_id, max(0, x - portrait_width),
                                  self.y_ + 50)
                x_text = x + 25
            else:
                x = right_dialog_x
                x_text = x + 25
                tm.render_texture("head", self.head_id,
                                  min(w - portrait_width, x + dialog_width + 50),
                                  self.y_ + 50)
        eng.fill_color((0, 0, 0, 160), x, self.y_ + 65, dialog_width, 150)
        end = min(self.current_line + self.page_height, len(self.lines))
        for i in range(self.current_line, end):
            font.draw(self.lines[i], 24, x_text,
                      self.y_ + 75 + 34 * (i - self.current_line),
                      (255, 255, 255, 255))

    def deal_event(self, e):
        if RunNode.is_press_ok(e):
            self.advance()

    def update_frame(self):
        self.frames += 1
        if os.environ.get("KYS_AUTO_DIALOG") and self.frames > 10:
            self.advance()

    def advance(self):
        self.result_ = 0
        if self.current_line + self.page_height >= len(self.lines):
            self.set_exit(True)
        else:
            self.current_line += self.page_height


class ChoiceBox(RunNode):
    def __init__(self, options: list[str]):
        super().__init__()
        self.options = options
        self.index = 0
        self.frames = 0
        self.dark_ = 1
        self.set_size(520, 120 + 44 * max(1, len(options)))

    def draw(self):
        eng = Engine.get_instance()
        self.set_position((eng.ui_w - self.w_) // 2, (eng.ui_h - self.h_) // 2)
        nine = NinePatch(TextureManager.get_instance().image("ui/panel"), 20)
        nine.draw((self.x_, self.y_, self.w_, self.h_))
        for i, text in enumerate(self.options):
            y = self.y_ + 30 + i * 44
            if i == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 180),
                                                 self.x_ + 20, y - 6, self.w_ - 40, 40)
            Font.get_instance().draw(text, 24, self.x_ + 40, y,
                                     (255, 225, 150, 255) if i == self.index else (230, 230, 230, 255))

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN:
            if e.key == events.K_UP:
                self.index = (self.index - 1) % max(1, len(self.options))
            elif e.key == events.K_DOWN:
                self.index = (self.index + 1) % max(1, len(self.options))
            elif e.key in (events.K_RETURN, events.K_SPACE):
                self.exit_with_result(self.index)
            elif e.key == events.K_ESCAPE:
                self.exit_with_result(-1)

    def update_frame(self):
        import os

        self.frames += 1
        if os.environ.get("KYS_AUTO_DIALOG") and self.frames > 10:
            self.exit_with_result(self.index)


class GameScriptHost:
    def __init__(self, save, main_scene=None, sub_scene=None, flags=None):
        self.save = save
        self.main_scene = main_scene
        self.sub_scene = sub_scene
        self.flags = flags if flags is not None else {}
        self.content_repo = None
        self.last_settlement = None
        self.pending_shop = None
        self.headless = bool(os.environ.get("KYS_SCRIPT_HEADLESS")
                             or os.environ.get("KYS_NO_UI"))
        self.current_submap_id = None
        self.current_event_index = -1
        self.current_event_x = 0
        self.current_event_y = 0
        self.current_item_id = -1
        self._talk_lines = None
        self._cifa_force_exit_flag = False
        self._cifa_dead = False
        self.last_talk = ""
        self.dry_run = bool(os.environ.get("KYS_SCRIPT_DRY_RUN"))

    def set_flag(self, name, value=1):
        self.flags[str(name)] = value
        return value

    def get_flag(self, name):
        return self.flags.get(str(name), 0)

    def say(self, speaker: str, text: str):
        SayBox(speaker, text).run()

    def choice(self, options, *rest) -> int:
        opts = list(options) if (not rest and isinstance(options, (list, tuple))) else [options, *rest]
        result = ChoiceBox([str(x) for x in opts]).run()
        return max(0, result)

    def enter_submap(self, submap_id: int):
        if self.save is None:
            return
        from .subscene import SubScene

        index = 0
        for i in range(len(self.save.submaps)):
            if int(self.save.submap_info(i).get("ID", -1)) == submap_id:
                index = i
                break
        sub = SubScene(self.save, index)
        sub.run()

    def exit_submap(self):
        if self.sub_scene is not None:
            self.sub_scene.exit_with_result(0)

    def teleport(self, x: int, y: int):
        if self.main_scene is not None:
            self.main_scene.man_x = x
            self.main_scene.man_y = y
        elif self.save is not None:
            self.save.base.MainMapX = x
            self.save.base.MainMapY = y

    def give_item(self, item_id: int, count: int = 1):
        import os

        if os.environ.get("KYS_STORY_DEBUG"):
            print(f"[story] give_item {item_id} x{count}")
        if self.save is not None:
            self.save.add_item(item_id, count)

    def take_item(self, item_id: int, count: int = 1):
        if self.save is not None:
            self.save.remove_item(item_id, count)

    def _persist_slot(self) -> int:
        return self.save.slot if int(self.save.slot) >= 0 else 0

    def _save_after_change(self):
        if self.save is None:
            return
        slot = self._persist_slot()
        saver = getattr(self.save, "save_all", None)
        if callable(saver):
            saver(slot)
        else:
            self.save.write(slot, base=getattr(self.save, "base", None),
                            bag=getattr(self.save, "bag", None),
                            roles=getattr(self.save, "role_list", None),
                            story=getattr(self.save, "story", None))

    def add_team(self, role_id: int):
        if self.save is None:
            return
        if int(role_id) in [int(t) for t in self.save.base.Team]:
            return
        for i in range(6):
            if int(self.save.base.Team[i]) < 0:
                self.save.base.Team[i] = int(role_id)
                self._save_after_change()
                return

    def remove_team(self, role_id: int):
        if self.save is None:
            return
        for i in range(6):
            if int(self.save.base.Team[i]) == int(role_id):
                for j in range(i, 5):
                    self.save.base.Team[j] = self.save.base.Team[j + 1]
                self.save.base.Team[5] = -1
                self._save_after_change()
                return

    def battle(self, battle_id: int = 0, get_exp: int = 0) -> bool:
        if self.save is None:
            self.say("", "战斗需要可用的存档数据。")
            return False
        battle_mode = 0
        expedition33 = False
        easy_block = False
        try:
            from ..core.config import GameUtil

            game = GameUtil.get_instance()
            if game.get_int("game", "battle_debug_win", 0) != 0:
                return True
            battle_mode = game.get_int("game", "battle_mode", 0)
            expedition33 = game.get_int("game", "expedition33", 0) != 0
            easy_block = game.get_int("game", "easy_block", 0) != 0
        except Exception:
            pass
        from .battle import SaveContentRepository, formal_battle_setup

        if self.content_repo is None:
            self.content_repo = SaveContentRepository(self.save)
        content = self.content_repo
        try:
            info = content.battle_info(int(battle_id))
            if info is None:
                raise ValueError(f"unknown battle id {battle_id}")
            selected_ids = None
            if int(info.AutoTeamMate[0]) < 0:
                from .team_menu import TeamSelectMenu

                menu = TeamSelectMenu(self.save)
                if not menu.roles:
                    raise ValueError("队伍中没有可出战角色")
                code = menu.run()
                if code != 0 or not menu.result_ids:
                    return False
                selected_ids = menu.result_ids
            setup = formal_battle_setup(content, info, save=self.save,
                                        inventory=content.inventory(),
                                        ally_ids=selected_ids)
        except Exception as exc:
            self.say("", f"无法进入战斗 {battle_id}：{exc}")
            return False
        from .classic import ClassicBattle

        scene = ClassicBattle(
            map_id=int(info.BattleFieldID),
            seed=int(info.ID),
            speed=1.0,
            auto=False,
            debug=False,
            scenario=None,
            save=self.save,
            content=content,
            setup=setup,
            battle_info=info,
            formal=True,
            fail_exp=bool(get_exp),
            auto_exit_frames=30,
            semi_real=(battle_mode == 1),
            expedition33=expedition33,
            easy_block=easy_block,
        )
        result = scene.run()
        self.last_settlement = scene.settlement
        refresh = getattr(content, "refresh", None)
        if callable(refresh):
            refresh()
        try:
            self._save_after_change()
        except Exception:
            pass
        return result == 0

    def open_shop(self, shop_id: int = 0):
        if self.save is None:
            return
        self.pending_shop = int(shop_id)
        scene = self.sub_scene if self.sub_scene is not None else self.main_scene
        if scene is not None and hasattr(scene, "open_shop"):
            scene.open_shop(int(shop_id))

    # ---- role / magic / value HostAPI (uses RoleState, never raw dict mutation) ----
    def _role(self, role_id: int):
        if self.save is None:
            return None
        return self.save.role_state(int(role_id))

    def _store_role(self, role):
        if self.save is not None and role is not None:
            self.save.write_role_state(role)

    def get_role_ids(self):
        if self.save is None:
            return []
        return [int(rid) for rid in getattr(self.save, "role_by_id", {}).keys()]

    def get_team(self):
        if self.save is None:
            return []
        return [int(t) for t in self.save.base.Team]

    def get_team_member(self, index: int) -> int:
        if self.save is None or not (0 <= int(index) < 6):
            return -1
        return int(self.save.base.Team[int(index)])

    def set_team_member(self, index: int, role_id: int):
        if self.save is None or not (0 <= int(index) < 6):
            return False
        self.save.base.Team[int(index)] = int(role_id)
        self._save_after_change()
        return True

    def get_role_value(self, role_id: int, field: str, default=0):
        role = self._role(role_id)
        if role is None:
            return default
        name = str(field)
        return getattr(role, name, default)

    def set_role_value(self, role_id: int, field: str, value) -> bool:
        role = self._role(role_id)
        if role is None:
            return False
        name = str(field)
        if not hasattr(role, name):
            return False
        current = getattr(role, name)
        if isinstance(current, list):
            return False
        if isinstance(current, str):
            setattr(role, name, str(value))
        else:
            setattr(role, name, int(value))
        from . import types

        types.limit(role)
        self._store_role(role)
        return True

    def add_role_value(self, role_id: int, field: str, delta: int = 1) -> bool:
        role = self._role(role_id)
        if role is None:
            return False
        name = str(field)
        current = getattr(role, name, None)
        if current is None or isinstance(current, (list, str)):
            return False
        setattr(role, name, int(current) + int(delta))
        from . import types

        types.limit(role)
        self._store_role(role)
        return True

    def get_role_name(self, role_id: int) -> str:
        role = self._role(role_id)
        return role.Name if role is not None else ""

    def set_role_name(self, role_id: int, name: str) -> bool:
        role = self._role(role_id)
        if role is None:
            return False
        role.Name = str(name)
        self._store_role(role)
        return True

    def get_role_magic_level(self, role_id: int, magic_id: int) -> int:
        role = self._role(role_id)
        if role is None:
            return 0
        index = role.get_magic_level_index(int(magic_id))
        return index + 1 if index >= 0 else 0

    def has_magic(self, role_id: int, magic_id: int) -> bool:
        role = self._role(role_id)
        if role is None:
            return False
        return role.get_magic_of_role_index(int(magic_id)) >= 0

    def learn_magic(self, role_id: int, magic_id: int) -> int:
        role = self._role(role_id)
        if role is None:
            return -1
        from . import types

        code = types.learn_magic(role, int(magic_id))
        self._store_role(role)
        return code

    def set_role_magic(self, role_id: int, slot: int, magic_id: int,
                       level: int = 0) -> bool:
        role = self._role(role_id)
        if role is None or not (0 <= int(slot) < 10):
            return False
        role.MagicID[int(slot)] = int(magic_id)
        role.MagicLevel[int(slot)] = int(level)
        from . import types

        types.limit(role)
        self._store_role(role)
        return True

    def get_equipped_magic(self, role_id: int, slot: int) -> int:
        role = self._role(role_id)
        if role is None or not (0 <= int(slot) < 4):
            return -1
        return int(role.EquipMagic[int(slot)])

    def set_equipped_magic(self, role_id: int, slot: int, magic_id: int) -> bool:
        role = self._role(role_id)
        if role is None or not (0 <= int(slot) < 4):
            return False
        for i in range(4):
            if int(role.EquipMagic[i]) == int(magic_id):
                role.EquipMagic[i] = -1
        role.EquipMagic[int(slot)] = int(magic_id)
        self._store_role(role)
        return True

    def get_item_count(self, item_id: int) -> int:
        return int(self.save.bag_count(int(item_id))) if self.save is not None else 0

    def has_item(self, item_id: int, count: int = 1) -> bool:
        return self.get_item_count(item_id) >= int(count)

    def add_item(self, item_id: int, count: int = 1):
        if self.save is not None:
            self.save.add_item(int(item_id), int(count))

    def remove_item(self, item_id: int, count: int = 1):
        if self.save is not None:
            self.save.remove_item(int(item_id), int(count))

    def get_money(self) -> int:
        if self.save is None:
            return 0
        return int(self.save.bag_count(self.save.money_item_id()))

    def add_money(self, amount: int):
        self.add_item(self.save.money_item_id() if self.save is not None else 174,
                      int(amount))

    def take_money(self, amount: int) -> bool:
        if self.save is None:
            return False
        return bool(self.save.spend_money(int(amount)))

    def get_main_position(self):
        if self.main_scene is not None:
            return int(self.main_scene.man_x), int(self.main_scene.man_y)
        if self.save is not None:
            return int(self.save.base.MainMapX), int(self.save.base.MainMapY)
        return 0, 0

    def set_main_position(self, x: int, y: int):
        if self.main_scene is not None:
            self.main_scene.man_x = int(x)
            self.main_scene.man_y = int(y)
        elif self.save is not None:
            self.save.base.MainMapX = int(x)
            self.save.base.MainMapY = int(y)

    def get_submap_id(self) -> int:
        if self.sub_scene is None:
            return -1
        return int(self.sub_scene.info.get("ID", -1) or -1)

    def get_submap_position(self):
        if self.sub_scene is None:
            return -1, -1
        return int(self.sub_scene.man_x), int(self.sub_scene.man_y)

    def set_submap_position(self, x: int, y: int) -> bool:
        if self.sub_scene is None:
            return False
        self.sub_scene.man_x = int(x)
        self.sub_scene.man_y = int(y)
        return True

    def set_towards(self, towards: int):
        if self.sub_scene is not None:
            self.sub_scene.towards = int(towards)
        elif self.main_scene is not None:
            self.main_scene.towards = int(towards)

    # ---- NPC HostAPI (data-level, no rendering dependency) ----
    def _npc_store(self):
        if self.save is None or self.sub_scene is None:
            return None
        store = getattr(self.sub_scene, "npcs", None)
        if store is not None:
            return store
        from .npc import NpcStore

        try:
            store = NpcStore(self.save, getattr(self.sub_scene, "submap_index", 0))
            self.sub_scene.npcs = store
            return store
        except Exception:
            return None

    def _npc_dict(self, inst):
        return {
            "slot": inst.slot, "id": inst.slot, "map_id": inst.map_id,
            "x": inst.x, "y": inst.y, "current_pic": inst.current_pic,
            "begin_pic": inst.begin_pic, "end_pic": inst.end_pic,
            "pic_delay": inst.pic_delay, "cannot_walk": inst.cannot_walk,
            "event1": inst.event1, "event2": inst.event2, "event3": inst.event3,
        }

    def npc_get(self, slot: int):
        store = self._npc_store()
        if store is None:
            return None
        inst = store.instance(int(slot))
        return self._npc_dict(inst)

    def npc_list(self):
        store = self._npc_store()
        if store is None:
            return []
        return [self._npc_dict(inst) for inst in store.list_npcs()]

    def npc_define(self, x: int, y: int, pic: int, cannot_walk: int = 0,
                   event1: int = 0, event2: int = 0, event3: int = 0,
                   begin_pic: int | None = None, end_pic: int | None = None,
                   pic_delay: int = 0, slot: int = -1):
        store = self._npc_store()
        if store is None:
            return None
        from .npc import NpcDef

        begin = int(pic if begin_pic is None else begin_pic)
        end = int(pic if end_pic is None else end_pic)
        inst = store.define(NpcDef(id=int(slot), x=int(x), y=int(y), skin=int(pic),
                                   begin_pic=begin, end_pic=end,
                                   pic_delay=int(pic_delay),
                                   cannot_walk=int(cannot_walk),
                                   event1=int(event1), event2=int(event2),
                                   event3=int(event3)))
        return self._npc_dict(inst)

    def npc_move(self, slot: int, x: int, y: int):
        store = self._npc_store()
        if store is None:
            return None
        return self._npc_dict(store.move(int(slot), int(x), int(y)))

    def npc_set_pic(self, slot: int, pic: int, begin: int | None = None,
                    end: int | None = None, delay: int | None = None) -> bool:
        store = self._npc_store()
        if store is None:
            return False
        store.set_pic(int(slot), int(pic), begin, end, delay)
        return True

    def npc_set_anim(self, slot: int, begin: int, end: int, delay: int = 0) -> bool:
        store = self._npc_store()
        if store is None:
            return False
        store.set_anim(int(slot), int(begin), int(end), int(delay))
        return True

    def npc_set_block(self, slot: int, cannot_walk: int) -> bool:
        store = self._npc_store()
        if store is None:
            return False
        store.set_block(int(slot), int(cannot_walk))
        return True

    def npc_set_events(self, slot: int, event1: int = 0, event2: int = 0,
                       event3: int = 0) -> bool:
        store = self._npc_store()
        if store is None:
            return False
        store.set_events(int(slot), int(event1), int(event2), int(event3))
        return True

    def npc_set_pic_at(self, x: int, y: int, pic: int) -> bool:
        store = self._npc_store()
        if store is None:
            return False
        slot = store.event_slot_at(int(x), int(y))
        if slot is None:
            return False
        store.set_pic(slot, int(pic))
        return True

    # ---- Cifa / Event compatible HostAPI ----
    @staticmethod
    def _iv(args, index, default=0):
        try:
            return int(args[index])
        except (IndexError, TypeError, ValueError):
            return int(default)

    def _submap_index_by_id(self, submap_id):
        try:
            sid = int(submap_id)
        except (TypeError, ValueError):
            sid = -1
        if sid < 0:
            sid = int(self.current_submap_id if self.current_submap_id is not None
                      else (self.save.base.InSubMap if self.save is not None else -1))
        if self.save is not None:
            for i in range(len(self.save.submaps)):
                info = self.save.submap_info(i)
                if int(info.get("ID", -1) or -1) == sid:
                    return i, sid
        if self.sub_scene is not None:
            return int(getattr(self.sub_scene, "submap_index", 0)), sid
        return None, sid

    def _event_arrays(self, submap_id=-1):
        idx, sid = self._submap_index_by_id(submap_id)
        if idx is None or self.save is None:
            return None, None, None
        events = self.save.submap_events[idx]
        layers = self.save.submap_layers[idx]
        return idx, events, layers

    def _event_offset(self, event_index=-1):
        if event_index is None or int(event_index) < 0:
            event_index = self.current_event_index
        if event_index is None or int(event_index) < 0:
            return None, None
        return int(event_index), int(event_index) * 11

    def _cifa_talk(self, *args):
        text = ""
        nums = []
        for arg in args:
            if isinstance(arg, str):
                if not text:
                    text = arg
            else:
                nums.append(int(arg))
        head = nums[0] if len(nums) > 0 else -1
        style = nums[1] if len(nums) > 1 else -1
        voice = nums[2] if len(nums) > 2 else -1
        self.last_talk = text
        if voice < 0:
            lines = self._talk_lines_load()
            try:
                voice = lines.index(text)
            except ValueError:
                voice = -1
        if self.headless or self.dry_run:
            return 0
        TalkBox(text, head, style, voice).run()
        return 0

    def _talk_lines_load(self):
        if self._talk_lines is not None:
            return self._talk_lines
        self._talk_lines = []
        try:
            from .story import REPO_TALK_FILE
            from ..core.config import GameUtil

            candidates = [REPO_TALK_FILE,
                          os.path.join(GameUtil.PATH(), "resource", "talkutf8.txt")]
            path = next((p for p in candidates if p and os.path.exists(p)), "")
            if path:
                data = open(path, "rb").read()
                try:
                    text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = data.decode("gb18030", errors="replace")
                self._talk_lines = text.replace("\r", "").split("\n")
        except Exception:
            self._talk_lines = []
        return self._talk_lines

    def _cifa_old_talk(self, *args):
        talk_id = self._iv(args, 0, -1)
        head = self._iv(args, 1, 0)
        style = self._iv(args, 2, 0)
        lines = self._talk_lines_load()
        if 0 <= talk_id < len(lines):
            self._cifa_talk(lines[talk_id], head, style, -1)
        return 0

    def _cifa_add_item(self, *args, notice=True):
        item_id = self._iv(args, 0, -1)
        count = self._iv(args, 1, 0)
        if self.save is not None:
            self.save.add_item(item_id, count)
        if notice and not (self.headless or self.dry_run):
            pass
        return 0

    def _cifa_add_item_no_hint(self, *args):
        return self._cifa_add_item(*args, notice=False)

    def _cifa_modify_event(self, *args):
        vals = [self._iv(args, i, -2) for i in range(13)]
        while len(vals) < 13:
            vals.append(-2)
        submap_id, event_index, cannot, index, e1, e2, e3, cur_pic, end_pic, begin_pic, delay, x, y = vals
        idx, events, layers = self._event_arrays(submap_id)
        if idx is None:
            return 0
        if event_index < 0:
            event_index = int(self.current_event_index)
        if event_index < 0 or event_index >= 200 or events is None:
            return 0
        base = event_index * 11
        old_x = int(events[base + 9])
        old_y = int(events[base + 10])
        fields = [cannot, index, e1, e2, e3, cur_pic, end_pic, begin_pic, delay]
        for i, value in enumerate(fields):
            if value >= -1:
                events[base + i] = value
        if x < -1:
            x = old_x
        if y < -1:
            y = old_y
        if layers is not None and len(layers) > 3:
            layer = layers[3]
            if 0 <= old_x < 64 and 0 <= old_y < 64:
                layer[old_x + old_y * 64] = -1
        if x < 0 or y < 0:
            events[base + 9] = -1
            events[base + 10] = -1
            return 0
        events[base + 9] = x
        events[base + 10] = y
        if layers is not None and len(layers) > 3 and 0 <= x < 64 and 0 <= y < 64:
            layers[3][x + y * 64] = event_index
        return 0

    def _cifa_add_3_event_num(self, *args):
        sid, eidx, v1, v2, v3 = (self._iv(args, i, 0) for i in range(5))
        idx, events, _ = self._event_arrays(sid)
        if events is None or eidx < 0 or eidx >= 200:
            return 0
        base = eidx * 11
        events[base + 2] += v1
        events[base + 3] += v2
        events[base + 4] += v3
        return 0

    def _cifa_set_submap_layer(self, *args):
        sid, layer, x, y, v = (self._iv(args, i, 0) for i in range(5))
        idx, _, layers = self._event_arrays(sid)
        if layers is not None and 0 <= layer < 6 and 0 <= x < 64 and 0 <= y < 64:
            layers[layer][x + y * 64] = v
        return 0

    def _cifa_get_submap_layer(self, *args):
        sid, layer, x, y = (self._iv(args, i, 0) for i in range(4))
        idx, _, layers = self._event_arrays(sid)
        if layers is not None and 0 <= layer < 6 and 0 <= x < 64 and 0 <= y < 64:
            return int(layers[layer][x + y * 64])
        return 0

    def _cifa_check_event_id(self, *args):
        event_index = self._iv(args, 0, -1)
        value = self._iv(args, 1, 0)
        idx, events, _ = self._event_arrays(-1)
        if events is not None and 0 <= event_index < 200:
            return 1 if int(events[event_index * 11 + 2]) == value else 0
        return 0

    def _cifa_check_submap_pic(self, *args):
        sid, eidx, pic = (self._iv(args, i, 0) for i in range(3))
        idx, events, _ = self._event_arrays(sid)
        if events is not None and 0 <= eidx < 200:
            base = eidx * 11
            return 1 if pic in (int(events[base + 5]), int(events[base + 7]),
                                int(events[base + 6])) else 0
        return 0

    def _cifa_change_submap_pic(self, *args):
        sid, layer, old_pic, new_pic = (self._iv(args, i, 0) for i in range(4))
        idx, _, layers = self._event_arrays(sid)
        if layers is not None and 0 <= layer < 6:
            arr = layers[layer]
            for i in range(len(arr)):
                if int(arr[i]) == old_pic:
                    arr[i] = new_pic
        return 0

    def _cifa_open_submap(self, *args):
        sid = self._iv(args, 0, -1)
        if self.save is None:
            return 0
        from .save import SUBMAP_COLUMNS

        for i in range(len(self.save.submaps)):
            info = self.save.submap_info(i)
            if int(info.get("ID", -1) or -1) != sid:
                continue
            row = self.save.submaps[i]
            col = SUBMAP_COLUMNS[5]
            if col in row:
                row[col] = 0
            break
        return 0

    def _cifa_open_all_submap(self):
        if self.save is None:
            return 0
        from .save import SUBMAP_COLUMNS
        col = SUBMAP_COLUMNS[5]
        for i in range(len(self.save.submaps)):
            info = self.save.submap_info(i)
            sid = int(info.get("ID", -1) or -1)
            value = 0
            if sid in (2, 38):
                value = 2
            elif sid in (75, 80):
                value = 1
            row = self.save.submaps[i]
            if col in row:
                row[col] = value
        return 0

    def _role0(self):
        return self._role(0)

    def _cifa_add_iq(self, *args):
        rid, value = self._iv(args, 0, 0), self._iv(args, 1, 0)
        role = self._role(rid)
        if role is None:
            return 0
        role.IQ = max(0, min(role.IQ + value, 100))
        self._store_role(role)
        return 0

    def _cifa_add_stat(self, role_id, value, attr, max_v, also_current=None):
        role = self._role(role_id)
        if role is None:
            return 0
        value = int(value)
        v0 = int(getattr(role, attr))
        setattr(role, attr, max(0, min(v0 + value, int(max_v))))
        if also_current:
            cur_attr = also_current
            cur_max = "MaxHP" if attr == "MaxHP" else "MaxMP"
            cur = max(0, min(int(getattr(role, cur_attr)) + value,
                             int(getattr(role, cur_max))))
            setattr(role, cur_attr, cur)
        self._store_role(role)
        return 0

    def _cifa_set_mp_type(self, *args):
        role = self._role(self._iv(args, 0, 0))
        if role is not None:
            role.MPType = self._iv(args, 1, 0)
            self._store_role(role)
        return 0

    def _cifa_set_role_magic(self, *args):
        rid, slot, magic_id, level = (self._iv(args, i, 0) for i in range(4))
        role = self._role(rid)
        if role is not None and 0 <= slot < 10:
            role.MagicID[slot] = magic_id
            role.MagicLevel[slot] = level
            self._store_role(role)
        return 0

    def _cifa_old_learn_magic(self, *args):
        rid, mid = self._iv(args, 0, 0), self._iv(args, 1, -1)
        role = self._role(rid)
        if role is not None:
            from . import types

            types.learn_magic(role, mid)
            self._store_role(role)
        return 0

    def _cifa_role_add_item(self, *args):
        rid, iid, count = (self._iv(args, i, 0) for i in range(3))
        role = self._role(rid)
        if role is None or iid < 0 or count == 0:
            return 0
        found = -1
        for i in range(4):
            if role.TakingItem[i] == iid:
                found = i
                break
        if found >= 0:
            role.TakingItemCount[found] += count
        else:
            for i in range(4):
                if role.TakingItem[i] < 0:
                    found = i
                    break
            if found >= 0:
                role.TakingItem[found] = iid
                role.TakingItemCount[found] = count
        # compact/merge like Event::roleAddItem
        counts = {}
        for i in range(4):
            if role.TakingItem[i] >= 0 and role.TakingItemCount[i] > 0:
                counts[role.TakingItem[i]] = counts.get(role.TakingItem[i], 0) + role.TakingItemCount[i]
            role.TakingItem[i] = -1
            role.TakingItemCount[i] = 0
        for k, key in enumerate(sorted(counts)):
            if k >= 4:
                break
            role.TakingItem[k] = key
            role.TakingItemCount[k] = counts[key]
        self._store_role(role)
        return 0

    def _cifa_join(self, *args):
        role_id = self._iv(args, 0, -1)
        if self.save is None:
            return 0
        for i in range(6):
            if int(self.save.base.Team[i]) < 0:
                self.save.base.Team[i] = role_id
                role = self._role(role_id)
                if role is not None:
                    for k in range(4):
                        if role.TakingItem[k] >= 0:
                            cnt = role.TakingItemCount[k] or 1
                            self.save.add_item(role.TakingItem[k], cnt)
                            role.TakingItem[k] = -1
                            role.TakingItemCount[k] = 0
                    self._store_role(role)
                return 0
        return 0

    def _cifa_rest(self):
        if self.save is None:
            return 0
        from . import types

        max_values = types.max_values()
        for rid in list(self.save.base.Team):
            role = self._role(rid)
            if role is None:
                continue
            role.PhysicalPower = max_values["PhysicalPower"]
            role.HP = role.MaxHP
            role.MP = role.MaxMP
            role.Hurt = 0
            role.Poison = 0
            self._store_role(role)
        return 0

    def _cifa_zero_all_mp(self):
        if self.save is None:
            return 0
        for rid in list(self.save.base.Team):
            role = self._role(rid)
            if role is not None:
                role.MP = 0
                self._store_role(role)
        return 0

    def _cifa_yes_no(self, text: str = "") -> int:
        if self.headless or self.dry_run:
            return 1
        return 1 if self.choice(["確認", "取消"]) == 0 else 0

    def _cifa_try_battle(self, *args):
        battle_id = self._iv(args, 0, 0)
        get_exp = self._iv(args, 1, 0)
        if self.headless or self.dry_run:
            return 1
        return 1 if self.battle(battle_id, get_exp) else 0

    def _cifa_in_team(self, *args):
        role_id = self._iv(args, 0, -1)
        if self.save is None:
            return 0
        return 1 if role_id in [int(t) for t in self.save.base.Team] else 0

    def _cifa_team_is_full(self):
        if self.save is None:
            return 1
        return 0 if any(int(t) < 0 for t in self.save.base.Team) else 1

    def _cifa_leave_team(self, *args):
        role_id = self._iv(args, 0, -1)
        if self.save is None:
            return 0
        team = self.save.base.Team
        for i in range(6):
            if int(team[i]) == role_id:
                for j in range(i, 5):
                    team[j] = team[j + 1]
                team[5] = -1
                break
        return 0

    def _cifa_all_leave(self):
        if self.save is not None:
            for i in range(1, 6):
                self.save.base.Team[i] = -1
        return 0

    def _fade_scene(self, dark: bool):
        if self.headless or self.dry_run:
            return 0
        scene = self.sub_scene if self.sub_scene is not None else self.main_scene
        if scene is None:
            return 0
        try:
            eng = Engine.get_instance()
            seq = range(0, 11) if dark else range(10, -1, -1)
            for i in seq:
                scene.draw()
                eng.fill_color((0, 0, 0, max(0, min(255, i * 25))), 0, 0, -1, -1)
                eng.present()
        except Exception:
            pass
        return 0

    def _cifa_light(self):
        if self.sub_scene is not None:
            self.sub_scene.dark_scene = False
        return self._fade_scene(False)

    def _cifa_dark(self):
        if self.sub_scene is not None:
            self.sub_scene.dark_scene = True
        return self._fade_scene(True)

    def _cifa_dead(self):
        self._cifa_dead = True
        self._cifa_force_exit_flag = True
        if not (self.headless or self.dry_run):
            self.say("", "你已經死了。")
        return 0

    def _cifa_force_exit(self):
        self._cifa_force_exit_flag = True
        return 0

    def _cifa_set_towards(self, *args):
        towards = self._iv(args, 0, 0)
        if self.sub_scene is not None:
            self.sub_scene.towards = towards
            self.sub_scene.force_man_pic = -1
        elif self.main_scene is not None:
            self.main_scene.towards = towards
        return 0

    def _cifa_set_scene_position(self, *args):
        x, y = self._iv(args, 0, 0), self._iv(args, 1, 0)
        if self.sub_scene is not None:
            self.sub_scene.man_x, self.sub_scene.man_y = x, y
        return 0

    def _set_event_pic(self, event_index: int, pic: int):
        idx, events, _ = self._event_arrays(-1)
        if events is not None and 0 <= event_index < 200:
            base = event_index * 11
            events[base + 5] = pic
            events[base + 6] = pic
            events[base + 7] = pic

    def _anim_step(self, pics):
        if self.headless or self.dry_run or self.sub_scene is None:
            return
        try:
            eng = Engine.get_instance()
            for fn in pics:
                fn()
                self.sub_scene.draw()
                eng.present()
        except Exception:
            pass

    def _cifa_play_animation(self, *args):
        event_index, begin_pic, end_pic = (self._iv(args, i, 0) for i in range(3))
        if event_index == -1:
            if self.sub_scene is not None:
                step = 1 if end_pic >= begin_pic else -1
                seq = list(range(begin_pic // 2, end_pic // 2, step))
                if not seq or seq[-1] != end_pic // 2:
                    seq.append(end_pic // 2)
                def set_man(pic):
                    return lambda: setattr(self.sub_scene, "force_man_pic", pic)
                self._anim_step([set_man(p) for p in seq])
                self.sub_scene.force_man_pic = end_pic // 2
        else:
            step = 1 if end_pic >= begin_pic else -1
            seq = list(range(begin_pic, end_pic, step))
            if not seq or seq[-1] != end_pic:
                seq.append(end_pic)
            self._anim_step([(lambda pic=p: self._set_event_pic(event_index, pic))
                             for p in seq])
            self._set_event_pic(event_index, end_pic)
        return 0

    def _cifa_play2_animation(self, *args):
        e1, b1, end1, e2, b2, end2 = (self._iv(args, i, 0) for i in range(6))
        n = end1 - b1
        step = 1 if n >= 0 else -1
        seq = list(range(0, n, step)) + [n]
        def setter(i):
            return lambda: (self._set_event_pic(e1, b1 + i),
                            self._set_event_pic(e2, b2 + i))
        self._anim_step([setter(i) for i in seq])
        self._set_event_pic(e1, end1)
        self._set_event_pic(e2, b2 + n)
        return 0

    def _cifa_play3_animation(self, *args):
        vals = [self._iv(args, i, 0) for i in range(7)]
        e1, b1, end1, e2, b2, e3, b3 = vals
        n = end1 - b1
        step = 1 if n >= 0 else -1
        seq = list(range(0, n, step)) + [n]
        def setter(i):
            return lambda: (self._set_event_pic(e1, b1 + i),
                            self._set_event_pic(e2, b2 + i),
                            self._set_event_pic(e3, b3 + i))
        self._anim_step([setter(i) for i in seq])
        self._set_event_pic(e1, end1)
        self._set_event_pic(e2, b2 + n)
        self._set_event_pic(e3, b3 + n)
        return 0

    def _cifa_check_role_morality(self, *args):
        role = self._role(self._iv(args, 0, 0))
        low, high = self._iv(args, 1, 0), self._iv(args, 2, 0)
        return 1 if role is not None and low <= role.Morality <= high else 0

    def _cifa_check_role_attack(self, *args):
        role = self._role(self._iv(args, 0, 0))
        low = self._iv(args, 1, 0)
        return 1 if role is not None and role.Attack >= low else 0

    def _cifa_check_role_sexual(self, *args):
        sexual = self._iv(args, 0, 0)
        if sexual <= 255:
            role = self._role(0)
            return 1 if role is not None and role.Sexual == sexual else 0
        return 0

    def _cifa_check_female(self):
        if self.save is None:
            return 0
        for rid in list(self.save.base.Team):
            role = self._role(rid)
            if role is not None and role.Sexual == 1:
                return 1
        return 0

    def _cifa_add_morality(self, *args):
        role = self._role(0)
        if role is not None:
            role.Morality = max(0, min(role.Morality + self._iv(args, 0, 0), 100))
            self._store_role(role)
        return 0

    def _cifa_add_fame(self, *args):
        value = self._iv(args, 0, 0)
        role = self._role(0)
        if role is not None:
            old = role.Fame
            role.Fame += value
            self._store_role(role)
            if role.Fame > 200 and old <= 200:
                self._cifa_modify_event(70, 11, 0, 11, 932, -1, -1, 7968, 7968, 7968, 0, 18, 21)
        return 0

    def _cifa_have_item_bool(self, *args):
        return 1 if self.get_item_count(self._iv(args, 0, -1)) > 0 else 0

    def _cifa_check_have5(self, *args):
        return 1 if all(self.get_item_count(self._iv(args, i, -1)) > 0 for i in range(5)) else 0

    def _cifa_check_enough_money(self, *args):
        return 1 if self.get_money() >= self._iv(args, 0, 0) else 0

    def _cifa_check_14_books(self):
        idx, events, _ = self._event_arrays(-1)
        if events is None:
            return 0
        for i in range(11, 25):
            if int(events[i * 11 + 5]) != 4664:
                return 0
        return 1

    def _cifa_get_item_count(self, *args):
        return self.get_item_count(self._iv(args, 0, -1))

    def _cifa_get_item_name(self, *args):
        if self.save is None:
            return ""
        iid = self._iv(args, 0, 0)
        return self.save.item_name(iid) if iid >= 0 else ""

    def _cifa_get_role_name(self, *args):
        role = self._role(self._iv(args, 0, 0))
        return role.Name if role is not None else ""

    def _cifa_get_submap_name(self, *args):
        sid = self._iv(args, 0, 0)
        if self.save is not None:
            for i in range(len(self.save.submaps)):
                info = self.save.submap_info(i)
                if int(info.get("ID", -1) or -1) == sid:
                    return str(info.get("Name", ""))
        return ""

    def _cifa_get_magic_name(self, *args):
        mid = self._iv(args, 0, 0)
        if self.save is not None:
            magic = self.save.magic_def(mid)
            if magic is not None:
                return magic.Name
        return ""

    def _cifa_get_talk(self, *args):
        idx = self._iv(args, 0, 0)
        lines = self._talk_lines_load()
        return lines[idx] if 0 <= idx < len(lines) else ""

    def _cifa_get_role_field(self, *args, kind="role"):
        if len(args) < 2:
            return 0
        index = self._iv(args, 0, 0)
        name = args[1]
        setting = len(args) >= 3
        if kind == "shop":
            if self.save is None or not (0 <= index < len(self.save.shop_list)):
                return 0
            shop = self.save.shop_list[index]
            field = str(name)
            lower = field.lower()
            which = None
            if lower.startswith("itemid") or lower.startswith("物品编号"):
                which, base = "items", ("itemid", "物品编号")
            elif lower.startswith("total") or lower.startswith("物品总量"):
                which, base = "total", ("total", "物品总量")
            elif lower.startswith("price") or lower.startswith("物品价格"):
                which, base = "price", ("price", "物品价格")
            if which is None:
                return 0
            suffix = field[len(base[0]):] if lower.startswith(base[0]) else field[len(base[1]):]
            try:
                idx = int(suffix) - 1
            except ValueError:
                idx = 0
            if not (0 <= idx < 5):
                return 0
            if setting:
                shop[which][idx] = int(args[2])
                return 0
            return int(shop[which][idx])
        if kind == "role":
            role = self._role(index)
            if role is None:
                return 0
            field = str(name)
            if not hasattr(role, field):
                mapping = {
                    "编号": "ID", "头像": "HeadID", "名字": "Name", "外号": "Nick",
                    "性别": "Sexual", "等级": "Level", "经验": "Exp", "生命": "HP",
                    "生命最大值": "MaxHP", "内伤": "Hurt", "中毒": "Poison",
                    "体力": "PhysicalPower", "内力": "MP", "内力最大值": "MaxMP",
                    "攻击力": "Attack", "轻功": "Speed", "防御力": "Defence",
                    "医疗": "Medicine", "用毒": "UsePoison", "解毒": "Detoxification",
                    "抗毒": "AntiPoison", "拳掌": "Fist", "御剑": "Sword",
                    "耍刀": "Knife", "特殊": "Unusual", "暗器": "HiddenWeapon",
                    "武学常识": "Knowledge", "品德": "Morality", "声望": "Fame",
                    "资质": "IQ",
                }
                field = mapping.get(field, field)
            if not hasattr(role, field):
                return 0
            if setting:
                value = args[2]
                cur = getattr(role, field)
                if isinstance(cur, list):
                    return 0
                setattr(role, field, value if isinstance(cur, str) else int(value))
                from . import types

                types.limit(role)
                self._store_role(role)
                return 0
            return getattr(role, field)
        if self.save is None:
            return 0
        if kind == "item":
            row = self.save.item_rows.get(index)
        elif kind == "magic":
            row = None
            for i in range(len(self.save.magics)):
                vals = list(self.save.magics[i].values())
                if vals and int(vals[0]) == index:
                    row = self.save.magics[i]
                    break
        elif kind == "submap":
            row = None
            for i in range(len(self.save.submaps)):
                info = self.save.submap_info(i)
                if int(info.get("ID", -1) or -1) == index:
                    row = self.save.submaps[i]
                    break
        else:
            row = None
        if row is None:
            return 0
        key = str(name)
        if key not in row:
            mapping = {
                "ID": "编号", "Name": "名称", "物品名": "物品名",
                "Introduction": "物品说明", "MagicID": "练出武功",
            }
            key = mapping.get(key, key)
        if key not in row:
            return 0
        if setting:
            row[key] = args[2]
            return 0
        return row[key]

    def _cifa_setrole(self, *args):
        return self._cifa_get_role_field(*args, kind="role")

    def _cifa_getrole(self, *args):
        return self._cifa_get_role_field(*args, kind="role")

    def _cifa_getitem(self, *args):
        return self._cifa_get_role_field(*args, kind="item")

    def _cifa_setitem(self, *args):
        return self._cifa_get_role_field(*args, kind="item")

    def _cifa_getmagic(self, *args):
        return self._cifa_get_role_field(*args, kind="magic")

    def _cifa_setmagic(self, *args):
        return self._cifa_get_role_field(*args, kind="magic")

    def _cifa_getsubmapinfo(self, *args):
        return self._cifa_get_role_field(*args, kind="submap")

    def _cifa_setsubmapinfo(self, *args):
        return self._cifa_get_role_field(*args, kind="submap")

    def _cifa_getshop(self, *args):
        return self._cifa_get_role_field(*args, kind="shop")

    def _cifa_setshop(self, *args):
        return self._cifa_get_role_field(*args, kind="shop")

    def _cifa_autosave(self):
        if self.save is not None:
            try:
                if self.sub_scene is not None:
                    self.save.base.SubMapX = self.sub_scene.man_x
                    self.save.base.SubMapY = self.sub_scene.man_y
                    self.save.base.InSubMap = int(self.sub_scene.info.get("ID", -1) or -1)
                    self.save.base.FaceTowards = self.sub_scene.towards
                elif self.main_scene is not None:
                    self.save.base.MainMapX = self.main_scene.man_x
                    self.save.base.MainMapY = self.main_scene.man_y
                    self.save.base.InSubMap = -1
                    self.save.base.FaceTowards = self.main_scene.towards
                self.save.save_all(11)
            except Exception:
                pass
        return 0

    def _cifa_shop(self):
        if self.headless or self.dry_run:
            return 0
        return self.open_shop(_random.randrange(5))

    def _cifa_play_music(self, *args):
        try:
            from ..core.audio import Audio

            Audio.get_instance().play_music(int(self._iv(args, 0, 0)))
        except Exception:
            pass
        return 0

    def _cifa_play_wave(self, *args):
        try:
            from ..core.audio import Audio

            Audio.get_instance().play_sound(str(self._iv(args, 0, 0)))
        except Exception:
            pass
        return 0

    def _cifa_submap_view(self, *args):
        if self.headless or self.dry_run or self.sub_scene is None:
            return 0
        x0, y0, x1, y1 = (self._iv(args, i, 0) for i in range(4))
        try:
            eng = Engine.get_instance()
            scene = self.sub_scene
            old = (scene.man_x, scene.man_y)
            sx = 1 if x1 >= x0 else -1
            sy = 1 if y1 >= y0 else -1
            if x1 != x0:
                for x in range(x0, x1, sx):
                    scene.man_x, scene.man_y = x, y0
                    scene.draw()
                    eng.present()
            if y1 != y0:
                for y in range(y0, y1, sy):
                    scene.man_x, scene.man_y = x1, y
                    scene.draw()
                    eng.present()
            scene.man_x, scene.man_y = x1, y1
            scene.draw()
            eng.present()
        except Exception:
            pass
        return 0

    def _cifa_draw_rect(self, *args):
        if self.headless or self.dry_run:
            return 0
        try:
            Engine.get_instance().fill_color((0, 0, 128, 255),
                                             self._iv(args, 0, 0), self._iv(args, 1, 0),
                                             self._iv(args, 2, 0), self._iv(args, 3, 0))
            Engine.get_instance().present()
        except Exception:
            pass
        return 0

    def _cifa_draw_string(self, *args):
        if self.headless or self.dry_run:
            return 0
        try:
            text = str(args[0]) if args else ""
            Font.get_instance().draw(text, 20, self._iv(args, 1, 0),
                                     self._iv(args, 2, 0), (255, 255, 255, 255))
            Engine.get_instance().present()
        except Exception:
            pass
        return 0

    def _cifa_draw_image(self, group: str, *args):
        if self.headless or self.dry_run:
            return 0
        try:
            image_id = self._iv(args, 0, 0)
            TextureManager.get_instance().render_texture(
                group, image_id, self._iv(args, 1, 0), self._iv(args, 2, 0))
            Engine.get_instance().present()
        except Exception:
            pass
        return 0

    def _cifa_delay(self, *args):
        if self.headless or self.dry_run:
            return 0
        ms = self._iv(args, 0, 0)
        if ms > 0:
            time.sleep(ms / 1000.0)
        return 0

    def _cifa_call_event(self, *args):
        event_id = self._iv(args, 0, -1)
        if event_id < 0:
            return 0
        try:
            from .story import StoryManager

            sm = StoryManager.instance()
            path = sm.find_event_cifa(event_id)
            if not path:
                return 0
            ctx = {
                "current_submap_id": self.current_submap_id,
                "current_event_index": self.current_event_index,
                "current_event_x": self.current_event_x,
                "current_event_y": self.current_event_y,
                "current_item_id": self.current_item_id,
            }
            return 1 if sm.run_cifa_file(path, self.sub_scene, ctx) else 0
        except Exception:
            return 0

    def _cifa_ask_soft_star(self):
        self._cifa_old_talk(2547 + _random.randint(0, 17), 114, 0)
        return 0

    def _cifa_runsql(self, *args):
        if not args or self.save is None or not str(args[0]).strip().lower().startswith("update "):
            return 0
        conn = getattr(self.save, "conn", None)
        if conn is None:
            return 0
        try:
            conn.execute(str(args[0]))
            conn.commit()
            self.save.roles = self.save._rows("role")
            self.save.items = self.save._rows("item")
            self.save.magics = self.save._rows("magic")
            self.save.submaps = self.save._rows("submap")
            self.save.shops = self.save._rows("shop")
            self.save._build_indexes()
        except Exception:
            pass
        return 0

    def _cifa_menu(self, *args):
        arr = args[2] if len(args) >= 3 else []
        count = self._iv(args, 3, -1) if len(args) >= 4 else -1
        if not isinstance(arr, (list, tuple)):
            return 0
        items = []
        if count < 0:
            count = len(arr) - 1
        for i in range(1, min(len(arr), count + 1)):
            items.append(str(arr[i]))
        if not items:
            return 0
        if self.headless or self.dry_run:
            return 1
        return int(self.choice(items)) + 1

    def _cifa_show_message(self, *args):
        if self.headless or self.dry_run:
            return 1
        text = str(args[0]) if args else ""
        self.say("", text)
        return 1

    def _cifa_draw_length(self, *args):
        if not args:
            return 0
        return Font.get_text_draw_size(str(args[0]))

    def _cifa_random(self, *args):
        lo = int(args[0]) if args else 0
        hi = int(args[1]) if len(args) > 1 else lo
        if hi < lo:
            lo, hi = hi, lo
        return _random.randint(lo, hi)

    def _cifa_floor(self, *args):
        import math

        return int(math.floor(float(args[0]))) if args else 0

    def _cifa_to_string(self, *args):
        if not args:
            return ""
        v = args[0]
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    def _cifa_setteam(self, *args):
        return 0 if self.set_team_member(self._iv(args, 0, 0), self._iv(args, 1, -1)) else 0

    def _cifa_getteam(self, *args):
        return self.get_team_member(self._iv(args, 0, 0))

    def _cifa_equip_item(self, *args):
        return 0

    def _cifa_exit(self, *args):
        from ..framework.cifa import CifaExit

        raise CifaExit()

    def call_function(self, name: str, args):
        low = str(name).lower()
        args = tuple(args)
        if low in ("if",):
            return 0
        builtin = {
            "floor": self._cifa_floor,
            "random": self._cifa_random,
            "to_string": self._cifa_to_string,
            "print": lambda *a: 0,
            "exit": self._cifa_exit,
        }
        if low in builtin:
            return builtin[low](*args)
        alias = {
            "talk": self._cifa_talk,
            "newtalk": self._cifa_talk,
            "oldtalk": self._cifa_old_talk,
            "additem": self._cifa_add_item,
            "additemwithouthint": self._cifa_add_item_no_hint,
            "modifyevent": self._cifa_modify_event,
            "isusingitem": lambda *a: 1 if self._iv(a, 0, -1) == int(self.current_item_id) else 0,
            "askbattle": lambda *a: self._cifa_yes_no("是否戰鬥？"),
            "trybattle": self._cifa_try_battle,
            "forceexit": self._cifa_force_exit,
            "changemainmapmusic": self._cifa_play_music,
            "askjoin": lambda *a: self._cifa_yes_no("是否讓其加入？"),
            "join": self._cifa_join,
            "askrest": lambda *a: self._cifa_yes_no("是否休息？"),
            "rest": self._cifa_rest,
            "lightscene": self._cifa_light,
            "darkscene": self._cifa_dark,
            "dead": self._cifa_dead,
            "inteam": self._cifa_in_team,
            "setsubmaplayerdata": self._cifa_set_submap_layer,
            "haveitembool": self._cifa_have_item_bool,
            "oldsetSceneposition": self._cifa_set_scene_position,
            "oldsetSceneposition".lower(): self._cifa_set_scene_position,
            "teamisfull": self._cifa_team_is_full,
            "leaveteam": self._cifa_leave_team,
            "zeroallmp": self._cifa_zero_all_mp,
            "setroleusepoison": lambda *a: self._cifa_set_role_field_simple(
                self._iv(a, 0, 0), "UsePoison", self._iv(a, 1, 0)),
            "submapviewfromto": self._cifa_submap_view,
            "add3eventnum": self._cifa_add_3_event_num,
            "playanimation": self._cifa_play_animation,
            "checkrolemorality": self._cifa_check_role_morality,
            "checkroleattack": self._cifa_check_role_attack,
            "walkfromto": self._cifa_walk_from_to,
            "checkenoughmoney": self._cifa_check_enough_money,
            "oldlearnmagic": self._cifa_old_learn_magic,
            "addiq": self._cifa_add_iq,
            "setrolemagic": self._cifa_set_role_magic,
            "checkrolesexual": self._cifa_check_role_sexual,
            "addmorality": self._cifa_add_morality,
            "changesubmappic": self._cifa_change_submap_pic,
            "opensubmap": self._cifa_open_submap,
            "settowards": self._cifa_set_towards,
            "roleadditem": self._cifa_role_add_item,
            "checkfemaleinteam": self._cifa_check_female,
            "play2animation": self._cifa_play2_animation,
            "play3animation": self._cifa_play3_animation,
            "play2amination": self._cifa_play2_animation,
            "play3amination": self._cifa_play3_animation,
            "addspeed": lambda *a: self._cifa_add_stat(
                self._iv(a, 0, 0), self._iv(a, 1, 0), "Speed", 100),
            "addmaxmp": lambda *a: self._cifa_add_stat(
                self._iv(a, 0, 0), self._iv(a, 1, 0), "MaxMP", 999, "MP"),
            "addattack": lambda *a: self._cifa_add_stat(
                self._iv(a, 0, 0), self._iv(a, 1, 0), "Attack", 100),
            "addmaxhp": lambda *a: self._cifa_add_stat(
                self._iv(a, 0, 0), self._iv(a, 1, 0), "MaxHP", 999, "HP"),
            "setmptype": self._cifa_set_mp_type,
            "checkhave5item": self._cifa_check_have5,
            "asksoftstar": self._cifa_ask_soft_star,
            "showmorality": self._cifa_show_morality,
            "showfame": self._cifa_show_fame,
            "openallsubmap": self._cifa_open_all_submap,
            "checkeventid": self._cifa_check_event_id,
            "addfame": self._cifa_add_fame,
            "breakstonegate": self._cifa_break_stone_gate,
            "fightfortop": self._cifa_fight_for_top,
            "callevent": self._cifa_call_event,
            "allleave": self._cifa_all_leave,
            "checksubmappic": self._cifa_check_submap_pic,
            "check14booksplaced": self._cifa_check_14_books,
            "backhome": self._cifa_back_home,
            "setsexual": lambda *a: self._cifa_set_role_field_simple(
                self._iv(a, 0, 0), "Sexual", self._iv(a, 1, 0)),
            "shop": self._cifa_shop,
            "playmusic": self._cifa_play_music,
            "playwave": self._cifa_play_wave,
            "getitemcountinbag": self._cifa_get_item_count,
            "getitemamount": self._cifa_get_item_count,
            "autosave": self._cifa_autosave,
            "runsql": self._cifa_runsql,
            "newtalk": self._cifa_talk,
            "getitemname": self._cifa_get_item_name,
            "getrolename": self._cifa_get_role_name,
            "getsubmapname": self._cifa_get_submap_name,
            "getmagicname": self._cifa_get_magic_name,
            "getshopname": lambda *a: "",
            "gettalk": self._cifa_get_talk,
            "getrole": self._cifa_getrole,
            "setrole": self._cifa_setrole,
            "getitem": self._cifa_getitem,
            "setitem": self._cifa_setitem,
            "getmagic": self._cifa_getmagic,
            "setmagic": self._cifa_setmagic,
            "getsubmapinfo": self._cifa_getsubmapinfo,
            "setsubmapinfo": self._cifa_setsubmapinfo,
            "getshop": self._cifa_getshop,
            "setshop": self._cifa_setshop,
            "getteam": self._cifa_getteam,
            "setteam": self._cifa_setteam,
            "getkey": lambda *a: 0,
            "delay": self._cifa_delay,
            "drawrect": self._cifa_draw_rect,
            "drawstring": self._cifa_draw_string,
            "drawlength": self._cifa_draw_length,
            "showmessage": self._cifa_show_message,
            "menu": self._cifa_menu,
            "drawmainimage": lambda *a: self._cifa_draw_image("smap", *a),
            "drawheadimage": lambda *a: self._cifa_draw_image("head", *a),
            "setmainmapposition": lambda *a: (self.set_main_position(
                self._iv(a, 0, 0), self._iv(a, 1, 0)), 0)[1],
            "additem": self._cifa_add_item,
            "additemwithouthint": self._cifa_add_item_no_hint,
            "setd": self._cifa_setd,
            "getd": self._cifa_getd,
            "sets": self._cifa_set_submap_layer,
            "gets": self._cifa_get_submap_layer,
        }
        # normalized alias keys are lower-case; replace the odd mixed entry above
        alias.pop("oldsetSceneposition", None)
        fn = alias.get(low)
        if fn is not None:
            return fn(*args)
        if low.startswith("instruct_"):
            return 0
        snake = getattr(self, low, None)
        if callable(snake):
            return snake(*args)
        raise AttributeError(f"unknown host function: {name}")

    def _cifa_set_role_field_simple(self, role_id, field, value):
        role = self._role(role_id)
        if role is not None and hasattr(role, field):
            setattr(role, field, int(value))
            self._store_role(role)
        return 0

    def _cifa_walk_from_to(self, *args):
        x0, y0, x1, y1 = (self._iv(args, i, 0) for i in range(4))
        if self.sub_scene is None:
            return 0
        self.sub_scene.man_x, self.sub_scene.man_y = x1, y1
        if x1 != x0:
            self.sub_scene.towards = 1 if x1 > x0 else 2
        elif y1 != y0:
            self.sub_scene.towards = 3 if y1 > y0 else 0
        return 0

    def _cifa_show_morality(self):
        role = self._role(0)
        if role is not None and not (self.headless or self.dry_run):
            self.say("", f"你的道德指數為{role.Morality}")
        return 0

    def _cifa_show_fame(self):
        role = self._role(0)
        if role is not None and not (self.headless or self.dry_run):
            self.say("", f"你的聲望指數為{role.Fame}")
        return 0

    def _cifa_break_stone_gate(self):
        self._cifa_play_animation(-1, 3832 * 2, 3844 * 2)
        self._cifa_play3_animation(2, 3845 * 2, 3873 * 2, 3, 3874 * 2, 4, 3903 * 2)
        return 0

    def _cifa_fight_for_top(self):
        heads = [8, 21, 23, 31, 32, 43, 7, 11, 14, 20, 33, 34, 10, 12, 19, 22,
                 56, 68, 13, 55, 62, 67, 70, 71, 26, 57, 60, 64, 3, 69]
        for i in range(15):
            p = _random.randint(0, 1)
            self._cifa_old_talk(2854 + i * 2 + p, heads[i * 2 + p],
                                _random.randint(0, 1) * 4 + _random.randint(0, 1))
            if not self._cifa_try_battle(102 + i * 2 + p, 0):
                self._cifa_dead()
                return 0
            self._cifa_dark()
            self._cifa_light()
            if i % 3 == 2:
                self._cifa_old_talk(2891, 70, 4)
                self._cifa_rest()
                self._cifa_dark()
                self._cifa_light()
        for tid in (2884, 2885, 2886, 2887, 2888, 2889):
            self._cifa_old_talk(tid, 0, 3)
        self._cifa_add_item(0x8F, 1)
        return 0

    def _cifa_back_home(self, *args):
        vals = [self._iv(args, i, 0) for i in range(6)]
        self._cifa_play2_animation(*vals)
        self._cifa_force_exit()
        return 0

    def _cifa_setd(self, *args):
        sid, eidx, offset, value = (self._iv(args, i, 0) for i in range(4))
        idx, events, _ = self._event_arrays(sid)
        if events is not None and 0 <= eidx < 200:
            base = eidx * 11 + (offset // 2 if offset >= 0 else offset)
            if 0 <= base < len(events):
                events[base] = value
        return 0

    def _cifa_getd(self, *args):
        sid, eidx, offset = (self._iv(args, i, 0) for i in range(3))
        idx, events, _ = self._event_arrays(sid)
        if events is not None and 0 <= eidx < 200:
            base = eidx * 11 + (offset // 2 if offset >= 0 else offset)
            if 0 <= base < len(events):
                return int(events[base])
        return 0

    def wait(self, ms: int):
        time.sleep(max(0, ms) / 1000.0)
