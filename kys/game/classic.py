"""B1+B2: faithful classic battle foundation (grid, attributes, turn order, move range).

Data from real assets/save; movement follows BattleScene::calMoveStep / calSelectLayer(mode 0).
B3 (武學/ranges/damage) and B4 (other commands/AI) are being added on top of this core.
"""
from __future__ import annotations

import os
import random
import re
import struct

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import RenderInfo, TextureManager
from ..framework.scene import Scene

WORLD_W, WORLD_H = 640, 360
TW, TH = 18, 9
COORD = 64
MAP_W, MAP_H = COORD * 2 * TW, COORD * 2 * TH
FRAME_MS = 45.0
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
WATER_LOW = {179, 180, 181, 261, 511, 674}


class Unit:
    def __init__(self, r):
        self.id = int(r.get("ID", 0) or 0)
        self.name = str(r.get("Name", "无名"))
        self.head = int(r.get("HeadID", 0) or 0)
        self.team = int(r.get("Team", 0) or 0)
        self.hp = int(r.get("HP", 50) or 50)
        self.max_hp = max(1, int(r.get("MaxHP", 50) or 50))
        self.mp = int(r.get("MP", 20) or 20)
        self.max_mp = max(1, int(r.get("MaxMP", 20) or 20))
        self.atk = int(r.get("Attack", 20) or 20)
        self.dfs = int(r.get("Defence", 15) or 15)
        self.speed = int(r.get("Speed", 30) or 30)
        self.pp = int(r.get("PhysicalPower", 100) or 100)
        self.max_pp = 100
        self.medicine = int(r.get("Medicine", 0) or 0)
        self.use_poison = int(r.get("UsePoison", 0) or 0)
        self.detox = int(r.get("Detoxification", 0) or 0)
        self.hidden = int(r.get("HiddenWeapon", 0) or 0)
        self.magics = []
        for i in range(10):
            mid = int(r.get(f"MagicID{i}", -1) or -1)
            lv = int(r.get(f"MagicLevel{i}", 0) or 0)
            if mid >= 0 and lv > 0:
                self.magics.append((mid, lv))
        self.cell = (0, 0)
        self.moved = False
        self.acted = False
        self.auto = False
        self.poison = 0
        self.anim_start = -1.0
        self.anim_len = 420.0


class ClassicBattle(Scene):
    def __init__(self, map_id: int = 5):
        super().__init__()
        self.map_id = map_id
        self.save = None
        self.role_pool = []
        self.magic_by_id = {}
        self.earth = [0] * 4096
        self.building = [0] * 4096
        self.map_surf = None
        self.units: list[Unit] = []
        self.unit_at: dict[tuple[int, int], Unit] = {}
        self.order: list[Unit] = []
        self.order_idx = 0
        self.round_no = 0
        self.phase = "idle"
        self.menu_items: list[str] = []
        self.menu_index = 0
        self.cells: list[tuple[int, int]] = []
        self.cell_dist: dict[tuple[int, int], int] = {}
        self.cursor = 0
        self.move_path: list[tuple[int, int]] = []
        self.move_unit: Unit | None = None
        self.move_progress = 0.0
        self.ai_target: Unit | None = None
        self.log: list[str] = []
        self.frame_timer = 0.0
        self.last_ticks = 0.0
        self.auto_all = False
        self.show_status: Unit | None = None
        self.winner = ""
        self.frame_cache: dict[int, list[int]] = {}

    # ---------------- setup ----------------
    def on_entrance(self):
        self.setup_world(WORLD_W, WORLD_H)
        self._load_data()
        self._bake_map()
        self._reset()
        self.last_ticks = Engine.get_ticks()
        print(f"[classic] B1+B2 回合/移动引擎 mode=classic map={self.map_id}", flush=True)

    def _load_data(self):
        try:
            from .save import Save

            save = Save(GameUtil.PATH())
            if save.load(0):
                self.save = save
                self.role_pool = [r for r in save.role_by_id.values()
                                  if int(r.get("MaxHP", 0) or 0) > 0]
                for r in save.magics:
                    vals = list(r.values())
                    if len(vals) >= 64:
                        mid = int(vals[0])
                        self.magic_by_id[mid] = {
                            "name": str(vals[1]), "type": int(vals[8]), "effect": int(vals[9]),
                            "hurt_type": int(vals[10]), "area": int(vals[11]),
                            "need_mp": int(vals[12]), "attack": [int(v) for v in vals[14:24]],
                            "select": [int(v) for v in vals[24:34]],
                            "attack_dist": [int(v) for v in vals[34:44]],
                        }
        except Exception:
            self.save = None
        res = os.path.join(GameUtil.PATH(), "resource")
        try:
            idx_raw = open(os.path.join(res, "warfld.idx"), "rb").read()
            idx = list(struct.unpack("<" + "i" * (len(idx_raw) // 4), idx_raw))
            offsets = [0] + idx
            mid = max(0, min(self.map_id, len(offsets) - 2))
            data = open(os.path.join(res, "warfld.grp"), "rb").read()
            start, end = offsets[mid], offsets[mid + 1]
            vals = struct.unpack("<" + "h" * ((end - start) // 2), data[start:end])
            self.earth = list(vals[:4096])
            self.building = list(vals[4096:8192]) if len(vals) >= 8192 else [0] * 4096
        except Exception:
            self.earth = [0] * 4096
            self.building = [0] * 4096

    @staticmethod
    def cell_pos(cell):
        x, y = cell
        return ((x - y + COORD) * TW, (x + y) * TH)

    def _bake_map(self):
        surf = pygame.Surface((MAP_W, MAP_H)).convert()
        surf.fill((0, 0, 0))
        eng = Engine.get_instance()
        eng.ensure_assist_texture("cbg", MAP_W, MAP_H)
        eng.set_render_target("cbg")
        eng.fill_color((0, 0, 0, 255), 0, 0, MAP_W, MAP_H)
        tm = TextureManager.get_instance()
        for layer in (self.earth, self.building):
            for y in range(COORD):
                for x in range(COORD):
                    v = int(layer[x + y * COORD]) // 2
                    if v > 0:
                        px, py = self.cell_pos((x, y))
                        tm.render_texture("smap", v, px, py)
        eng.set_render_main_texture()
        self.map_surf = eng.tex_map["cbg"].surf

    def _make_unit(self, ally: bool, cell) -> Unit:
        if self.role_pool:
            r = random.choice(self.role_pool)
        else:
            r = {"ID": random.randint(1, 999), "Name": "侠客", "HeadID": random.randint(0, 7),
                 "HP": 100, "MaxHP": 100, "MP": 40, "MaxMP": 40, "Attack": 30,
                 "Defence": 20, "Speed": random.randint(25, 60), "PhysicalPower": 100}
        u = Unit(r)
        u.team = 0 if ally else 1
        u.cell = cell
        return u

    def _reset(self):
        random.seed()
        ally_cells = [(30, 31), (29, 32), (31, 32)]
        enemy_cells = [(34, 31), (35, 32), (33, 32)]
        self.units = [self._make_unit(True, c) for c in ally_cells] + \
                     [self._make_unit(False, c) for c in enemy_cells]
        self.unit_at = {u.cell: u for u in self.units}
        self.round_no = 0
        self.log = ["战斗开始（经典回合制 B1+B2：网格/回合/移动）"]
        self.phase = "idle"
        self.auto_all = False
        self.winner = ""
        self.show_status = None
        self.move_unit = None
        self.move_path = []
        self._new_round()

    # ---------------- grid ----------------
    def _is_water(self, cell) -> bool:
        v = int(self.earth[cell[0] + cell[1] * COORD]) // 2
        return v in WATER_LOW or (662 <= v <= 665) or (306 <= v <= 335)

    def _is_building(self, cell) -> bool:
        v = int(self.building[cell[0] + cell[1] * COORD])
        return 0 < v < 9999

    def _in_map(self, cell) -> bool:
        return 0 <= cell[0] < COORD and 0 <= cell[1] < COORD

    def can_walk(self, cell, unit: Unit | None = None) -> bool:
        if not self._in_map(cell):
            return False
        if self._is_building(cell) or self._is_water(cell):
            return False
        other = self.unit_at.get(cell)
        if other is not None and other is not unit and other.hp > 0:
            return False
        return True

    def is_near_enemy(self, team: int, cell) -> bool:
        for u in self.units:
            if u.hp > 0 and u.team != team:
                if abs(u.cell[0] - cell[0]) + abs(u.cell[1] - cell[1]) <= 1:
                    return True
        return False

    def move_step(self, unit: Unit) -> int:
        return unit.speed // 15 + 1

    def move_range(self, unit: Unit):
        step = self.move_step(unit)
        start = unit.cell
        dist = {start: 0}
        frontier = [start]
        d = 0
        while d < step and frontier:
            nxt = []
            for p in frontier:
                if p != start and self.is_near_enemy(unit.team, p):
                    continue
                for dx, dy in DIRS:
                    q = (p[0] + dx, p[1] + dy)
                    if q in dist or not self.can_walk(q, unit):
                        continue
                    dist[q] = d + 1
                    nxt.append(q)
            frontier = nxt
            d += 1
        return dist, step

    def _path_to(self, unit: Unit, dist: dict, dest):
        path = [dest]
        cur = dest
        while cur != unit.cell:
            d = dist[cur]
            for dx, dy in DIRS:
                q = (cur[0] + dx, cur[1] + dy)
                if dist.get(q) == d - 1:
                    cur = q
                    break
            else:
                break
            path.append(cur)
        path.reverse()
        return path[1:]

    # ---------------- turns ----------------
    def _new_round(self):
        alive = [u for u in self.units if u.hp > 0]
        self.order = sorted(alive, key=lambda u: (u.speed, u.id, u.cell[0], u.cell[1]), reverse=True)
        self.order_idx = 0
        self.round_no += 1
        for u in self.units:
            u.moved = False
            u.acted = False

    def _current(self) -> Unit | None:
        while self.order_idx < len(self.order):
            u = self.order[self.order_idx]
            if u.hp > 0:
                return u
            self.order_idx += 1
        return None

    def _end_turn(self):
        u = self._current()
        if u is not None:
            u.acted = True
            self.order_idx += 1
        self.phase = "idle"
        self.menu_items = []

    def _begin_turn(self):
        u = self._current()
        if u is None:
            self._new_round()
            u = self._current()
            if u is None:
                return
        if u.poison > 0:
            u.poison -= 1
            u.hp = max(0, u.hp - 5)
            self.log.append(f"{u.name} 毒发 -5")
        if u.hp <= 0:
            self.unit_at.pop(u.cell, None)
            self._end_turn()
            return
        if u.team == 1 or u.auto or self.auto_all:
            self._ai_turn(u)
        else:
            self._open_menu(u)

    def _open_menu(self, u: Unit):
        items = []
        if not u.moved and u.pp >= 10:
            items.append("移動")
        if u.magics and u.pp >= 20:
            items.append("武學")
        if u.use_poison > 0 and u.pp >= 30:
            items.append("用毒")
        if u.detox > 0 and u.pp >= 30:
            items.append("解毒")
        if u.medicine > 0 and u.pp >= 10:
            items.append("醫療")
        if u.hidden > 15 and u.pp >= 10:
            items.append("暗器")
        items.append("藥品")
        items.append("狀態")
        items.append("自動")
        items.append("結束")
        self.menu_items = items
        self.menu_index = 0
        self.phase = "menu"

    def _ai_turn(self, u: Unit):
        enemies = [e for e in self.units if e.hp > 0 and e.team != u.team]
        if not enemies:
            self._end_turn()
            return
        target = min(enemies, key=lambda e: abs(e.cell[0] - u.cell[0]) + abs(e.cell[1] - u.cell[1]))
        dist, _ = self.move_range(u)
        best_cell = min(dist.keys(), key=lambda c: abs(c[0] - target.cell[0]) + abs(c[1] - target.cell[1]))
        if best_cell != u.cell:
            u.pp = max(0, u.pp - 2)
            u.moved = True
            self._start_move(u, self._path_to(u, dist, best_cell), ai_continue=True)
        else:
            self.log.append(f"{u.name} 结束回合")
            self._end_turn()

    # ---------------- movement animation ----------------
    def _start_move(self, u: Unit, path, ai_continue: bool = False):
        self.move_unit = u
        self.move_path = list(path)
        self.move_progress = 0.0
        self.phase = "move_anim"
        self._move_ai = ai_continue

    def _step_move(self):
        u = self.move_unit
        if u is None or not self.move_path:
            self.phase = "idle"
            return
        self.move_progress += 1.0
        if self.move_progress >= 3.0:
            self.move_progress = 0.0
            nxt = self.move_path.pop(0)
            self.unit_at.pop(u.cell, None)
            u.cell = nxt
            self.unit_at[nxt] = u
            if not self.move_path:
                self.move_unit = None
                if getattr(self, "_move_ai", False):
                    self.log.append(f"{u.name} 移动 → {nxt}")
                    self._end_turn()
                else:
                    self.phase = "menu"

    # ---------------- timeline ----------------
    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        self.frame_timer += dt
        steps = 0
        while self.frame_timer >= FRAME_MS and steps < 8:
            self.frame_timer -= FRAME_MS
            self._step_frame(now)
            steps += 1

    def _step_frame(self, now: float):
        if self.winner:
            return
        if self.phase == "move_anim":
            self._step_move()
            return
        if self.phase == "idle":
            if self._current() is None:
                if self.order_idx >= len(self.order):
                    self._new_round()
                return
            self._begin_turn()

    # ---------------- input ----------------
    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        if self.show_status is not None:
            self.show_status = None
            return
        if e.key == events.K_ESCAPE:
            if self.phase in ("menu", "move"):
                self.set_exit(True)
                Engine.get_instance().stop = True
            return
        if self.phase == "menu":
            if e.key == events.K_UP:
                self.menu_index = (self.menu_index - 1) % len(self.menu_items)
            elif e.key == events.K_DOWN:
                self.menu_index = (self.menu_index + 1) % len(self.menu_items)
            elif e.key in (events.K_RETURN, events.K_SPACE):
                self._choose_menu()
        elif self.phase == "move":
            if e.key in (events.K_LEFT, events.K_UP):
                self.cursor = (self.cursor - 1) % len(self.cells)
            elif e.key in (events.K_RIGHT, events.K_DOWN):
                self.cursor = (self.cursor + 1) % len(self.cells)
            elif e.key in (events.K_RETURN, events.K_SPACE):
                self._confirm_move()
            elif e.key == events.K_ESCAPE:
                self.phase = "menu"

    def _choose_menu(self):
        u = self._current()
        if u is None:
            self.phase = "idle"
            return
        choice = self.menu_items[self.menu_index]
        if choice == "移動":
            dist, step = self.move_range(u)
            self.cell_dist = dist
            self.cells = [c for c in dist if c != u.cell]
            if not self.cells:
                self.log.append("无可移动位置")
                return
            self.cells.sort(key=lambda c: (dist[c], c[1], c[0]))
            self.cursor = 0
            self.phase = "move"
        elif choice == "狀態":
            self.show_status = u
        elif choice == "自動":
            self.auto_all = True
            for x in self.units:
                if x.team == 0:
                    x.auto = True
            self._end_turn()
        elif choice == "結束":
            u.pp = min(u.max_pp, u.pp + 5)
            self.log.append(f"{u.name} 休息（体力+5）")
            self._end_turn()
        else:
            self.log.append(f"{choice}：B3/B4 接入中")
            self.phase = "menu"

    def _confirm_move(self):
        u = self._current()
        if u is None or not self.cells:
            self.phase = "menu"
            return
        dest = self.cells[self.cursor]
        path = self._path_to(u, self.cell_dist, dest)
        u.pp = max(0, u.pp - 2)
        u.moved = True
        self.log.append(f"{u.name} 移动 {len(path)} 格（体力-2）")
        self._start_move(u, path, ai_continue=False)

    # ---------------- drawing ----------------
    def _frame_counts(self, head: int) -> list[int]:
        if head in self.frame_cache:
            return self.frame_cache[head]
        counts = [0, 0, 0, 0, 0]
        try:
            text = TextureManager.get_instance().get_texture_group(
                f"fight/fight{head:03d}").get_file_content("fightframe.txt")
            nums = [int(x) for x in re.findall(r"\d+", text)]
            for i in range(len(nums) // 2):
                if 0 <= nums[2 * i] < 5:
                    counts[nums[2 * i]] = nums[2 * i + 1]
        except Exception:
            pass
        if not any(counts):
            counts[0] = 10
        self.frame_cache[head] = counts
        return counts

    def _camera(self):
        u = self._current() or (self.move_unit or (self.units[0] if self.units else None))
        if u is None:
            return 0, 0
        px, py = self.cell_pos(u.cell)
        return max(0, min(MAP_W - WORLD_W, px - WORLD_W // 2)), \
               max(0, min(MAP_H - WORLD_H, py - WORLD_H // 2))

    def draw(self):
        eng = Engine.get_instance()
        camx, camy = self._camera()
        self.begin_world()
        target = eng.target if eng.target is not None else eng.window
        target.blit(self.map_surf, (-camx, -camy))
        tm = TextureManager.get_instance()
        if self.phase == "move":
            for i, c in enumerate(self.cells):
                px, py = self.cell_pos(c)
                sx, sy = px - camx, py - camy
                color = (255, 240, 90) if i == self.cursor else (120, 200, 255)
                pygame.draw.polygon(target, color, [(sx, sy - TH // 2), (sx + TW // 2, sy),
                                                    (sx, sy + TH // 2), (sx - TW // 2, sy)], 1)
        for u in sorted(self.units, key=lambda u: (u.cell[0] + u.cell[1])):
            if u.hp <= 0:
                continue
            counts = self._frame_counts(u.head)
            style = next((i for i, c in enumerate(counts) if c > 0), 0)
            facing = 1 if u.team == 0 else 2
            px, py = self.cell_pos(u.cell)
            sx, sy = px - camx, py - camy
            tm.render_texture(f"fight/fight{u.head:03d}", counts[style] * facing, sx, sy)
        self.end_world()

        font = Font.get_instance()
        font.draw(f"经典回合制 B1+B2 · 第 {max(1, self.round_no)} 回合 · 地图 {self.map_id}",
                  20, 24, 14, (255, 230, 170, 255))
        for i, line in enumerate(self.log[-4:]):
            font.draw(line, 16, 24, eng.ui_h - 120 + i * 22, (220, 220, 200, 255))
        self._draw_panels(font, eng)
        if self.phase == "menu":
            u = self._current()
            x, y = 40, 210
            eng.fill_color((0, 0, 0, 180), x - 16, y - 16, 190, 30 * len(self.menu_items) + 24)
            for i, item in enumerate(self.menu_items):
                color = (255, 240, 160, 255) if i == self.menu_index else (220, 220, 220, 255)
                font.draw(item, 22, x, y + i * 30, color)
            font.draw("↑↓ 选择  Enter 确认  Esc 退出", 16, x, y + len(self.menu_items) * 30 + 12,
                      (180, 220, 255, 255))
        elif self.phase == "move":
            u = self._current()
            dest = self.cells[self.cursor]
            font.draw(f"{u.name} 移动：{dest[0]},{dest[1]}（步数 {self.move_step(u)}，费体力2）", 22,
                      24, eng.ui_h - 52, (180, 240, 200, 255))
            font.draw("方向键 选格   Enter 移动   Esc 返回", 18, 360, eng.ui_h - 28, (180, 220, 255, 255))
        if self.show_status is not None:
            u = self.show_status
            eng.fill_color((0, 0, 0, 200), 360, 180, 560, 300)
            lines = [f"{u.name}  HP {u.hp}/{u.max_hp}  MP {u.mp}/{u.max_mp}",
                     f"攻 {u.atk}  防 {u.dfs}  轻功 {u.speed}  体力 {u.pp}/{u.max_pp}",
                     f"医疗 {u.medicine}  用毒 {u.use_poison}  解毒 {u.detox}  暗器 {u.hidden}",
                     f"可移动步数 = 轻功/15+1 = {self.move_step(u)}",
                     "任意键关闭"]
            for i, line in enumerate(lines):
                font.draw(line, 22, 380, 200 + i * 46, (230, 230, 220, 255))

    def _draw_panels(self, font, eng):
        tm = TextureManager.get_instance()
        allies = [u for u in self.units if u.team == 0]
        enemies = [u for u in self.units if u.team == 1]
        for side, team in ((0, allies), (1, enemies)):
            for i, u in enumerate(team):
                x = 16 if side == 0 else eng.ui_w - 96
                y = 60 + i * 92
                alpha = 255 if u.hp > 0 else 70
                tm.render_texture("head", u.head, x, y, RenderInfo(alpha=alpha), 72, 72)
                tx = x + 78 if side == 0 else x - 168
                font.draw(f"{u.name}", 17, tx, y + 2, (230, 230, 230, alpha))
                ratio = max(0.0, u.hp / max(1, u.max_hp))
                eng.fill_color((50, 50, 50, 255), tx, y + 24, 140, 7)
                eng.fill_color((90, 210, 90, 255) if side == 0 else (220, 90, 90, 255),
                               tx, y + 24, int(140 * ratio), 7)
                font.draw(f"{u.hp}/{u.max_hp} PP{u.pp}", 14, tx, y + 34, (210, 210, 210, alpha))
