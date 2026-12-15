"""Ported from src/TitleScene.h, src/TitleScene.cpp."""
from __future__ import annotations

from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..framework.ui import Button, Menu, InputBox, NinePatch
from ..framework.node import RunNode
from ..framework.particles import ParticleExample
from ..core.textures import TextureManager
from ..framework.node import RunNode
from ..core import events
import os
import random


class SlotSelect(RunNode):
    def __init__(self):
        super().__init__()
        self.index = 1
        self.result = -1
        self.dark_ = 1
        self.set_size(620, 520)

    def _exists(self, slot: int) -> bool:
        base = os.path.join(GameUtil.PATH(), "save")
        archive = os.path.join(base, f"{slot}.zip")
        db = os.path.join(base, f"{slot}.db")
        return os.path.exists(archive) or (os.path.exists(db) and os.path.getsize(db) > 0)

    def draw(self):
        eng = Engine.get_instance()
        self.set_position((eng.ui_w - self.w_) // 2, (eng.ui_h - self.h_) // 2)
        NinePatch(TextureManager.get_instance().image("ui/panel"), 20).draw(
            (self.x_, self.y_, self.w_, self.h_))
        Font.get_instance().draw("读取进度", 28, self.x_ + 30, self.y_ + 24)
        for slot in range(12):
            row, col = slot % 6, slot // 6
            x = self.x_ + 50 + col * 280
            y = self.y_ + 90 + row * 56
            if slot == self.index:
                Engine.get_instance().fill_color((90, 70, 20, 180), x - 10, y - 8, 250, 48)
            state = "有存档" if self._exists(slot) else "空"
            Font.get_instance().draw(f"{slot:2d}    {state}", 24, x, y,
                                     (255, 225, 150, 255) if slot == self.index else (230, 230, 230, 255))
        Font.get_instance().draw("↑↓ 选择   Enter 读取   Esc 返回", 20,
                                 self.x_ + 30, self.y_ + self.h_ - 40, (180, 220, 255, 255))

    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        if e.key == events.K_UP:
            self.index = (self.index - 1) % 12
        elif e.key == events.K_DOWN:
            self.index = (self.index + 1) % 12
        elif e.key in (events.K_RETURN, events.K_SPACE):
            if self._exists(self.index):
                self.exit_with_result(self.index)
        elif e.key == events.K_ESCAPE:
            self.exit_with_result(-1)


class RandomRoleScreen(RunNode):
    """Ported from src/RandomRole.cpp."""

    ACTIONS = ["隨機", "確定", "取消"]

    def __init__(self, save):
        super().__init__()
        self.save = save
        self.index = 0
        self.full_window_ = 1
        self.dark_ = 1
        from .ui import StatusPanel

        self.status = StatusPanel(save)
        self.status.show_actions = False
        self.status.show_random_properties = True
        self.status.forced_role_id = 0

    def on_entrance(self):
        self.randomize_role()

    def randomize_role(self):
        role = self.save.role_state(0)
        if role is None:
            return
        role.MaxHP = 25 + random.randrange(26)
        role.HP = role.MaxHP
        role.MaxMP = 25 + random.randrange(26)
        role.MP = role.MaxMP
        role.MPType = random.randrange(2)
        role.IncLife = 1 + random.randrange(10)
        role.Attack = 25 + random.randrange(6)
        role.Speed = 25 + random.randrange(6)
        role.Defence = 25 + random.randrange(6)
        role.Medicine = 25 + random.randrange(6)
        role.UsePoison = 25 + random.randrange(6)
        role.Detoxification = 25 + random.randrange(6)
        role.Fist = 25 + random.randrange(6)
        role.Sword = 25 + random.randrange(6)
        role.Knife = 25 + random.randrange(6)
        role.Unusual = 25 + random.randrange(6)
        role.HiddenWeapon = 25 + random.randrange(6)
        role.IQ = 1 + random.randrange(100)
        magic0 = int(role.MagicID[0]) if role.MagicID else -1
        role.EquipMagic = [magic0, magic0, magic0, magic0]
        self.save.write_role_state(role)
        self.status.forced_role_id = 0

    def draw(self):
        eng = Engine.get_instance()
        eng.fill_color((0, 0, 0, 192), 0, 0, -1, -1)
        self.status.draw()
        x, y = 185 + 300, 675
        for i, label in enumerate(self.ACTIONS):
            bx = x + i * 90
            if i == self.index:
                eng.fill_color((90, 70, 20, 190), bx - 4, y - 4, 86, 34)
            Font.get_instance().draw(label, 22, bx, y,
                                     (255, 225, 150, 255) if i == self.index else (230, 230, 230, 255))
        Font.get_instance().draw("←→ 選擇  Enter 確認  Esc 取消", 18, 40, 700,
                                 (180, 220, 255, 255))

    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        if e.key in (events.K_LEFT, events.K_UP):
            self.index = (self.index - 1) % len(self.ACTIONS)
        elif e.key in (events.K_RIGHT, events.K_DOWN):
            self.index = (self.index + 1) % len(self.ACTIONS)
        elif e.key in (events.K_RETURN, events.K_SPACE):
            if self.index == 0:
                self.randomize_role()
            elif self.index == 1:
                self.exit_with_result(0)
            else:
                self.exit_with_result(-1)
        elif e.key == events.K_ESCAPE:
            self.exit_with_result(-1)


class TitleScene(RunNode):
    def __init__(self):
        super().__init__()
        self.full_window_ = 1
        self.battle_mode_ = GameUtil.get_instance().get_int("game", "battle_mode", 0)
        self.menu_ = Menu()
        self.menu_.set_position(560, 550)
        self.menu_.add_child_at(Button(), -180, 0).set_texture("title", 3, 23, 23)
        self.menu_.add_child_at(Button(), 20, 0).set_texture("title", 4, 24, 24)
        self.menu_.add_child_at(Button(), 220, 0).set_texture("title", 6, 26, 26)
        self.count_ = 0

        eng = Engine.get_instance()
        if self.battle_mode_ == 2:
            pe = ParticleExample()
            pe.set_style(ParticleExample.FIRE)
            self.add_child_at(pe, 490, 80)
            pe.set_size(20, 20)
        elif self.battle_mode_ == 3:
            pe = ParticleExample()
            pe.set_position(int(eng.get_window_width() * 0.15), 0)
            pe.set_style(ParticleExample.RAIN)
            pe.set_total_particles(2000)
            pe.set_pos_var((eng.get_window_width() * 0.85, -50))
            pe.reset_system()
            pe.set_emission_rate(200)
            pe.set_gravity((200, 50))
            self.add_child(pe)


    @staticmethod
    def get_title_texture_id(battle_mode: int) -> int:
        if battle_mode == 2:
            return 153
        return 154

    @staticmethod
    def get_title_texture_y(texture_id: int) -> int:
        tex = TextureManager.get_instance().get_texture("title", texture_id)
        if tex is None:
            return 0
        tex.load()
        return (Engine.get_instance().ui_h - tex.logical_h) // 2

    def draw(self):
        eng = Engine.get_instance()
        eng.fill_color((0, 0, 0, 255), 0, 0, eng.get_window_width(), eng.get_window_height())
        texture_id = self.get_title_texture_id(self.battle_mode_)
        TextureManager.get_instance().render_texture(
            "title", texture_id, 0, self.get_title_texture_y(texture_id))
        Font.get_instance().draw(GameUtil.VERSION(), 28, 0, 0)

    def start_game(self, slot: int):
        from .mainmap import MainMapScene

        scene = MainMapScene()
        scene.slot = slot
        scene.run()

    def _start_new_game(self):
        from .save import Save

        save = Save(GameUtil.PATH())
        if not save.load(0):
            return
        role = save.role_state(0)
        initial = role.Name if role is not None else ""
        box = InputBox("請輸入你的名字", 30, initial)
        box.run()
        if box.result < 0:
            return
        name = box.text.strip()
        if not name:
            return
        if role is not None:
            role.Name = name
            save.write_role_state(role)
        random_role = RandomRoleScreen(save)
        if random_role.run() != 0:
            return
        from .mainmap import MainMapScene

        game = GameUtil.get_instance()
        scene = MainMapScene()
        scene.save = save
        scene.slot = 0
        scene.man_x = int(save.base.MainMapX)
        scene.man_y = int(save.base.MainMapY)
        scene.towards = 1
        scene.pending_submap_id = int(game.get_int("constant", "begin_scene", 70))
        scene.pending_submap_x = int(game.get_int("constant", "begin_sx", 19))
        scene.pending_submap_y = int(game.get_int("constant", "begin_sy", 20))
        scene.pending_begin_event = int(game.get_int("constant", "begin_event", -1))
        scene.run()

    def deal_event(self, e):
        r = self.menu_.run()
        if r == 0:
            self._start_new_game()
        elif r == 1:
            slot = SlotSelect().run()
            if slot >= 0:
                save = None
                from .save import Save

                save = Save(GameUtil.PATH())
                if save.load(slot):
                    from .mainmap import MainMapScene

                    scene = MainMapScene()
                    scene.save = save
                    scene.slot = slot
                    scene.man_x = int(save.base.MainMapX)
                    scene.man_y = int(save.base.MainMapY)
                    scene.towards = int(save.base.FaceTowards)
                    if int(save.base.InSubMap) >= 0:
                        scene.pending_submap_id = int(save.base.InSubMap)
                        scene.pending_submap_x = int(save.base.SubMapX)
                        scene.pending_submap_y = int(save.base.SubMapY)
                    scene.run()
        elif r == 2:
            self.set_exit(True)
            Engine.get_instance().stop = True


