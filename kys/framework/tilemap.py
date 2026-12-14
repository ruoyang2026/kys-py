"""Tile map layer. Data driven, art agnostic."""
from __future__ import annotations

from ..core.engine import Engine
from ..core.textures import TextureManager


class TileMap:
    def __init__(self, group: str, cols: int, rows: int,
                 tile_w: int, tile_h: int, data=None, empty: int = -1):
        self.group = group
        self.cols = cols
        self.rows = rows
        self.tile_w = tile_w
        self.tile_h = tile_h
        self.empty = empty
        self.data = data if data is not None else [[empty] * cols for _ in range(rows)]
        self.auto_bake = True
        self.bake_limit = 4096 * 4096
        self._baked = None
        self._animated = []

    @property
    def pixel_w(self) -> int:
        return self.cols * self.tile_w

    @property
    def pixel_h(self) -> int:
        return self.rows * self.tile_h

    def invalidate(self):
        self._baked = None

    def at(self, col: int, row: int) -> int:
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self.data[row][col]
        return self.empty

    def set(self, col: int, row: int, value: int):
        if 0 <= col < self.cols and 0 <= row < self.rows:
            self.data[row][col] = value
            self._baked = None

    def bake(self):
        import pygame

        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        prepare = eng.prepared_surface
        surface = pygame.Surface((self.pixel_w, self.pixel_h)).convert_alpha()
        items = []
        self._animated = []
        for row in range(self.rows):
            line = self.data[row]
            for col in range(self.cols):
                value = line[col]
                if value == self.empty:
                    continue
                tex = tm.get_texture(self.group, value)
                if tex is None:
                    continue
                tex.load()
                if tex.tex[0] is None:
                    continue
                if tex.count > 1:
                    self._animated.append((col, row, tex))
                    continue
                sx = col * self.tile_w - int(tex.logical_dx)
                sy = row * self.tile_h - int(tex.logical_dy)
                items.append((prepare(tex.tex[0], (255, 255, 255), 255,
                                      self.tile_w, self.tile_h), (sx, sy)))
        if items:
            surface.blits(items, doreturn=False)
        self._baked = surface

    def draw(self, camera, layer: int = 0, alpha: int = 255):
        eng = Engine.get_instance()
        if self.auto_bake and self._baked is None \
                and self.pixel_w * self.pixel_h <= self.bake_limit:
            self.bake()
        camx, camy = int(camera.x), int(camera.y)
        target = eng.target if eng.target is not None else eng.window
        if self._baked is not None:
            target.blit(self._baked, (-camx, -camy))
            eng.render_times += 1
            if not self._animated:
                return
        from .node import RunNode

        show = RunNode.get_show_times()
        prepare = eng.prepared_surface
        items = []
        append = items.append
        if self._baked is not None:
            for col, row, tex in self._animated:
                sx = col * self.tile_w - camx
                sy = row * self.tile_h - camy
                if sx < -self.tile_w or sy < -self.tile_h \
                        or sx > camera.w or sy > camera.h:
                    continue
                frame = show % tex.count
                append((prepare(tex.tex[frame], (255, 255, 255), alpha,
                                self.tile_w, self.tile_h),
                        (sx - int(tex.logical_dx), sy - int(tex.logical_dy))))
            if items:
                target.blits(items, doreturn=False)
                eng.render_times += len(items)
            return

        tm = TextureManager.get_instance()
        x0 = max(0, camx // self.tile_w)
        y0 = max(0, camy // self.tile_h)
        x1 = min(self.cols, (camx + camera.w) // self.tile_w + 2)
        y1 = min(self.rows, (camy + camera.h) // self.tile_h + 2)
        cache = {}
        for row in range(y0, y1):
            line = self.data[row]
            for col in range(x0, x1):
                value = line[col]
                if value == self.empty:
                    continue
                tex = cache.get(value)
                if tex is None:
                    tex = tm.get_texture(self.group, value)
                    if tex is not None:
                        tex.load()
                    cache[value] = tex
                if tex is None or tex.tex[0] is None:
                    continue
                frame = 0
                if tex.count > 1:
                    frame = show % tex.count
                sx = col * self.tile_w - camx - int(tex.logical_dx)
                sy = row * self.tile_h - camy - int(tex.logical_dy)
                append((prepare(tex.tex[frame], (255, 255, 255), alpha,
                                self.tile_w, self.tile_h), (sx, sy)))
        if items:
            target.blits(items, doreturn=False)
            eng.render_times += len(items)
