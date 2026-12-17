"""Ported from src/MainScene.cpp (map layers, iso draw, walking)."""
from __future__ import annotations

import heapq
import os
import struct

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import TextureManager
from ..framework.scene import Scene

MAINMAP_COORD_COUNT = 480
TILE_W_0 = 18
TILE_H_0 = 9
TOWARDS_RIGHT_UP = 0
TOWARDS_RIGHT_DOWN = 1
TOWARDS_LEFT_UP = 2
TOWARDS_LEFT_DOWN = 3

KEY_TO_DIR = {
    pygame.K_LEFT: (-1, 0, TOWARDS_LEFT_UP),
    pygame.K_a: (-1, 0, TOWARDS_LEFT_UP),
    pygame.K_DOWN: (0, 1, TOWARDS_LEFT_DOWN),
    pygame.K_s: (0, 1, TOWARDS_LEFT_DOWN),
    pygame.K_RIGHT: (1, 0, TOWARDS_RIGHT_DOWN),
    pygame.K_d: (1, 0, TOWARDS_RIGHT_DOWN),
    pygame.K_UP: (0, -1, TOWARDS_RIGHT_UP),
    pygame.K_w: (0, -1, TOWARDS_RIGHT_UP),
}


def walk_direction_from_pressed(pressed):
    """C++ Scene::heldWalkKey bindings: fixed WASD letters + arrow keys."""
    for key, value in (
        (pygame.K_a, (-1, 0, TOWARDS_LEFT_UP)),
        (pygame.K_s, (0, 1, TOWARDS_LEFT_DOWN)),
        (pygame.K_d, (1, 0, TOWARDS_RIGHT_DOWN)),
        (pygame.K_w, (0, -1, TOWARDS_RIGHT_UP)),
        (pygame.K_LEFT, (-1, 0, TOWARDS_LEFT_UP)),
        (pygame.K_DOWN, (0, 1, TOWARDS_LEFT_DOWN)),
        (pygame.K_RIGHT, (1, 0, TOWARDS_RIGHT_DOWN)),
        (pygame.K_UP, (0, -1, TOWARDS_RIGHT_UP)),
    ):
        try:
            if pressed[key]:
                return value
        except (IndexError, KeyError):
            continue
    return None


_EVENT_WALK_DIRS = {
    events.K_LEFT: (-1, 0, TOWARDS_LEFT_UP),
    events.K_DOWN: (0, 1, TOWARDS_LEFT_DOWN),
    events.K_RIGHT: (1, 0, TOWARDS_RIGHT_DOWN),
    events.K_UP: (0, -1, TOWARDS_RIGHT_UP),
    97: (-1, 0, TOWARDS_LEFT_UP),
    115: (0, 1, TOWARDS_LEFT_DOWN),
    100: (1, 0, TOWARDS_RIGHT_DOWN),
    119: (0, -1, TOWARDS_RIGHT_UP),
}


def walk_direction_from_event_key(key):
    """Map GameEventQueue key codes (arrows + WASD) to a walk direction."""
    return _EVENT_WALK_DIRS.get(int(key))


def is_wall_tile(v: int) -> bool:
    return (701 <= v <= 1139) or (1410 <= v <= 1436) or (1505 <= v <= 1621) \
        or (1816 <= v <= 1849) or (2116 <= v <= 2144) or (2184 <= v <= 2285)


def is_water(v: int) -> bool:
    return v == 419 or (179 <= v <= 181) or (253 <= v <= 335) or (508 <= v <= 511)


class MapLayer:
    def __init__(self, path: str, coord: int = MAINMAP_COORD_COUNT, divide: bool = True):
        self.coord = coord
        self.data = [0] * (coord * coord)
        if os.path.exists(path):
            raw = open(path, "rb").read()
            n = min(len(raw) // 2, coord * coord)
            vals = struct.unpack("<" + "h" * n, raw[: n * 2])
            self.data[:n] = [(v // 2 if divide else v) for v in vals]

    def at(self, x: int, y: int) -> int:
        if 0 <= x < self.coord and 0 <= y < self.coord:
            return self.data[x + y * self.coord]
        return 0


class MainMapScene(Scene):
    def __init__(self):
        super().__init__()
        self.tile_scale = 1
        self.force_tile_scale = 0
        self.tile_w = TILE_W_0
        self.tile_h = TILE_H_0
        self.man_x = 240
        self.man_y = 240
        self.towards = TOWARDS_RIGHT_DOWN
        self.step = 0
        self.debug = True
        self.last_ticks = 0.0
        self.fps = 0.0
        self.earth = None
        self.surface = None
        self.building = None
        self.build_x = None
        self.build_y = None
        self.key_walk_delay = 20.0
        self.last_pressed_ticks = 0.0
        self.tex_tab = []
        self.walking = False
        self.walk_from = (0, 0)
        self.walk_to = (0, 0)
        self.walk_started = 0.0
        self.walk_duration = 66.0
        self.walk_progress = 0.0
        self.man_pic_0 = 2501
        self.man_pic_count = 7
        self.rest_pic_0 = 2529
        self.rest_pic_count = 6
        self.ship_pic_0 = 3715
        self.ship_pic_count = 4
        self.rest_time = 0.0
        self.clouds = None
        self.path: list[tuple[int, int]] = []
        self.slot = -1
        self.save = None
        self._entrance_cell = None
        self.pending_submap_id = -1
        self.pending_submap_x = 0
        self.pending_submap_y = 0
        self.pending_begin_event = -1
        self._pending_key_dir = None
        self.lighting_enabled = False

    def on_entrance(self):
        game = GameUtil.get_instance()
        self.lighting_enabled = game.get_int("game", "experimental_lighting", 0) != 0
        path = GameUtil.PATH() + "resource/"
        self.tile_scale = self.force_tile_scale or max(1, game.get_int("game", "tile_scale", 1))
        self.tile_w = TILE_W_0 * self.tile_scale
        self.tile_h = TILE_H_0 * self.tile_scale
        self.earth = MapLayer(path + "earth.002")
        self.surface = MapLayer(path + "surface.002")
        self.building = MapLayer(path + "building.002")
        self.build_x = MapLayer(path + "buildx.002", divide=False)
        self.build_y = MapLayer(path + "buildy.002", divide=False)
        self.tex_tab = [None] * 4096
        w = game.get_int("game", "render_width", 1280)
        h = game.get_int("game", "render_height", 720)
        self.setup_world(max(1, w), max(1, h))
        mode = game.get_int("game", "smooth_walking", 2)
        self.walk_duration = [0.0, 33.0, 66.0, 150.0][mode if 0 <= mode < 4 else 2]
        self.last_ticks = Engine.get_ticks()
        if self.slot >= 0 and self.save is None:
            self.load_save(self.slot)
        from .daynight import CloudGroup

        tm = TextureManager.get_instance()
        if tm.get_texture_group_count("cloud") > 0:
            self.clouds = CloudGroup(100, MAINMAP_COORD_COUNT * self.tile_w * 2,
                                     MAINMAP_COORD_COUNT * self.tile_h * 2)
        else:
            self.clouds = None
        from .story import StoryManager

        StoryManager.instance().init(self.save, self)

    def load_save(self, slot: int) -> bool:
        from .save import Save

        save = Save(GameUtil.PATH())
        if not save.load(slot):
            return False
        self.save = save
        self.slot = slot
        self.man_x = save.base.MainMapX
        self.man_y = save.base.MainMapY
        self.towards = save.base.FaceTowards
        if save.base.InSubMap >= 0:
            self.pending_submap_id = int(save.base.InSubMap)
            self.pending_submap_x = int(save.base.SubMapX)
            self.pending_submap_y = int(save.base.SubMapY)
        else:
            self.pending_submap_id = -1
        self._entrance_cell = None
        from .story import StoryManager

        StoryManager.instance().init(save, self)
        return True

    def _submap_index_by_id(self, submap_id: int):
        if self.save is None:
            return None
        for i in range(len(self.save.submaps)):
            info = self.save.submap_info(i)
            if int(info.get("ID", -1) or 0) == int(submap_id):
                return i
        return None

    def _sync_from_save(self):
        if self.save is None:
            return
        self.man_x = int(self.save.base.MainMapX)
        self.man_y = int(self.save.base.MainMapY)
        self.towards = int(self.save.base.FaceTowards)
        self.path = []
        self.walking = False
        self.walk_progress = 0.0
        self.step = 0
        self._entrance_cell = None

    def _consume_pending_submap(self) -> bool:
        if self.save is None or self.pending_submap_id < 0:
            return False
        submap_id = int(self.pending_submap_id)
        map_x, map_y = self.pending_submap_x, self.pending_submap_y
        self.pending_submap_id = -1
        index = self._submap_index_by_id(submap_id)
        if index is None:
            return False
        from .subscene import SubScene

        sub = SubScene(self.save, index)
        if map_x >= 0 and map_y >= 0:
            sub.man_x, sub.man_y = map_x, map_y
        sub.towards = self.towards
        sub.force_begin_event = int(getattr(self, "pending_begin_event", -1))
        self.pending_begin_event = -1
        result = sub.run()
        self.towards = sub.towards
        if result == SubScene.RESULT_LOADED_MAIN:
            self._sync_from_save()
        else:
            self.save.base.InSubMap = -1
            self.man_x = int(self.save.base.MainMapX)
            self.man_y = int(self.save.base.MainMapY)
            self.towards = sub.towards
            self.path = []
            self._entrance_cell = None
        return True

    def _after_subscene(self, sub, fallback):
        if sub is not None and getattr(sub, "result_", None) == sub.RESULT_LOADED_MAIN:
            self._sync_from_save()
        else:
            self.man_x, self.man_y = fallback
            if sub is not None:
                self.towards = sub.towards
            self._entrance_cell = fallback
        self.path = []

    def is_water(self, x: int, y: int) -> bool:
        if self.earth is None:
            return False
        return is_water(self.earth.at(x, y))

    @staticmethod
    def is_out_line(x: int, y: int) -> bool:
        return x < 0 or x >= MAINMAP_COORD_COUNT or y < 0 or y >= MAINMAP_COORD_COUNT

    def is_building(self, x: int, y: int) -> bool:
        if self.is_out_line(x, y):
            return False
        bx = self.build_x.at(x, y) if self.build_x is not None else 0
        by = self.build_y.at(x, y) if self.build_y is not None else 0
        if self.is_out_line(bx, by):
            return False
        return self.building.at(bx, by) > 0

    def can_walk(self, x: int, y: int) -> bool:
        return not (self.is_out_line(x, y) or self.is_building(x, y))

    def _walk_offset(self):
        if not self.walking:
            return 0, 0
        dx = self.walk_to[0] - self.walk_from[0]
        dy = self.walk_to[1] - self.walk_from[1]
        p = self.walk_progress
        return (-int(round((dx - dy) * self.tile_w * p)),
                -int(round((dx + dy) * self.tile_h * p)))

    def _held_dir(self):
        direction = walk_direction_from_pressed(pygame.key.get_pressed())
        if direction is None and self._pending_key_dir is not None:
            direction = self._pending_key_dir
        self._pending_key_dir = None
        return direction

    def find_path(self, tx: int, ty: int) -> list[tuple[int, int]]:
        if not self.can_walk(tx, ty):
            return []
        start = (self.man_x, self.man_y)
        goal = (tx, ty)
        if start == goal:
            return []
        open_heap = [(abs(tx - start[0]) + abs(ty - start[1]), 0, start)]
        best = {start: 0}
        came = {}
        closed = set()
        steps = 0
        while open_heap:
            _, g, cur = heapq.heappop(open_heap)
            if cur in closed:
                continue
            if cur == goal:
                path = []
                node = cur
                while node != start:
                    path.append(node)
                    node = came[node]
                path.reverse()
                return path
            closed.add(cur)
            steps += 1
            if steps > 20000:
                break
            cx, cy = cur
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (cx + dx, cy + dy)
                if nxt in closed or not self.can_walk(*nxt):
                    continue
                ng = g + 1
                if ng < best.get(nxt, 1 << 30):
                    best[nxt] = ng
                    came[nxt] = cur
                    f = ng + abs(tx - nxt[0]) + abs(ty - nxt[1])
                    heapq.heappush(open_heap, (f, ng, nxt))
        return []

    def _start_walk(self, direction) -> bool:
        dx, dy, towards = direction
        nx, ny = self.man_x + dx, self.man_y + dy
        self.towards = towards
        if not self.can_walk(nx, ny):
            return False
        if self.walk_duration <= 0:
            self.man_x, self.man_y = nx, ny
            self.step = self.step % 6 + 1
            self._check_entrance()
            return True
        try:
            from ..core.trace import record

            record("mainmap.walk", fx=self.man_x, fy=self.man_y, tx=nx, ty=ny,
                   towards=towards)
        except Exception:
            pass
        self.walk_from = (self.man_x, self.man_y)
        self.walk_to = (nx, ny)
        self.walk_started = Engine.get_ticks()
        self.walk_progress = 0.0
        self.walking = True
        self.rest_time = 0.0
        return True

    def _can_enter(self, info: dict) -> bool:
        condition = int(info.get("EntranceCondition", 0) or 0)
        if condition == 0:
            return True
        if condition == 2:
            for rid in self.save.base.Team:
                rid = int(rid)
                if rid < 0:
                    continue
                role = self.save.role_by_id.get(rid)
                if role is not None and int(role.get("Speed", 0) or 0) >= 70:
                    return True
            return False
        return False

    def _entrance_index_at(self, x: int, y: int):
        for i in range(len(self.save.submaps)):
            info = self.save.submap_info(i)
            x1 = int(info.get("MainEntranceX1", -1))
            y1 = int(info.get("MainEntranceY1", -1))
            x2 = int(info.get("MainEntranceX2", -1))
            y2 = int(info.get("MainEntranceY2", -1))
            if (x == x1 and y == y1) or (x == x2 and y == y2):
                return i
        return None

    def _check_entrance(self, x: int | None = None, y: int | None = None,
                        only_check: bool = False) -> bool:
        if self.save is None:
            return False
        if x is None:
            x = self.man_x
        if y is None:
            y = self.man_y
        if not only_check and self._entrance_cell == (x, y):
            return False
        if not only_check:
            self._entrance_cell = None
        for i in range(len(self.save.submaps)):
            info = self.save.submap_info(i)
            x1 = int(info.get("MainEntranceX1", -1))
            y1 = int(info.get("MainEntranceY1", -1))
            x2 = int(info.get("MainEntranceX2", -1))
            y2 = int(info.get("MainEntranceY2", -1))
            if not ((x == x1 and y == y1) or (x == x2 and y == y2)):
                continue
            can_enter = self._can_enter(info)
            if only_check:
                return True
            if not can_enter:
                continue
            self.walking = False
            self.walk_progress = 0.0
            self.step = 0
            self.save_game(11, set_slot=False)
            from .subscene import SubScene

            ret = (x, y)
            sub = SubScene(self.save, i)
            sub.man_x = int(info.get("EntranceX", 32) or 32)
            sub.man_y = int(info.get("EntranceY", 32) or 32)
            try:
                from ..core.trace import record

                record("mainmap.enter_submap", submap_id=int(info.get("ID", -1)),
                       index=i, x=int(sub.man_x), y=int(sub.man_y))
            except Exception:
                pass
            sub.run()
            self._after_subscene(sub, ret)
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
        from .story import StoryManager

        StoryManager.instance().on_main_cell(self)
        self._check_entrance()
        return True

    def update_frame(self):
        if self.pending_submap_id >= 0:
            self._consume_pending_submap()
        eng = Engine.get_instance()
        now = eng.get_ticks()
        raw_dt = now - self.last_ticks
        dt = min(100.0, raw_dt)
        # C++ starts the next step only after walking or key_walk_delay (20ms).
        self.last_ticks = now
        self.fps = 1000.0 / raw_dt if raw_dt > 0 else 0.0
        from .daynight import DayNightSystem

        dn = DayNightSystem.get_instance()
        dn.back_run()
        if self.clouds is not None:
            self.clouds.flow()
        if not self.walking:
            direction = self._held_dir()
            if direction:
                self.path = []
                if now - self.last_pressed_ticks > self.key_walk_delay:
                    self.last_pressed_ticks = now
                    if not self._start_walk(direction):
                        self.step = 0
            elif self.path:
                nx, ny = self.path[0]
                dx, dy = nx - self.man_x, ny - self.man_y
                if abs(dx) + abs(dy) != 1:
                    self.path = []
                    self.step = 0
                else:
                    if dx == 1:
                        towards = TOWARDS_RIGHT_DOWN
                    elif dx == -1:
                        towards = TOWARDS_LEFT_UP
                    elif dy == 1:
                        towards = TOWARDS_LEFT_DOWN
                    else:
                        towards = TOWARDS_RIGHT_UP
                    if self._start_walk((dx, dy, towards)):
                        self.path.pop(0)
                    else:
                        self.path = []
            else:
                self.step = 0
                self.rest_time += dt
        else:
            self.rest_time = 0.0

    def _draw_prebaked(self, eng, cx, cy, off_x, off_y):
        tm = TextureManager.get_instance()
        earth_size = self.tile_w * MAINMAP_COORD_COUNT * 2
        px0 = (self.man_y - self.man_x) * self.tile_w + cx + off_x
        py0 = (-self.man_x - self.man_y) * self.tile_h + cy + off_y
        earth_x = px0 - earth_size // 2
        earth_y = py0 - self.tile_h * 2 + 1
        step = earth_size // 8
        for i in range(8):
            for j in range(8):
                x = i * step + earth_x
                y = j * step // 2 + earth_y
                if x > self.world_w or y > self.world_h or x + step < 0 or y + step // 2 < 0:
                    continue
                tm.render_texture("mmap-earth", i + j * 8, x, y)

    def _tex(self, value: int):
        ent = self.tex_tab[value] if value < len(self.tex_tab) else None
        if ent is None:
            tex = TextureManager.get_instance().get_texture("mmap", value)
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
        has_earth = TextureManager.get_instance().get_texture_group_count("mmap-earth") > 0
        if has_earth:
            self._draw_prebaked(eng, cx, cy, off_x, off_y)
        target = eng.target if eng.target is not None else eng.window
        items = []
        append = items.append
        buildings = []
        bappend = buildings.append
        earth = self.earth.data
        surface = self.surface.data
        building = self.building.data
        coord = MAINMAP_COORD_COUNT
        tex = self._tex

        for s in range(-vs, vs + 18):
            half = int(s / 2)
            for i in range(-vw, vw + 1):
                ix = self.man_x + i + half
                iy = self.man_y - i + (s - half)
                if ix < 0 or ix >= coord or iy < 0 or iy >= coord:
                    continue
                px = (ix - self.man_x - (iy - self.man_y)) * tw + cx + off_x
                py = (ix - self.man_x + iy - self.man_y) * th + cy + off_y
                if px < -tw * 3 or py < -th * 6 or px > self.world_w + tw * 2 or py > self.world_h + th * 6:
                    continue
                idx = ix + iy * coord
                if not has_earth:
                    v = earth[idx]
                    if v > 0:
                        ent = tex(v)
                        if ent and ent[0] is not None:
                            append((ent[0], (px - ent[1], py - ent[2])))
                    v = surface[idx]
                    if v > 0:
                        ent = tex(v)
                        if ent and ent[0] is not None:
                            append((ent[0], (px - ent[1], py - ent[2])))
                v = building[idx]
                if v > 0:
                    ent = tex(v)
                    if ent and ent[0] is not None:
                        w = ent[0].get_width()
                        h = ent[0].get_height()
                        dy = ent[2]
                        c = ((ix + iy) - (w + tw * 2 - 1) // (tw * 2)
                             - (dy - h + 1) // (th // 2)) * 1024 + ix
                        bappend((c, ent, px, py))

        if items:
            target.blits(items, doreturn=False)
            eng.render_times += len(items)
        buildings.sort(key=lambda b: b[0])
        white4 = [(255, 255, 255, 255)] * 4
        map_brightness = [1.0, 0.0, 0.0, 0.0]
        lighting_on = bool(getattr(self, "lighting_enabled", False))
        for _, ent, px, py in buildings:
            surf = ent[0]
            if lighting_on:
                eng.render_texture_light(surf, None,
                                         (int(px - ent[1]), int(py - ent[2]),
                                          surf.get_width(), surf.get_height()),
                                         white4, map_brightness)
            else:
                target.blit(surf, (int(px - ent[1]), int(py - ent[2])))
                eng.render_times += 1

        if self.is_water(self.man_x, self.man_y):
            man_pic = (self.ship_pic_0 + self.towards * self.ship_pic_count
                       + (self.step % self.ship_pic_count))
        elif self.walking:
            man_pic = self.man_pic_0 + self.towards * self.man_pic_count + self.step
        elif self.rest_time >= 200.0:
            rest_frame = int((self.rest_time - 200.0) // 15) % self.rest_pic_count
            man_pic = self.rest_pic_0 + self.towards * self.rest_pic_count + rest_frame
        else:
            man_pic = self.man_pic_0 + self.towards * self.man_pic_count
        man = self._tex(man_pic)
        if man and man[0] is not None:
            surf = man[0]
            if lighting_on:
                eng.render_texture_light(surf, None,
                                         (int(cx - man[1]), int(cy - man[2]),
                                          surf.get_width(), surf.get_height()),
                                         white4, map_brightness)
            else:
                target.blit(surf, (int(cx - man[1]), int(cy - man[2])))
                eng.render_times += 1
        if lighting_on:
            from .daynight import DayNightSystem, apply_lantern_scene

            lighting = DayNightSystem.get_instance().get_lighting()
            apply_lantern_scene(target, lighting["ambient"],
                                (cx, cy - th * 3), self.tile_w * 8, self.tile_w)
        if self.clouds is not None:
            self.clouds.draw(target, self.man_x, self.man_y, tw, th, cx, cy,
                             TextureManager.get_instance())
        self.end_world()

        if self.debug:
            Font.get_instance().draw(
                f"FPS {self.fps:5.1f}  map {self.man_x},{self.man_y}  tile {tw}x{th}"
                f"  walk {int(self.walk_progress * 100):3d}%  buildings {len(buildings)}",
                18, self.world_w - 520, self.world_h - 26, (200, 255, 200, 255))

    def open_ui(self):
        if self.save is None:
            return
        if self.walking:
            self.man_x, self.man_y = self.walk_from
            self.walking = False
            self.walk_progress = 0.0
            self.step = 0
        from .ui import UIOverlay

        old_debug = self.debug
        self.debug = False
        overlay = UIOverlay(self.save, self.slot)
        result = overlay.run()
        self.debug = old_debug
        if 100 <= result < 200:
            self.save_game(result - 100)
        elif 0 <= result < 100:
            if self.load_save(result) and self.pending_submap_id >= 0:
                self._consume_pending_submap()

    def open_shop(self, shop_id: int = 0):
        if self.save is None:
            return
        from .ui import UIOverlay

        overlay = UIOverlay(self.save, self.slot, shop_index=int(shop_id))
        result = overlay.run()
        if 100 <= result < 200:
            self.save_game(result - 100)

    def save_game(self, slot: int, set_slot: bool = True):
        if self.save is None:
            return
        self.save.base.MainMapX = self.man_x
        self.save.base.MainMapY = self.man_y
        self.save.base.InSubMap = -1
        self.save.base.SubMapX = 0
        self.save.base.SubMapY = 0
        self.save.base.FaceTowards = self.towards
        self.save.save_all(slot)
        if set_slot:
            self.slot = slot
            self.save.slot = slot

    def deal_event(self, e):
        if e.type == events.EVENT_KEY_DOWN:
            d = walk_direction_from_event_key(e.key)
            if d is not None:
                self._pending_key_dir = d
        if e.type == events.EVENT_KEY_DOWN and e.key == pygame.K_F12:
            self.set_exit(True)
            Engine.get_instance().stop = True
        if e.type == events.EVENT_KEY_DOWN and e.key == events.K_ESCAPE:
            self.open_ui()
        if e.type == events.EVENT_KEY_DOWN and e.key == pygame.K_F1:
            self.debug = not self.debug
        if e.type == events.EVENT_KEY_DOWN and e.key in (events.K_RETURN, events.K_SPACE) \
                and not self.walking:
            from .story import StoryManager

            StoryManager.instance().on_main_interact(self)
        if e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT:
            eng = Engine.get_instance()
            inside, ux, uy = eng.window_to_ui_space(e.x, e.y, False)
            if not inside:
                return
            wx = ux * self.world_w / eng.ui_w
            wy = uy * self.world_h / eng.ui_h
            cx = self.world_w // 2
            cy = self.world_h // 2
            off_x, off_y = self._walk_offset()
            ax = (wx - cx - off_x) / self.tile_w
            ay = (wy - cy - off_y) / self.tile_h
            a = (ax + ay) / 2
            b = (ay - ax) / 2
            tx = int(round(self.man_x + a))
            ty = int(round(self.man_y + b))
            if self.is_building(tx, ty):
                bx = self.build_x.at(tx, ty)
                by = self.build_y.at(tx, ty)
                found = None
                for ix in range(bx + 1, bx - 9, -1):
                    if found:
                        break
                    for iy in range(by + 1, by - 9, -1):
                        if self.is_out_line(ix, iy):
                            continue
                        if self.build_x.at(ix, iy) == bx and self.build_y.at(ix, iy) == by \
                                and self._check_entrance(ix, iy, only_check=True):
                            found = (ix, iy)
                            break
                if found:
                    tx, ty = found
            if self.can_walk(tx, ty):
                self.path = self.find_path(tx, ty)
            else:
                self.path = []
