"""Ported from src/MainScene.cpp (map layers + iso draw loop, no walking yet)."""
from __future__ import annotations

import os
import struct

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import TextureManager
from ..framework.node import RunNode
from ..framework.scene import Scene

MAINMAP_COORD_COUNT = 480


class MapLayer:
    def __init__(self, path: str, coord: int = MAINMAP_COORD_COUNT):
        self.coord = coord
        self.data = [0] * (coord * coord)
        if os.path.exists(path):
            raw = open(path, "rb").read()
            n = min(len(raw) // 2, coord * coord)
            vals = struct.unpack("<" + "h" * n, raw[: n * 2])
            self.data[:n] = vals

    def at(self, x: int, y: int) -> int:
        if 0 <= x < self.coord and 0 <= y < self.coord:
            return self.data[x + y * self.coord]
        return 0


class MainMapScene(Scene):
    def __init__(self):
        super().__init__()
        self.tile_scale = 1
        self.force_tile_scale = 0
        self.tile_w = 18
        self.tile_h = 9
        self.man_x = 240
        self.man_y = 240
        self.offset_x = 0
        self.offset_y = 0
        self.earth = None
        self.surface = None
        self.building = None
        self.debug = True
        self.last_ticks = 0.0
        self.fps = 0.0
        self.towards = 1
        self.step = 0
        self.move_acc = 0.0
        self.man_pic_0 = 2501
        self.man_pic_count = 7

    def on_entrance(self):
        game = GameUtil.get_instance()
        path = GameUtil.PATH() + "resource/"
        self.tile_scale = self.force_tile_scale or max(1, game.get_int("game", "tile_scale", 1))
        self.tile_w = 18 * self.tile_scale
        self.tile_h = 9 * self.tile_scale
        self.earth = MapLayer(path + "earth.002")
        self.surface = MapLayer(path + "surface.002")
        self.building = MapLayer(path + "building.002")
        for layer in (self.earth, self.surface, self.building):
            for i in range(len(layer.data)):
                layer.data[i] //= 2
        w = game.get_int("game", "render_width", 1280)
        h = game.get_int("game", "render_height", 720)
        self.setup_world(max(1, w), max(1, h))
        self.last_ticks = Engine.get_ticks()

    def _pos(self, x: int, y: int):
        cx = self.world_w // 2
        cy = self.world_h // 2
        return (x - self.man_x - (y - self.man_y)) * self.tile_w + cx, \
               (x - self.man_x + y - self.man_y) * self.tile_h + cy

    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        self.fps = 1000.0 / dt if dt > 0 else 0.0
        keys = pygame.key.get_pressed()
        dx = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        dy = keys[pygame.K_DOWN] - keys[pygame.K_UP]
        if dx or dy:
            self.move_acc += dt * 0.008
            if self.move_acc >= 1.0:
                self.move_acc = 0.0
                self.man_x = max(0, min(MAINMAP_COORD_COUNT - 1, self.man_x + dx))
                self.man_y = max(0, min(MAINMAP_COORD_COUNT - 1, self.man_y + dy))
                if dy:
                    self.towards = 0 if dy < 0 else 1
                else:
                    self.towards = 2 if dx < 0 else 3
                self.step = self.step % 6 + 1
        else:
            self.move_acc = 0.0
            self.step = 0

    def draw(self):
        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        self.begin_world()
        eng.fill_color((0, 0, 0, 255), 0, 0, -1, -1)

        cx = self.world_w // 2
        cy = self.world_h // 2
        tw, th = self.tile_w, self.tile_h
        vw = cx // tw // 2 + 6
        vs = cy // th + 4
        prepare = eng.prepared_surface
        target = eng.target if eng.target is not None else eng.window
        items = []
        append = items.append
        buildings = []
        cache = {}
        earth = self.earth.data
        surface = self.surface.data
        building = self.building.data
        coord = MAINMAP_COORD_COUNT

        def tex_for(value):
            tex = cache.get(value)
            if tex is None:
                tex = tm.get_texture("mmap", value)
                if tex is not None:
                    tex.load()
                cache[value] = tex
            return tex

        for s in range(-vs, vs + 18):
            half = int(s / 2)
            for i in range(-vw, vw + 1):
                ix = self.man_x + i + half
                iy = self.man_y - i + (s - half)
                if ix < 0 or ix >= coord or iy < 0 or iy >= coord:
                    continue
                px = (ix - self.man_x - (iy - self.man_y)) * tw + cx + self.offset_x
                py = (ix - self.man_x + iy - self.man_y) * th + cy + self.offset_y
                if px < -tw * 3 or py < -th * 6 or px > self.world_w + tw * 2 or py > self.world_h + th * 6:
                    continue
                idx = ix + iy * coord
                value = earth[idx]
                if value > 0:
                    tex = tex_for(value)
                    if tex is not None and tex.tex[0] is not None:
                        append((prepare(tex.tex[0], (255, 255, 255), 255),
                                (px - int(tex.logical_dx), py - int(tex.logical_dy))))
                value = surface[idx]
                if value > 0:
                    tex = tex_for(value)
                    if tex is not None and tex.tex[0] is not None:
                        append((prepare(tex.tex[0], (255, 255, 255), 255),
                                (px - int(tex.logical_dx), py - int(tex.logical_dy))))
                value = building[idx]
                if value > 0:
                    tex = tex_for(value)
                    if tex is not None and tex.tex[0] is not None:
                        w = tex.w
                        h = tex.h
                        dy = tex.dy
                        c = ((ix + iy) - (w + tw * 2 - 1) // (tw * 2)
                             - (dy - h + 1) // (th // 2)) * 1024 + ix
                        buildings.append((c, tex, px, py))

        if items:
            target.blits(items, doreturn=False)
            eng.render_times += len(items)
        buildings.sort(key=lambda b: b[0])
        for _, tex, px, py in buildings:
            eng.set_color(tex.tex[0], (255, 255, 255, 255))
            eng.render_texture(tex.tex[0], px - tex.logical_dx, py - tex.logical_dy)

        man_pic = self.man_pic_0 + self.towards * self.man_pic_count + self.step
        man_tex = tm.get_texture("mmap", man_pic)
        if man_tex is not None:
            man_tex.load()
            if man_tex.tex[0] is not None:
                eng.set_color(man_tex.tex[0], (255, 255, 255, 255))
                eng.render_texture(man_tex.tex[0], cx - man_tex.logical_dx, cy - man_tex.logical_dy)
        self.end_world()

        if self.debug:
            Font.get_instance().draw(
                f"FPS {self.fps:5.1f}  map {self.man_x},{self.man_y}  tile {tw}x{th}"
                f"  world {self.world_w}x{self.world_h}  buildings {len(buildings)}",
                18, 24, self.world_h - 30, (200, 255, 200, 255))

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN and e.key == events.K_ESCAPE:
            self.set_exit(True)
            Engine.get_instance().stop = True
        if e.type == events.EVENT_KEY_DOWN and e.key == pygame.K_F1:
            self.debug = not self.debug
