"""Ported from src/SubScene.cpp (simplified: 6 layers, walking, exits)."""
from __future__ import annotations

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import TextureManager
from ..framework.scene import Scene
from .mainmap import KEY_TO_DIR, TILE_H_0, TILE_W_0, TOWARDS_LEFT_DOWN, \
    TOWARDS_LEFT_UP, TOWARDS_RIGHT_DOWN, TOWARDS_RIGHT_UP

SUBMAP_COORD = 64


class SubScene(Scene):
    def __init__(self, save, submap_index: int):
        super().__init__()
        self.save = save
        self.submap_index = submap_index
        self.info = save.submap_info(submap_index)
        self.tile_scale = 1
        self.tile_w = TILE_W_0
        self.tile_h = TILE_H_0
        self.man_x = int(self.info.get("EntranceX", 32) or 32)
        self.man_y = int(self.info.get("EntranceY", 32) or 32)
        self.towards = TOWARDS_RIGHT_DOWN
        self.step = 0
        self.debug = True
        self.last_ticks = 0.0
        self.fps = 0.0
        self.walking = False
        self.walk_from = (0, 0)
        self.walk_to = (0, 0)
        self.walk_started = 0.0
        self.walk_duration = 66.0
        self.walk_progress = 0.0
        self.man_pic_0 = 2501
        self.man_pic_count = 7
        self.layers = save.submap_layers[submap_index]
        self.tex_tab = [None] * 4096

    def on_entrance(self):
        game = GameUtil.get_instance()
        self.tile_scale = max(1, game.get_int("game", "tile_scale", 1))
        self.tile_w = TILE_W_0 * self.tile_scale
        self.tile_h = TILE_H_0 * self.tile_scale
        w = game.get_int("game", "render_width", 1280)
        h = game.get_int("game", "render_height", 720)
        mode = game.get_int("game", "smooth_walking", 2)
        self.walk_duration = [0.0, 33.0, 66.0, 150.0][mode if 0 <= mode < 4 else 2]
        self.setup_world(max(1, w), max(1, h))
        self.last_ticks = Engine.get_ticks()
        from .story import StoryManager

        StoryManager.instance().on_submap_enter(self)

    def _event_at(self, x: int, y: int):
        if not (0 <= x < SUBMAP_COORD and 0 <= y < SUBMAP_COORD):
            return None
        idx = int(self.layers[3][x + y * SUBMAP_COORD])
        if idx <= 0:
            return None
        return self.save.submap_event(self.submap_index, idx)

    def can_walk(self, x: int, y: int) -> bool:
        if not (0 <= x < SUBMAP_COORD and 0 <= y < SUBMAP_COORD):
            return False
        ev = self._event_at(x, y)
        if ev is not None and int(ev[0]) != 0:
            return False
        if int(self.layers[1][x + y * SUBMAP_COORD]) // 2 > 0:
            return False
        return True

    def _walk_offset(self):
        if not self.walking:
            return 0, 0
        dx = self.walk_to[0] - self.walk_from[0]
        dy = self.walk_to[1] - self.walk_from[1]
        p = self.walk_progress
        return (-int(round((dx - dy) * self.tile_w * p)),
                -int(round((dx + dy) * self.tile_h * p)))

    def _start_walk(self, dx: int, dy: int, towards: int) -> bool:
        nx, ny = self.man_x + dx, self.man_y + dy
        self.towards = towards
        if not self.can_walk(nx, ny):
            return False
        if self.walk_duration <= 0:
            self.man_x, self.man_y = nx, ny
            self.step = self.step % 6 + 1
            self._check_exit()
            return True
        self.walk_from = (self.man_x, self.man_y)
        self.walk_to = (nx, ny)
        self.walk_started = Engine.get_ticks()
        self.walk_progress = 0.0
        self.walking = True
        return True

    def _check_exit(self) -> bool:
        for i in range(3):
            ex = int(self.info.get(f"ExitX{i + 1}", -1) or -1)
            ey = int(self.info.get(f"ExitY{i + 1}", -1) or -1)
            if ex == self.man_x and ey == self.man_y:
                self.exit_with_result(0)
                return True
        return False

    def handle_frame_start(self) -> bool:
        if not self.walking or self.walk_duration <= 0:
            return False
        now = Engine.get_ticks()
        self.walk_progress = min(1.0, (now - self.walk_started) / self.walk_duration)
        if self.walk_progress < 1.0:
            return False
        self.man_x, self.man_y = self.walk_to
        self.walking = False
        self.walk_progress = 0.0
        self.step = self.step % 6 + 1
        self._check_exit()
        return True

    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        self.fps = 1000.0 / dt if dt > 0 else 0.0
        if self.walking:
            return
        keys = pygame.key.get_pressed()
        for key, (dx, dy, towards) in KEY_TO_DIR.items():
            if keys[key]:
                self._start_walk(dx, dy, towards)
                break
        else:
            self.step = 0

    def _tex(self, value: int):
        ent = self.tex_tab[value] if value < len(self.tex_tab) else None
        if ent is None:
            tex = TextureManager.get_instance().get_texture("smap", value)
            if tex is None:
                self.tex_tab[value] = (None, 0, 0)
                return None
            tex.load()
            if tex.tex[0] is None:
                self.tex_tab[value] = (None, 0, 0)
                return None
            ent = (tex.tex[0].surf, int(tex.logical_dx), int(tex.logical_dy))
            self.tex_tab[value] = ent
        return ent

    def draw(self):
        eng = Engine.get_instance()
        self.begin_world()
        eng.fill_color((0, 0, 0, 255), 0, 0, -1, -1)
        cx = self.world_w // 2
        cy = self.world_h // 2
        tw, th = self.tile_w, self.tile_h
        vw = cx // tw // 2 + 6
        vs = cy // th + 4
        off_x, off_y = self._walk_offset()
        target = eng.target if eng.target is not None else eng.window
        ground = []
        upper = []
        gappend = ground.append
        uappend = upper.append
        tex = self._tex
        earth = self.layers[0]
        building = self.layers[1]
        deco = self.layers[2]
        for s in range(-vs, vs + 18):
            half = int(s / 2)
            for i in range(-vw, vw + 1):
                ix = self.man_x + i + half
                iy = self.man_y - i + (s - half)
                if not (0 <= ix < SUBMAP_COORD and 0 <= iy < SUBMAP_COORD):
                    continue
                px = (ix - self.man_x - (iy - self.man_y)) * tw + cx + off_x
                py = (ix - self.man_x + iy - self.man_y) * th + cy + off_y
                if px < -tw * 3 or py < -th * 6 or px > self.world_w + tw * 2 or py > self.world_h + th * 6:
                    continue
                idx = ix + iy * SUBMAP_COORD
                bh = int(self.layers[4][idx])
                v = int(earth[idx]) // 2
                if v > 0:
                    ent = tex(v)
                    if ent and ent[0] is not None:
                        gappend((ent[0], (px - ent[1], py - ent[2])))
                v = int(building[idx]) // 2
                if v > 0:
                    ent = tex(v)
                    if ent and ent[0] is not None:
                        uappend((ix + iy, 0, ix, ent, px, py))
                v = int(deco[idx]) // 2
                if v > 0:
                    dh = int(self.layers[5][idx])
                    ent = tex(v)
                    if ent and ent[0] is not None:
                        uappend((ix + iy, dh, ix, ent, px, py - dh * self.tile_scale))
        if ground:
            target.blits(ground, doreturn=False)
            eng.render_times += len(ground)
        upper.sort(key=lambda b: (b[0], b[1], b[2]))
        for _, _, _, ent, px, py in upper:
            eng.render_texture(ent[0], px - ent[1], py - ent[2])

        man_pic = self.man_pic_0 + self.towards * self.man_pic_count + self.step
        man = self._tex(man_pic)
        if man and man[0] is not None:
            eng.render_texture(man[0], cx - man[1], cy - man[2])
        self.end_world()

        if self.debug:
            Font.get_instance().draw(
                f"SubMap {self.info.get('ID')} {self.info.get('Name')}  "
                f"pos {self.man_x},{self.man_y}  FPS {self.fps:5.1f}",
                18, self.world_w - 520, self.world_h - 26, (220, 220, 255, 255))

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN and e.key == events.K_ESCAPE:
            self.exit_with_result(-1)
        if e.type == events.EVENT_KEY_DOWN and e.key == pygame.K_F1:
            self.debug = not self.debug
