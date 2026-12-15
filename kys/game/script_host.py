"""Host API: the only bridge between story scripts and the game."""
from __future__ import annotations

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

    def wait(self, ms: int):
        time.sleep(max(0, ms) / 1000.0)
