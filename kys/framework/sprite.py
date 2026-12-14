"""Sprite with its own frame clock, independent of the global present counter."""
from __future__ import annotations

from ..core.engine import Engine
from ..core.textures import TextureManager


class Sprite:
    def __init__(self, group: str, index: int, fps: float = 8.0, loop: bool = True):
        self.group = group
        self.index = index
        self.fps = fps
        self.loop = loop
        self.time = 0.0
        self.frame = 0
        self.playing = True
        self.finished = False
        self.flip = False
        self.zoom = 1.0
        self.alpha = 255

    def _wrapper(self):
        tex = TextureManager.get_instance().get_texture(self.group, self.index)
        if tex is not None:
            tex.load()
        return tex

    def update(self, dt_ms: float):
        if not self.playing:
            return
        tex = self._wrapper()
        count = max(1, tex.count if tex else 1)
        self.time += dt_ms
        step = 1000.0 / max(0.001, self.fps)
        while self.time >= step:
            self.time -= step
            self.frame += 1
            if self.frame >= count:
                if self.loop:
                    self.frame = 0
                else:
                    self.frame = count - 1
                    self.playing = False
                    self.finished = True
                    break

    def draw(self, x: int, y: int):
        tex = self._wrapper()
        if tex is None or tex.tex[0] is None:
            return
        frame = min(self.frame, max(0, tex.count - 1))
        surf = tex.tex[frame]
        eng = Engine.get_instance()
        w = int(tex.logical_w * self.zoom)
        h = int(tex.logical_h * self.zoom)
        if self.alpha < 255:
            eng.set_color(surf, (255, 255, 255, self.alpha))
        else:
            eng.set_color(surf, (255, 255, 255, 255))
        if self.flip:
            from pygame import transform

            surf = transform.flip(surf, True, False)
        eng.render_texture(surf, x - int(tex.logical_dx * self.zoom),
                           y - int(tex.logical_dy * self.zoom), w, h)
