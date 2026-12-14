"""Ported from src/UIRenderer.h, src/UIRenderer.cpp."""
from __future__ import annotations

from dataclasses import dataclass

import pygame

from . import engine as engine_mod



@dataclass
class TextCommand:
    text: str
    size: int
    x: int
    y: int
    color: tuple
    alpha: int


@dataclass
class FillCommand:
    color: tuple
    x: int
    y: int
    w: int
    h: int
    blend: int


@dataclass
class TextureCommand:
    texture: object
    x: int
    y: int
    info: object
    w: int
    h: int


@dataclass
class RawCommand:
    surface: pygame.Surface
    x: int
    y: int
    w: int
    h: int



class UIRenderer:
    _inst: "UIRenderer | None" = None

    def __init__(self):
        self.commands: list = []
        self.executing = False

    @classmethod
    def get_instance(cls) -> "UIRenderer":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def is_executing(self) -> bool:
        return self.executing

    def draw_text(self, text: str, size: int, x: int, y: int, color, alpha: int):
        self.commands.append(TextCommand(text, size, x, y, color, alpha))

    def fill_color(self, color, x: int, y: int, w: int, h: int, blend: int = 1):
        self.commands.append(FillCommand(color, x, y, w, h, blend))

    def draw_texture(self, texture, x: int, y: int, info, w: int = -1, h: int = -1):
        if texture is None:
            return
        self.commands.append(TextureCommand(texture, x, y, info, w, h))

    def draw_raw(self, surface, x: int, y: int, w: int, h: int):
        if surface is None:
            return
        self.commands.append(RawCommand(surface, x, y, w, h))


    def execute(self):
        eng = engine_mod.Engine.get_instance()
        px, py, pw, ph = eng.get_present_rect()
        ui_w, ui_h = eng.get_ui_size()
        if pw <= 0 or ph <= 0 or ui_w <= 0 or ui_h <= 0:
            self.commands.clear()
            return
        self._run(px, py, pw / ui_w, ph / ui_h, pw, ph)

    def flush_to_main(self):
        if not self.commands:
            return
        eng = engine_mod.Engine.get_instance()
        main = eng.get_main_texture()
        if main is None:
            return
        self._run(0, 0, 1.0, 1.0, main.get_width(), main.get_height())

    def _run(self, px, py, sx, sy, full_w, full_h):
        from .font import Font
        from .textures import TextureManager

        self.executing = True
        eng = engine_mod.Engine.get_instance()
        try:
            for cmd in self.commands:
                if isinstance(cmd, TextCommand):
                    Font.get_instance().render_text(
                        cmd.text, max(1, int(cmd.size * sx)),
                        px + int(cmd.x * sx), py + int(cmd.y * sy),
                        cmd.color, cmd.alpha)
                elif isinstance(cmd, FillCommand):
                    w = full_w if cmd.w < 0 else int(cmd.w * sx)
                    h = full_h if cmd.h < 0 else int(cmd.h * sy)
                    eng.fill_color(cmd.color, px + int(cmd.x * sx), py + int(cmd.y * sy),
                                   w, h, cmd.blend)
                elif isinstance(cmd, RawCommand):
                    w = max(1, int(cmd.w * sx))
                    h = max(1, int(cmd.h * sy))
                    surf = cmd.surface
                    if surf.get_size() != (w, h):
                        surf = pygame.transform.smoothscale(surf, (w, h))
                    target = eng.target if eng.target is not None else eng.window
                    target.blit(surf, (px + int(cmd.x * sx), py + int(cmd.y * sy)))
                else:
                    tex = cmd.texture
                    tex.load()
                    info = cmd.info
                    info.zoom_x *= sx
                    info.zoom_y *= sy
                    w = -1 if cmd.w < 0 else int(cmd.w * sx)
                    h = -1 if cmd.h < 0 else int(cmd.h * sy)
                    x = px + int((cmd.x - tex.logical_dx) * sx) + tex.logical_dx
                    y = py + int((cmd.y - tex.logical_dy) * sy) + tex.logical_dy
                    TextureManager.get_instance().render_texture(tex, x, y, info, w, h)
        finally:
            self.commands.clear()
            self.executing = False


