"""Quick battle demo using real assets: battle map, fight sprites, eft effects.

Modes: classic turn-based (0) and semi-real-time ATB (1).
Random party vs random enemies, auto actions; press M to switch mode live.
"""
from __future__ import annotations

import os
import random
import struct

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import RenderInfo, TextureManager
from ..framework.scene import Scene

WORLD_W, WORLD_H = 640, 360
TILE_W, TILE_H = 18, 9
CENTER_X, CENTER_Y = 32, 32
BATTLE_EFFECTS = [5, 7, 8, 9, 13, 14]


class Unit:
    def __init__(self, name, head, hp, mp, atk, dfs, speed, ally, cell, facing):
        self.name = name
        self.head = head
        self.hp = hp
        self.max_hp = hp
        self.mp = mp
        self.max_mp = mp
        self.atk = atk
        self.dfs = dfs
        self.speed = speed
        self.ally = ally
        self.cell = cell
        self.facing = facing
        self.alive = True
        self.progress = 0.0
        self.anim_start = -1.0
        self.anim_len = 400.0
        self.hit_start = -1.0
        self.pos = (0, 0)


class BattleScene(Scene):
    def __init__(self, mode: int = 0, map_id: int = 5):
        super().__init__()
        self.mode = 1 if mode == 1 else 0
        self.map_id = map_id
        self.speed_mult = 1.0
        self.units: list[Unit] = []
        self.background = None
        self.log: list[str] = []
        self.floaters: list[list] = []
        self.effects: list[list] = []
        self.banner = ""
        self.banner_until = 0.0
        self.acting = None
        self.round_no = 0
        self.order: list[Unit] = []
        self.order_idx = 0
        self.next_action_at = 0.0
        self.cooldown = 0.0
        self.winner = ""
        self.paused = False
        self.last_ticks = 0.0
        self.save = None
        self.role_pool: list[dict] = []
        self.magic_names: list[str] = []
        self.frame_counts: dict[str, int] = {}
        self.eft_counts: dict[int, int] = {}
        self.fake_pool = [
            ("小蝦米", 0, 90, 40, 30, 20, 42),
            ("胡斐", 1, 110, 30, 38, 18, 55),
            ("程靈素", 2, 70, 90, 22, 14, 48),
            ("苗人鳳", 3, 130, 40, 42, 26, 50),
            ("田伯光", 4, 100, 20, 36, 16, 62),
            ("歐陽克", 5, 95, 60, 30, 18, 46),
            ("黃蓉", 6, 80, 80, 28, 16, 58),
            ("郭靖", 7, 140, 50, 40, 28, 40),
        ]

    # ---------------- setup ----------------
    def on_entrance(self):
        eng = Engine.get_instance()
        self.setup_world(WORLD_W, WORLD_H)
        self._load_roles()
        self._bake_background()
        self._reset()
        self.last_ticks = Engine.get_ticks()

    def _load_roles(self):
        try:
            from .save import Save

            save = Save(GameUtil.PATH())
            if save.load(0) and save.role_by_id:
                self.save = save
                self.role_pool = [r for r in save.role_by_id.values()
                                  if int(r.get("MaxHP", 0) or 0) > 0]
                self.magic_names = list(save.magic_index.values())[:200]
        except Exception:
            self.save = None

    def _cell_pos(self, c: int, r: int):
        return (WORLD_W // 2 + (c - CENTER_X - (r - CENTER_Y)) * TILE_W,
                WORLD_H // 2 + (c - CENTER_X + r - CENTER_Y) * TILE_H)

    def _load_battle_layers(self):
        res = os.path.join(GameUtil.PATH(), "resource")
        try:
            idx_raw = open(os.path.join(res, "warfld.idx"), "rb").read()
            idx = list(struct.unpack("<" + "i" * (len(idx_raw) // 4), idx_raw))
            offsets = [0] + idx
            map_id = max(0, min(self.map_id, len(offsets) - 2))
            data = open(os.path.join(res, "warfld.grp"), "rb").read()
            start, end = offsets[map_id], offsets[map_id + 1]
            count = (end - start) // 2
            vals = struct.unpack("<" + "h" * count, data[start:start + count * 2])
            earth = vals[:4096]
            building = vals[4096:8192] if len(vals) >= 8192 else [0] * 4096
            return earth, building
        except Exception:
            return [0] * 4096, [0] * 4096

    def _bake_background(self):
        earth, building = self._load_battle_layers()
        eng = Engine.get_instance()
        eng.ensure_assist_texture("battle_bg", WORLD_W, WORLD_H)
        eng.set_render_target("battle_bg")
        eng.fill_color((0, 0, 0, 255), 0, 0, WORLD_W, WORLD_H)
        tm = TextureManager.get_instance()
        for layer in (earth, building):
            for gy in range(64):
                for gx in range(64):
                    v = int(layer[gx + gy * 64]) // 2
                    if v <= 0:
                        continue
                    px, py = self._cell_pos(gx, gy)
                    if px < -36 or py < -18 or px > WORLD_W or py > WORLD_H:
                        continue
                    tm.render_texture("smap", v, px, py)
        eng.set_render_main_texture()
        self.background = eng.tex_map["battle_bg"].surf

    def _frame_count(self, head: int) -> int:
        group = f"fight/fight{head:03d}"
        if group in self.frame_counts:
            return self.frame_counts[group]
        tm = TextureManager.get_instance()
        count = 10
        try:
            tex_group = tm.get_texture_group(group)
            text = tex_group.get_file_content("fightframe.txt")
            nums = [int(x) for x in __import__("re").findall(r"\d+", text)]
            if len(nums) >= 2:
                count = max(1, nums[1])
        except Exception:
            count = 10
        self.frame_counts[group] = count
        return count

    def _eft_count(self, eid: int) -> int:
        if eid in self.eft_counts:
            return self.eft_counts[eid]
        group = f"eft/eft{eid:03d}"
        count = len(TextureManager.get_instance().get_texture_group(group).group) or 1
        self.eft_counts[eid] = count
        return count

    def _make_unit(self, ally: bool, index: int, cell, facing: int) -> Unit:
        if self.role_pool:
            r = random.choice(self.role_pool)
            name = str(r.get("Name", "无名"))
            head = int(r.get("HeadID", 0) or 0)
            max_hp = max(20, int(r.get("MaxHP", 50) or 50))
            mp = max(0, int(r.get("MaxMP", 30) or 30))
            atk = max(8, int(r.get("Attack", 20) or 20))
            dfs = max(4, int(r.get("Defence", 15) or 15))
            speed = max(10, int(r.get("Speed", 30) or 30))
        else:
            name, head, max_hp, mp, atk, dfs, speed = self.fake_pool[index % len(self.fake_pool)]
            head = index % 8
        u = Unit(name, head, max_hp, mp, atk, dfs, speed, ally, cell, facing)
        u.pos = self._cell_pos(*cell)
        return u

    def _reset(self):
        ally_cells = [(CENTER_X - 2, CENTER_Y), (CENTER_X - 3, CENTER_Y + 1),
                      (CENTER_X - 1, CENTER_Y + 1)]
        enemy_cells = [(CENTER_X + 2, CENTER_Y), (CENTER_X + 3, CENTER_Y + 1),
                       (CENTER_X + 1, CENTER_Y + 1)]
        allies = [self._make_unit(True, i, ally_cells[i], 1) for i in range(3)]
        enemies = [self._make_unit(False, i + 3, enemy_cells[i], 2) for i in range(3)]
        self.units = allies + enemies
        self.log = ["战斗开始：随机队伍 vs 随机敌人"]
        self.floaters = []
        self.effects = []
        self.banner = ""
        self.acting = None
        self.round_no = 0
        self.order = []
        self.order_idx = 0
        self.next_action_at = 0.0
        self.cooldown = 0.0
        self.winner = ""
        self.paused = False
        for u in self.units:
            u.progress = 0.0
            u.anim_start = -1.0
            u.hit_start = -1.0
        if self.mode == 0:
            self._new_round()

    # ---------------- battle logic ----------------
    def _new_round(self):
        living = [u for u in self.units if u.alive]
        self.order = sorted(living, key=lambda u: (-u.speed, -u.atk))
        self.order_idx = 0
        self.round_no += 1
        self.next_action_at = Engine.get_ticks() + 350.0 / self.speed_mult

    def _update_classic(self, now: float):
        if self.winner or self.paused:
            return
        if now < self.next_action_at:
            return
        if self.order_idx >= len(self.order):
            self._new_round()
            return
        unit = self.order[self.order_idx]
        self.order_idx += 1
        if unit.alive:
            self._act(unit, now)
            self.next_action_at = now + 520.0 / self.speed_mult

    def _update_semi(self, now: float, dt: float):
        if self.winner or self.paused:
            return
        if self.cooldown > 0:
            self.cooldown -= dt / 16.666
            return
        for u in self.units:
            if u.alive:
                u.progress += u.speed / 4.0 * self.speed_mult
        ready = [u for u in self.units if u.alive and u.progress > 1000]
        if not ready:
            return
        unit = max(ready, key=lambda u: u.progress)
        unit.progress -= 1000
        self._act(unit, now)
        self.cooldown = 16.0 / self.speed_mult

    def _act(self, unit: Unit, now: float):
        targets = [u for u in self.units if u.alive and u.ally != unit.ally]
        if not targets:
            return
        target = random.choice(targets)
        use_magic = unit.mp >= 10 and random.random() < 0.5
        base = unit.atk + random.randint(0, 8) - target.dfs // 2
        magic_name = ""
        if use_magic:
            unit.mp -= 10
            dmg = max(1, int(max(1, base) * 1.4) + 8)
            magic_name = random.choice(self.magic_names) if self.magic_names else "武功"
            text = f"{unit.name} 施展{magic_name} → {target.name} -{dmg}"
        else:
            dmg = max(1, base)
            text = f"{unit.name} 攻击 {target.name} -{dmg}"
        self.acting = unit
        unit.anim_start = now
        unit.anim_len = 420.0 / self.speed_mult
        target.hp -= dmg
        target.hit_start = now
        self.floaters.append([target.pos[0], target.pos[1] - 44, f"-{dmg}",
                              (255, 120, 120) if target.ally else (255, 220, 120), 900.0])
        eid = random.choice(BATTLE_EFFECTS) if use_magic else random.choice([0, 1, 2, 3, 4])
        self.effects.append([eid, target.pos[0], target.pos[1], now, 650.0 / self.speed_mult,
                             self._eft_count(eid)])
        if magic_name:
            self.banner = magic_name
            self.banner_until = now + 900.0
        self.log.append(text)
        self.log = self.log[-4:]
        if target.hp <= 0:
            target.hp = 0
            target.alive = False
            self.log.append(f"{target.name} 倒下了")
        self._check_winner()

    def _check_winner(self):
        if any(u.alive for u in self.units if u.ally) and any(u.alive for u in self.units if not u.ally):
            return
        self.winner = "我方胜利" if any(u.alive for u in self.units if u.ally) else "敌方胜利"
        self.log.append(self.winner)
        self.order = []

    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        for f in self.floaters:
            f[4] -= dt
        self.floaters = [f for f in self.floaters if f[4] > 0]
        self.effects = [e for e in self.effects if now - e[3] < e[4]]
        if self.mode == 0:
            self._update_classic(now)
        else:
            self._update_semi(now, dt)

    # ---------------- drawing ----------------
    def _sprite_pic(self, u: Unit, now: float) -> int:
        count = self._frame_count(u.head)
        frame = 0
        if u.anim_start >= 0 and now - u.anim_start < u.anim_len:
            frame = int((now - u.anim_start) / u.anim_len * count)
            frame = max(0, min(count - 1, frame))
        return count * u.facing + frame

    def draw(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        self.begin_world()
        if self.background is not None:
            eng.target.blit(self.background, (0, 0))
        else:
            eng.fill_color((18, 22, 20, 255), 0, 0, WORLD_W, WORLD_H)
        tm = TextureManager.get_instance()
        for eid, ex, ey, start, length, frames in self.effects:
            frame = int(min(1.0, (now - start) / max(1.0, length)) * frames)
            tm.render_texture(f"eft/eft{eid:03d}", min(frames - 1, frame), int(ex), int(ey))
        for u in sorted(self.units, key=lambda u: (u.cell[0] + u.cell[1])):
            pic = self._sprite_pic(u, now)
            if not u.alive:
                continue
            color = (255, 255, 255, 255)
            if u.hit_start >= 0 and now - u.hit_start < 160:
                color = (255, 150, 150, 255)
            tm.render_texture(f"fight/fight{u.head:03d}", pic, int(u.pos[0]), int(u.pos[1]),
                              RenderInfo(c=color))
        self.end_world()

        font = Font.get_instance()
        mode_name = "经典回合制" if self.mode == 0 else "半即时（进度条）"
        font.draw(f"{mode_name}   速度 x{self.speed_mult:g}", 20, 24, 14, (255, 230, 170, 255))
        if self.mode == 0:
            font.draw(f"第 {max(1, self.round_no)} 回合", 18, 24, 44, (220, 220, 220, 255))
        if now < self.banner_until:
            font.draw(self.banner, 30, eng.ui_w // 2 - 80, 20, (255, 240, 180, 255))
        self._draw_side_panels()
        for i, line in enumerate(self.log):
            font.draw(line, 16, 24, eng.ui_h - 122 + i * 22, (220, 220, 200, 255))
        for fx, fy, text, color, ttl in self.floaters:
            ux = int(fx * eng.ui_w / WORLD_W)
            uy = int((fy - (900 - ttl) * 0.03) * eng.ui_h / WORLD_H)
            font.draw(text, 24, ux, uy, color, 255)
        if self.mode == 1:
            self._draw_atb_bar()
        if self.winner:
            font.draw(self.winner, 40, eng.ui_w // 2 - 80, 320, (255, 230, 120, 255))
            font.draw("R 重新随机   M 切换模式   Esc 退出", 20, eng.ui_w // 2 - 190, 372,
                      (200, 220, 255, 255))
        else:
            font.draw("M 切换模式   1/2/3 速度   R 随机重开   Space 暂停   Esc 退出", 16,
                      24, eng.ui_h - 22, (180, 220, 255, 255))

    def _draw_side_panels(self):
        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        font = Font.get_instance()
        for u in self.units:
            if u.ally:
                x, y = 16, 70 + [i for i in self.units if i.ally].index(u) * 112
            else:
                x, y = eng.ui_w - 16 - 80, 70 + [i for i in self.units if not i.ally].index(u) * 112
            alpha = 255 if u.alive else 90
            tm.render_texture("head", u.head, x, y, RenderInfo(alpha=alpha), 80, 80)
            tx = x + 86 if u.ally else x - 10
            if not u.ally:
                tx = x - 170
            tx = max(24, min(eng.ui_w - 200, tx))
            font.draw(f"{u.name}", 18, tx, y + 2, (230, 230, 230, alpha))
            ratio = max(0.0, u.hp / max(1, u.max_hp))
            eng.fill_color((50, 50, 50, 255), tx, y + 24, 150, 8)
            eng.fill_color((90, 210, 90, 255) if u.ally else (220, 90, 90, 255), tx, y + 24,
                           int(150 * ratio), 8)
            mratio = max(0.0, u.mp / max(1, u.max_mp))
            eng.fill_color((50, 50, 50, 255), tx, y + 36, 150, 6)
            eng.fill_color((90, 140, 240, 255), tx, y + 36, int(150 * mratio), 6)
            font.draw(f"{u.hp}/{u.max_hp}  {u.mp}/{u.max_mp}", 15, tx, y + 48, (210, 210, 210, alpha))

    def _draw_atb_bar(self):
        eng = Engine.get_instance()
        w, h = eng.ui_w, eng.ui_h
        eng.fill_color((0, 0, 0, 150), 0, h - 92, w, 70)
        for u in self.units:
            if not u.alive:
                continue
            x = 300 + int(u.progress / 2)
            TextureManager.get_instance().render_texture("head", u.head, x, h - 88,
                                                         RenderInfo(), 56, 56)

    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        if e.key == events.K_ESCAPE:
            self.set_exit(True)
            Engine.get_instance().stop = True
        elif e.key == ord("m"):
            self.mode = 1 - self.mode
            self._reset()
        elif e.key == ord("r"):
            self._reset()
        elif e.key == ord("1"):
            self.speed_mult = 1.0
        elif e.key == ord("2"):
            self.speed_mult = 2.0
        elif e.key == ord("3"):
            self.speed_mult = 4.0
        elif e.key == events.K_SPACE:
            self.paused = not self.paused
