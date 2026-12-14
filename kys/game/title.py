"""Ported from src/TitleScene.h, src/TitleScene.cpp."""
from __future__ import annotations

from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..framework.ui import Button, Menu
from ..framework.node import RunNode
from ..framework.particles import ParticleExample
from ..core.textures import TextureManager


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

    def deal_event(self, e):
        r = self.menu_.run()
        if r == 0:
            print("[kys-py] new game is not implemented yet")
            self.set_exit(True)
        elif r == 1:
            print("[kys-py] load game is not implemented yet")
        elif r == 2:
            self.set_exit(True)
            Engine.get_instance().stop = True


