"""Ported from src/SubScene.cpp (6 layers, walking, NPCs, exits)."""
from __future__ import annotations

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import TextureManager
from ..framework.scene import Scene
from .mainmap import KEY_TO_DIR, TILE_H_0, TILE_W_0, TOWARDS_LEFT_DOWN, \
    TOWARDS_LEFT_UP, TOWARDS_RIGHT_DOWN, TOWARDS_RIGHT_UP, \
    walk_direction_from_event_key, walk_direction_from_pressed
from .npc import NpcInteraction, NpcRenderer, NpcStore

SUBMAP_COORD = 64


def _opt_int(value, default: int = -1) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class SubScene(Scene):
    RESULT_LOADED_MAIN = 2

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
        self.key_walk_delay = 20.0
        self.last_pressed_ticks = 0.0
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
        self.npc_tex_cache: dict[tuple, tuple] = {}
        self.npcs = NpcStore(save, submap_index)
        self.npc_renderer = NpcRenderer(self.npcs)
        self.npc_interaction = NpcInteraction(self.npcs, self._dispatch_npc_event)
        self.npc_anim_timer = 0.0
        self.force_man_pic = -1
        self.dark_scene = False
        self.force_begin_event = -1
        self.path: list[tuple[int, int]] = []
        self.pending_face_cell = None
        self._wall_light_cache: dict[tuple, tuple] = {}
        self._wall_dir_cache: dict[tuple, bool] = {}
        self._pending_key_dir = None
        self.lighting_enabled = False

    def on_entrance(self):
        game = GameUtil.get_instance()
        self.lighting_enabled = game.get_int("game", "experimental_lighting", 0) != 0
        self.tile_scale = max(1, game.get_int("game", "tile_scale", 1))
        self.tile_w = TILE_W_0 * self.tile_scale
        self.tile_h = TILE_H_0 * self.tile_scale
        w = game.get_int("game", "render_width", 1280)
        h = game.get_int("game", "render_height", 720)
        mode = game.get_int("game", "smooth_walking", 2)
        self.walk_duration = [0.0, 33.0, 66.0, 150.0][mode if 0 <= mode < 4 else 2]
        self.setup_world(max(1, w), max(1, h))
        self.last_ticks = Engine.get_ticks()
        self.npcs.init_animations()
        self.npc_anim_timer = 0.0
        from .story import StoryManager

        StoryManager.instance().on_submap_enter(self)
        if int(self.force_begin_event) >= 0:
            StoryManager.instance().on_submap_event(
                self, "event", int(self.force_begin_event), -1, -1, -1)
            self.force_begin_event = -1

    def _event_at(self, x: int, y: int):
        if not (0 <= x < SUBMAP_COORD and 0 <= y < SUBMAP_COORD):
            return None
        idx = int(self.layers[3][x + y * SUBMAP_COORD])
        if idx < 0:
            return None
        getter = getattr(self.save, "submap_event", None)
        if not callable(getter):
            return None
        return getter(self.submap_index, idx)

    @staticmethod
    def is_out_line(x: int, y: int) -> bool:
        return not (0 <= x < SUBMAP_COORD and 0 <= y < SUBMAP_COORD)

    def is_water(self, x: int, y: int) -> bool:
        if self.is_out_line(x, y):
            return False
        num = int(self.layers[0][x + y * SUBMAP_COORD]) // 2
        return ((179 <= num <= 181) or num == 261 or num == 511
                or (662 <= num <= 665) or num == 674)

    def is_building(self, x: int, y: int) -> bool:
        if self.is_out_line(x, y):
            return False
        v = int(self.layers[1][x + y * SUBMAP_COORD])
        return 0 < v < 9999

    def is_fall(self, x: int, y: int) -> bool:
        return False

    def is_cannot_pass_event(self, x: int, y: int) -> bool:
        if self.npcs.is_blocked_at(x, y):
            return True
        event = self._event_at(x, y)
        return bool(event is not None and (int(event[0]) != 0 or self.is_building(x, y)))

    def is_can_pass_event1(self, x: int, y: int) -> bool:
        event = self._event_at(x, y)
        return bool(event is not None and int(event[0]) == 0 and int(event[2]) > 0)

    def can_walk(self, x: int, y: int) -> bool:
        if self.is_out_line(x, y):
            return False
        return not (self.is_building(x, y) or self.is_water(x, y)
                    or self.is_cannot_pass_event(x, y) or self.is_fall(x, y))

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
            self._arrive()
            return True
        try:
            from ..core.trace import record

            record("subscene.walk", map_id=int(self.info.get("ID", -1)),
                   fx=self.man_x, fy=self.man_y, tx=nx, ty=ny,
                   towards=towards)
        except Exception:
            pass
        self.walk_from = (self.man_x, self.man_y)
        self.walk_to = (nx, ny)
        self.walk_started = Engine.get_ticks()
        self.walk_progress = 0.0
        self.walking = True
        return True

    def _check_exit(self) -> bool:
        for i in range(3):
            ex = _opt_int(self.info.get(f"ExitX{i + 1}", -1))
            ey = _opt_int(self.info.get(f"ExitY{i + 1}", -1))
            if ex == self.man_x and ey == self.man_y:
                self.exit_with_result(0)
                return True
        return False

    def _submap_index_by_id(self, submap_id: int):
        for i, row in enumerate(self.save.submaps):
            vals = list(row.values())
            if vals and int(vals[0]) == int(submap_id):
                return i
        return None

    def _set_submap(self, index: int, x: int | None = None, y: int | None = None) -> None:
        self.submap_index = index
        self.info = self.save.submap_info(index)
        self.layers = self.save.submap_layers[index]
        if x is None:
            x = _opt_int(self.info.get("EntranceX", 32), 32)
        if y is None:
            y = _opt_int(self.info.get("EntranceY", 32), 32)
        self.man_x, self.man_y = int(x), int(y)
        self.walking = False
        self.walk_progress = 0.0
        self.step = 0
        self.tex_tab = [None] * 4096
        self.npc_tex_cache = {}
        self.npcs = NpcStore(self.save, index)
        self.npc_renderer = NpcRenderer(self.npcs)
        self.npc_interaction = NpcInteraction(self.npcs, self._dispatch_npc_event)
        self.npcs.init_animations()
        from .story import StoryManager

        StoryManager.instance().on_submap_enter(self)

    def _load_slot(self, slot: int) -> bool:
        if not self.save.load(slot):
            return False
        base = self.save.base
        if int(base.InSubMap) >= 0:
            index = self._submap_index_by_id(int(base.InSubMap))
            if index is None:
                self.exit_with_result(self.RESULT_LOADED_MAIN)
                return True
            self._set_submap(index, int(base.SubMapX), int(base.SubMapY))
            self.towards = int(base.FaceTowards)
            return True
        self.exit_with_result(self.RESULT_LOADED_MAIN)
        return True

    def _jump_submap(self) -> bool:
        jump_id = _opt_int(self.info.get("JumpSubMap", -1))
        if jump_id < 0:
            return False
        if self.man_x != _opt_int(self.info.get("JumpX", -1)) \
                or self.man_y != _opt_int(self.info.get("JumpY", -1)):
            return False
        index = self._submap_index_by_id(jump_id)
        if index is None:
            return False
        new_info = self.save.submap_info(index)
        if int(self.info.get("MainEntranceX1", 0) or 0) != 0:
            x = _opt_int(new_info.get("EntranceX", 32), 32)
            y = _opt_int(new_info.get("EntranceY", 32), 32)
        else:
            x = _opt_int(new_info.get("JumpReturnX", 32), 32)
            y = _opt_int(new_info.get("JumpReturnY", 32), 32)
        self._set_submap(index, x, y)
        return True

    def _arrive(self) -> bool:
        self.npc_interaction.check_pass(self.man_x, self.man_y)
        if self._check_exit():
            return True
        return self._jump_submap()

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
        self._arrive()
        return True

    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        raw_dt = now - self.last_ticks
        dt = min(100.0, raw_dt)
        self.last_ticks = now
        self.fps = 1000.0 / raw_dt if raw_dt > 0 else 0.0
        from .daynight import DayNightSystem

        DayNightSystem.get_instance().back_run()
        self.npc_anim_timer += dt
        while self.npc_anim_timer >= 200.0:
            self.npc_anim_timer -= 200.0
            self.npcs.update_animations()
        if self.walking:
            return
        if not self.path and self.pending_face_cell is not None:
            self._finish_mouse_target()
            if self.exit_:
                return
        direction = walk_direction_from_pressed(pygame.key.get_pressed())
        if direction is None and self._pending_key_dir is not None:
            direction = self._pending_key_dir
        self._pending_key_dir = None
        if direction is not None:
            self.path = []
            self.pending_face_cell = None
            if now - self.last_pressed_ticks > self.key_walk_delay:
                self.last_pressed_ticks = now
                self._start_walk(*direction)
        elif self.path:
            nx, ny = self.path[0]
            dx, dy = nx - self.man_x, ny - self.man_y
            if abs(dx) + abs(dy) != 1:
                self.path = []
                self.step = 0
            else:
                if dx == 1:
                    tw = TOWARDS_RIGHT_DOWN
                elif dx == -1:
                    tw = TOWARDS_LEFT_UP
                elif dy == 1:
                    tw = TOWARDS_LEFT_DOWN
                else:
                    tw = TOWARDS_RIGHT_UP
                if self._start_walk(dx, dy, tw):
                    self.path.pop(0)
                else:
                    self.path = []
                    self.pending_face_cell = None
        else:
            self.step = 0

    def find_path(self, tx: int, ty: int) -> list[tuple[int, int]]:
        import heapq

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
                    heapq.heappush(open_heap,
                                   (ng + abs(tx - nxt[0]) + abs(ty - nxt[1]), ng, nxt))
        return []

    def _face_towards_cell(self, tx: int, ty: int) -> int:
        dx, dy = tx - self.man_x, ty - self.man_y
        if dx == 1:
            return TOWARDS_RIGHT_DOWN
        if dx == -1:
            return TOWARDS_LEFT_UP
        if dy == 1:
            return TOWARDS_LEFT_DOWN
        return TOWARDS_RIGHT_UP

    def _finish_mouse_target(self):
        target = self.pending_face_cell
        if target is None:
            return
        self.pending_face_cell = None
        tx, ty = target
        if abs(tx - self.man_x) + abs(ty - self.man_y) == 1:
            self.towards = self._face_towards_cell(tx, ty)
            self.npc_interaction.check_enter(self.man_x, self.man_y, self.towards)

    def _mouse_click(self, e):
        eng = Engine.get_instance()
        inside, ux, uy = eng.window_to_ui_space(e.x, e.y, False)
        if not inside:
            return
        wx = ux * self.world_w / eng.ui_w
        wy = uy * self.world_h / eng.ui_h
        cx, cy = self.world_w // 2, self.world_h // 2
        off_x, off_y = self._walk_offset()
        ax = (wx - cx - off_x) / self.tile_w
        ay = (wy - cy - off_y) / self.tile_h
        a = (ax + ay) / 2
        b = (ay - ax) / 2
        tx = int(round(self.man_x + a))
        ty = int(round(self.man_y + b))
        self.path = []
        self.pending_face_cell = None
        if self.is_out_line(tx, ty):
            return
        event = self._event_at(tx, ty)
        has_event = event is not None or self.npcs.npc_at_cell(tx, ty) is not None
        target = (tx, ty)
        if not self.can_walk(tx, ty) or has_event:
            candidates = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = tx + dx, ty + dy
                if self.can_walk(nx, ny):
                    candidates.append((abs(nx - self.man_x) + abs(ny - self.man_y), nx, ny))
            if not candidates:
                return
            _, nx, ny = min(candidates)
            target = (nx, ny)
            self.pending_face_cell = (tx, ty)
        self.path = self.find_path(target[0], target[1])
        if not self.path:
            self._finish_mouse_target()

    def _dispatch_npc_event(self, kind: str, event_id: int, npc,
                            item_id: int = -1) -> bool:
        from .story import StoryManager

        return StoryManager.instance().on_submap_event(
            self, kind, event_id, npc.slot, npc.x, npc.y, item_id)

    def use_item_on_facing(self, item_id: int) -> bool:
        return self.npc_interaction.check_item(
            self.man_x, self.man_y, self.towards, item_id)

    def _tex(self, value: int):
        if 0 <= value < len(self.tex_tab):
            ent = self.tex_tab[value]
        else:
            ent = None
        if ent is None:
            tex = TextureManager.get_instance().get_texture("smap", value)
            if tex is None:
                if 0 <= value < len(self.tex_tab):
                    self.tex_tab[value] = (None, 0, 0)
                return None
            tex.load()
            if tex.tex[0] is None:
                if 0 <= value < len(self.tex_tab):
                    self.tex_tab[value] = (None, 0, 0)
                return None
            ent = (tex.tex[0].surf, int(tex.logical_dx), int(tex.logical_dy))
            if 0 <= value < len(self.tex_tab):
                self.tex_tab[value] = ent
        return ent

    def _tex_group(self, group: str, value: int):
        if group == "smap":
            return self._tex(value)
        key = (group, value)
        ent = self.npc_tex_cache.get(key)
        if ent is not None:
            return ent
        tex = TextureManager.get_instance().get_texture(group, value)
        if tex is None:
            self.npc_tex_cache[key] = (None, 0, 0)
            return None
        tex.load()
        if tex.tex[0] is None:
            self.npc_tex_cache[key] = (None, 0, 0)
            return None
        ent = (tex.tex[0].surf, int(tex.logical_dx), int(tex.logical_dy))
        self.npc_tex_cache[key] = ent
        return ent

    def _building_height(self, x: int, y: int) -> int:
        if not (0 <= x < SUBMAP_COORD and 0 <= y < SUBMAP_COORD):
            return 0
        if self.layers is None or len(self.layers) <= 4:
            return 0
        return int(self.layers[4][x + y * SUBMAP_COORD])

    def _wall_at(self, x: int, y: int) -> bool:
        from .mainmap import is_wall_tile

        if self.is_out_line(x, y):
            return False
        v = int(self.layers[1][x + y * SUBMAP_COORD]) // 2
        return is_wall_tile(v)

    def wall_lantern_colors(self, surf, dx: float, dy: float, x: int, y: int,
                            position, lamp, along_x: bool, ambient,
                            man_x: float, man_y: float):
        """Port of Scene::wallLanternColors (4 corner vertex colors, TL/TR/BR/BL)."""
        import math

        def lround(value):
            return int(math.floor(float(value) + 0.5))

        left = float(position[0] - dx)
        top = float(position[1] - dy)
        w = float(surf.get_width())
        h = float(surf.get_height())
        corners = ((left, top), (left + w, top),
                   (left + w, top + h), (left, top + h))
        tw = float(self.tile_w)
        colors = []
        for cx, cy in corners:
            along = (cx - position[0]) / tw
            ddx = float(man_x) - x
            ddy = float(man_y) - y
            if along_x:
                ddx -= along
            else:
                ddy += along
            distance = math.hypot(ddx, ddy)
            facing = 0.0
            if distance > 0:
                facing = max(0.0, min(1.0, (ddy if along_x else ddx) / distance))
            t = 1.0 - math.hypot(cx - lamp[0], cy - lamp[1]) / (tw * 8.0)
            t = max(0.0, min(1.0, t))
            light = t * t * (3.0 - 2.0 * t)

            def channel(base, warm):
                added = (max(int(base), warm) - int(base)) * light
                total = int(base) + added
                if total == 0:
                    return 255
                val = lround(255.0 * (int(base) + added * facing) / total)
                return max(0, min(255, val))

            colors.append((channel(ambient[0], 255), channel(ambient[1], 239),
                           channel(ambient[2], 208), 255))
        return colors

    def _draw_debug_text(self, eng):
        if not self.debug:
            return
        sx = eng.ui_w / max(1, self.world_w)
        sy = eng.ui_h / max(1, self.world_h)
        Font.get_instance().draw(
            f"SubMap {self.info.get('ID')} {self.info.get('Name')}  "
            f"pos {self.man_x},{self.man_y}  FPS {self.fps:5.1f}",
            max(8, int(round(18 * sx))),
            int(round((self.world_w - 520) * sx)),
            int(round((self.world_h - 26) * sy)),
            (220, 220, 255, 255))

    def draw(self):
        eng = Engine.get_instance()
        from .daynight import DayNightSystem, apply_lantern_scene

        cx = self.world_w // 2
        cy = self.world_h // 2
        tw, th = self.tile_w, self.tile_h
        rate = self.tile_scale
        lighting_on = bool(getattr(self, "lighting_enabled", False))
        progress = self.walk_progress if self.walking else 0.0
        visual_x = self.man_x + ((self.walk_to[0] - self.man_x) * progress
                                 if self.walking else 0.0)
        visual_y = self.man_y + ((self.walk_to[1] - self.man_y) * progress
                                 if self.walking else 0.0)
        man_height = self._building_height(self.man_x, self.man_y)
        if self.walking:
            man_height += (self._building_height(*self.walk_to) - man_height) * progress
        if lighting_on:
            lighting = DayNightSystem.get_instance().get_lighting()
            ambient = tuple(lighting["ambient"])[:3]
            lamp = (cx, cy - int(round(man_height * rate)) - th * 3)
        else:
            ambient = (255, 255, 255)
            lamp = (cx, cy - th * 3)
        cache_key = (self.submap_index, self.man_x, self.man_y, self.towards,
                     self.step, self.force_man_pic, self.walking,
                     self.walk_from, self.walk_to, round(self.walk_progress, 5),
                     ambient, lamp, self.npcs.revision, self.tile_scale,
                     self.world_w, self.world_h, lighting_on)
        if cache_key == getattr(self, "_draw_cache_key", None):
            if self.stretch_world:
                eng.render_texture_to_main(self.world_name, eng.ui_w, eng.ui_h)
            else:
                eng.render_texture_to_main(self.world_name)
            self._draw_debug_text(eng)
            return
        self._draw_cache_key = cache_key
        from .mainmap import is_wall_tile

        self.begin_world()
        eng.fill_color((0, 0, 0, 255), 0, 0, -1, -1)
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
        event_layer = self.layers[3]
        height_layer = self.layers[5] if len(self.layers) > 5 else None
        wall_light_cache = self._wall_light_cache
        wall_dir_cache = self._wall_dir_cache
        white_color = (255, 255, 255, 255)
        light_colors = [white_color] * 4
        brightness = [0.5, 0.0, 0.0, 0.0]

        def add_upper(sortkey, ent, px, py, colors, bri):
            if not ent or ent[0] is None:
                return
            surf = ent[0]
            uappend((sortkey, surf, int(round(px - ent[1])), int(round(py - ent[2])),
                     surf.get_width(), surf.get_height(), colors, bri))

        for s in range(-vs, vs + 18):
            half = int(s / 2)
            for i in range(-vw, vw + 1):
                ix = self.man_x + i + half
                iy = self.man_y - i + (s - half)
                if not (0 <= ix < SUBMAP_COORD and 0 <= iy < SUBMAP_COORD):
                    continue
                px = (ix - self.man_x - (iy - self.man_y)) * tw + cx + off_x
                py = (ix - self.man_x + iy - self.man_y) * th + cy + off_y
                if px < -tw * 3 or py < -th * 6 or py > self.world_w + tw * 2 \
                        or py > self.world_h + th * 6:
                    continue
                idx = ix + iy * SUBMAP_COORD
                h = (int(height_layer[idx]) if height_layer is not None else 0) * rate
                tile_depth = (ix + iy) * 1024 + ix
                v = int(earth[idx]) // 2
                if v > 0:
                    ent = tex(v)
                    if ent and ent[0] is not None:
                        gappend((ent[0], (px - ent[1], py - ent[2])))
                v = int(building[idx]) // 2
                if v > 0:
                    ent = tex(v)
                    if ent and ent[0] is not None:
                        bcolors = light_colors
                        bbri = brightness
                        if lighting_on and is_wall_tile(v):
                            dkey = (self.submap_index, ix, iy, v)
                            x_direction = wall_dir_cache.get(dkey)
                            if x_direction is None:
                                bx = int(self._wall_at(ix - 1, iy)) + int(self._wall_at(ix + 1, iy))
                                by = int(self._wall_at(ix, iy - 1)) + int(self._wall_at(ix, iy + 1))
                                x_direction = bx >= by
                                if bx == by:
                                    x_direction = not ((1410 <= v <= 1436) or (1816 <= v <= 1849))
                                wall_dir_cache[dkey] = x_direction
                            wkey = (ix, iy, v, x_direction, ambient, lamp,
                                    px, py - h, visual_x, visual_y, ent[1], ent[2])
                            bcolors = wall_light_cache.get(wkey)
                            if bcolors is None:
                                bcolors = self.wall_lantern_colors(
                                    ent[0], ent[1], ent[2], ix, iy, (px, py - h),
                                    lamp, x_direction, ambient, visual_x, visual_y)
                                if len(wall_light_cache) > 2048:
                                    wall_light_cache.clear()
                                wall_light_cache[wkey] = bcolors
                            bbri = []
                        add_upper((tile_depth, 0, ix), ent, px, py - h, bcolors, bbri)
                slot = int(event_layer[idx])
                if 0 <= slot < 200:
                    npc = self.npc_renderer.visible_at(ix, iy)
                    if npc is not None:
                        target_info = self.npc_renderer.texture_for(npc)
                        if target_info is not None:
                            ent = self._tex_group(target_info[0], target_info[1])
                            add_upper((tile_depth, 2, ix), ent, px, py - h,
                                      light_colors, brightness)
                v = int(deco[idx]) // 2
                if v > 0:
                    dh = int(self.layers[5][idx])
                    ent = tex(v)
                    add_upper((tile_depth, 3, ix), ent, px, py - dh * rate,
                              light_colors, brightness)
        if ground:
            target.blits(ground, doreturn=False)
            eng.render_times += len(ground)

        if getattr(self, "force_man_pic", -1) != -1:
            man_pic = int(self.force_man_pic)
        else:
            man_pic = self.man_pic_0 + self.towards * self.man_pic_count + self.step
        man = self._tex(man_pic)
        if man and man[0] is not None:
            if self.walking:
                man_depth = (visual_x + visual_y) * 1024 + visual_x
            else:
                man_depth = (self.man_x + self.man_y) * 1024 + self.man_x
            add_upper((man_depth, 1, 0), man, cx, cy - int(round(man_height * rate)),
                      light_colors, brightness)
        upper.sort(key=lambda item: item[0])
        if lighting_on:
            for _, surf, dx, dy, w, h, colors, bri in upper:
                eng.render_texture_light(surf, None, (dx, dy, w, h), colors, bri)
            apply_lantern_scene(target, ambient, lamp, self.tile_w * 8, self.tile_w)
        else:
            for _, surf, dx, dy, _w, _h, _colors, _bri in upper:
                target.blit(surf, (dx, dy))
                eng.render_times += 1
        self.end_world()
        self._draw_debug_text(eng)

    def open_shop(self, shop_id: int = 0):
        if self.save is None:
            return
        from .ui import UIOverlay

        overlay = UIOverlay(self.save, getattr(self.save, "slot", -1),
                            shop_index=int(shop_id))
        result = overlay.run()
        if 100 <= result < 200:
            slot = result - 100
            self.save.base.SubMapX = self.man_x
            self.save.base.SubMapY = self.man_y
            self.save.base.InSubMap = _opt_int(self.info.get("ID", -1))
            self.save.base.FaceTowards = self.towards
            self.save.save_all(slot)
            self.save.slot = slot
        elif 0 <= result < 100:
            self._load_slot(result)

    def open_ui(self):
        if self.save is None:
            return
        self.walking = False
        self.walk_progress = 0.0
        self.step = 0
        from .ui import UIOverlay

        overlay = UIOverlay(self.save, getattr(self.save, "slot", -1))
        result = overlay.run()
        if overlay.used_item_id is not None:
            self.use_item_on_facing(overlay.used_item_id)
            return
        if 100 <= result < 200:
            slot = result - 100
            self.save.base.SubMapX = self.man_x
            self.save.base.SubMapY = self.man_y
            self.save.base.InSubMap = _opt_int(self.info.get("ID", -1))
            self.save.base.FaceTowards = self.towards
            self.save.save_all(slot)
            self.save.slot = slot
        elif 0 <= result < 100:
            self._load_slot(result)

    def deal_event(self, e):
        if ((e.type == events.EVENT_KEY_DOWN and e.key == events.K_ESCAPE)
                or (e.type == events.EVENT_MOUSE_BUTTON_UP
                    and e.button == events.BUTTON_RIGHT)):
            self.open_ui()
        if e.type == events.EVENT_KEY_DOWN:
            d = walk_direction_from_event_key(e.key)
            if d is not None:
                self._pending_key_dir = d
        if e.type == events.EVENT_KEY_DOWN and e.key == pygame.K_F1:
            self.debug = not self.debug
        if (e.type == events.EVENT_KEY_DOWN
                and e.key in (events.K_RETURN, events.K_SPACE)
                and not self.walking):
            if self.npc_interaction.check_enter(self.man_x, self.man_y, self.towards):
                self.step = 0
        if e.type == events.EVENT_MOUSE_BUTTON_UP and e.button == events.BUTTON_LEFT:
            self._mouse_click(e)
