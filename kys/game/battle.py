"""Battle demo (classic / semi-real-time) with real map, sprites, effects.

Timeline: action -> frames (fightframe style) -> hit frame (damage/number) ->
eft effect from mid-animation -> finish -> dead fade (alpha 255..0) -> remove.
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
TILE_W, TILE_H = 18, 9
CENTER_X, CENTER_Y = 32, 32
FRAME_MS = 45.0
MAGIC_EFFECTS = [5, 7, 8, 9, 13, 14]
NORMAL_EFFECTS = [9, 13, 14, 15]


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
        self.pos = (0, 0)
        self.progress = 0.0
        self.removed = False
        self.hit_until = 0.0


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
        self.banner = ""
        self.banner_until = 0.0
        self.action = None
        self.fading = False
        self.fade_alpha = 255
        self.pending_winner = ""
        self.acting: Unit | None = None
        self.auto = False
        self.pending: Unit | None = None
        self.phase = ""
        self.cmd = 0
        self.targets: list[Unit] = []
        self.target_idx = 0
        self.round_no = 0
        self.order: list[Unit] = []
        self.order_idx = 0
        self.winner = ""
        self.paused = False
        self.frame_timer = 0.0
        self.last_ticks = 0.0
        self.save = None
        self.role_pool: list[dict] = []
        self.magic_names: list[str] = []
        self.frame_cache: dict[int, list[int]] = {}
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
        print(f"[battle] 时间线v3 build  mode={self.mode} map={self.map_id} "
              f"(手动/特效/死亡淡出)", flush=True)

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

    def _frame_counts(self, head: int) -> list[int]:
        if head in self.frame_cache:
            return self.frame_cache[head]
        counts = [0, 0, 0, 0, 0]
        try:
            group = f"fight/fight{head:03d}"
            text = TextureManager.get_instance().get_texture_group(group).get_file_content("fightframe.txt")
            nums = [int(x) for x in re.findall(r"\d+", text)]
            for i in range(len(nums) // 2):
                style, n = nums[i * 2], nums[i * 2 + 1]
                if 0 <= style < 5:
                    counts[style] = n
        except Exception:
            pass
        if not any(counts):
            counts[0] = 10
        self.frame_cache[head] = counts
        return counts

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
        self.banner = ""
        self.action = None
        self.fading = False
        self.fade_alpha = 255
        self.pending_winner = ""
        self.acting = None
        self.round_no = 0
        self.order = []
        self.order_idx = 0
        self.winner = ""
        self.paused = False
        self.frame_timer = 0.0
        self._dbg_hit = False
        self._dbg_fade = None
        self.pending = None
        self.phase = ""
        self.cmd = 0
        self.targets = []
        self.target_idx = 0
        for u in self.units:
            u.progress = 0.0
            u.removed = False
            u.hit_until = 0.0

    # ---------------- timeline ----------------
    def _new_round(self):
        living = [u for u in self.units if u.hp > 0]
        self.order = sorted(living, key=lambda u: (-u.speed, -u.atk))
        self.order_idx = 0
        self.round_no += 1

    def _alive_enemies(self, unit: Unit):
        return [u for u in self.units if u.hp > 0 and not u.removed and u.ally != unit.ally]

    def _start_action(self, unit: Unit, now: float, target: Unit | None = None,
                      cmd: int | None = None):
        targets = self._alive_enemies(unit)
        if not targets:
            return
        if target is None or target.hp <= 0:
            target = random.choice(targets)
        use_magic = unit.mp >= 10 and random.random() < 0.5
        if cmd == 1:
            use_magic = False
        elif cmd == 2:
            use_magic = unit.mp >= 10
        base = unit.atk + random.randint(0, 8) - target.dfs // 2
        counts = self._frame_counts(unit.head)
        if use_magic:
            unit.mp -= 10
            dmg = max(1, int(max(1, base) * 1.4) + 8)
            style = random.randint(1, 4)
            while style > 0 and counts[style] <= 0:
                style -= 1
            eft = random.choice(MAGIC_EFFECTS)
            magic_name = random.choice(self.magic_names) if self.magic_names else "武功"
        else:
            dmg = max(1, base)
            style = 0
            if counts[style] <= 0:
                style = next((i for i, c in enumerate(counts) if c > 0), 0)
            eft = random.choice(NORMAL_EFFECTS)
            magic_name = ""
        frames = max(1, counts[style])
        base_pic = sum(counts[i] * 4 for i in range(style))
        eft_frames = self._eft_count(eft)
        self.action = {
            "actor": unit, "target": target, "style": style, "frames": frames,
            "base": base_pic, "eft": eft, "eft_frames": eft_frames, "t": 0,
            "hit": frames // 2, "hit_done": False, "dmg": dmg,
            "cycle": frames // 2 + eft_frames + 4,
        }
        self.acting = unit
        if magic_name:
            self.banner = magic_name
            self.banner_until = now + 1200.0
            self.log.append(f"{unit.name} 施展{magic_name}")
        else:
            self.log.append(f"{unit.name} 出招")
        self.log = self.log[-5:]

    def _commit(self, cmd: int):
        unit = self.pending
        self.pending = None
        self.phase = ""
        self.cmd = 0
        if unit is None:
            return
        if self.mode == 1:
            unit.progress -= 1000
        if cmd == 3:
            self.log.append(f"{unit.name} 等待")
            self.log = self.log[-5:]
            return
        target = None
        if self.targets:
            target = self.targets[self.target_idx % len(self.targets)]
        self._start_action(unit, Engine.get_instance().get_ticks(), target=target, cmd=cmd)

    def _apply_hit(self, act: dict, now: float):
        target = act["target"]
        dmg = act["dmg"]
        target.hp -= dmg
        target.hit_until = now + 180.0
        self.floaters.append([target.pos[0], target.pos[1] - 44, f"-{dmg}",
                              (255, 120, 120) if target.ally else (255, 220, 120), 900.0])
        self.log.append(f"{act['actor'].name} → {target.name} -{dmg}")
        if target.hp <= 0:
            target.hp = 0
            self.log.append(f"{target.name} 倒下了")
        self.log = self.log[-5:]
        act["hit_done"] = True

    def _check_winner(self) -> str:
        ally = any(u.hp > 0 for u in self.units if u.ally)
        enemy = any(u.hp > 0 for u in self.units if not u.ally)
        if ally and enemy:
            return ""
        return "我方胜利" if ally else "敌方胜利"

    def _step_frame(self, now: float):
        if self.fading:
            self.fade_alpha -= 10
            if self.fade_alpha <= 0:
                self.fade_alpha = 0
                for u in self.units:
                    if u.hp <= 0:
                        u.removed = True
                self.fading = False
                self.fade_alpha = 255
                if self.pending_winner:
                    self.winner = self.pending_winner
                    self.log.append(self.winner)
                    self.order = []
            return
        if self.action is not None:
            act = self.action
            act["t"] += 1
            if not act["hit_done"] and act["t"] >= act["hit"]:
                self._apply_hit(act, now)
            if act["t"] >= act["cycle"]:
                self.action = None
                self.acting = None
                winner = self._check_winner()
                if any(u.hp <= 0 for u in self.units):
                    self.fading = True
                    self.fade_alpha = 255
                    self.pending_winner = winner
                elif winner:
                    self.winner = winner
                    self.log.append(winner)
                    self.order = []
            return
        if self.winner:
            return
        if self.pending is not None:
            return
        if self.mode == 0:
            if not self.order or self.order_idx >= len(self.order):
                self._new_round()
            while self.order_idx < len(self.order):
                unit = self.order[self.order_idx]
                self.order_idx += 1
                if unit.hp > 0:
                    if unit.ally and not self.auto:
                        self.pending = unit
                        self.phase = "command"
                        self.cmd = 0
                        return
                    self._start_action(unit, now)
                    return
            self._new_round()
        else:
            for u in self.units:
                if u.hp > 0:
                    u.progress += u.speed / 4.0
            ready = [u for u in self.units if u.hp > 0 and u.progress > 1000]
            if ready:
                unit = max(ready, key=lambda u: u.progress)
                if unit.ally and not self.auto:
                    self.pending = unit
                    self.phase = "command"
                    self.cmd = 0
                    return
                unit.progress -= 1000
                self._start_action(unit, now)

    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        for f in self.floaters:
            f[4] -= dt
        self.floaters = [f for f in self.floaters if f[4] > 0]
        if self.paused:
            return
        self.frame_timer += dt * self.speed_mult
        steps = 0
        while self.frame_timer >= FRAME_MS and steps < 8:
            self.frame_timer -= FRAME_MS
            self._step_frame(now)
            steps += 1

    # ---------------- drawing ----------------
    def _idle_pic(self, u: Unit) -> int:
        counts = self._frame_counts(u.head)
        style = next((i for i, c in enumerate(counts) if c > 0), 0)
        return counts[style] * u.facing

    def _action_pic(self, u: Unit, act: dict) -> int:
        frame = min(max(0, act["t"]), act["frames"] - 1)
        return act["base"] + act["frames"] * u.facing + frame

    def _debug_capture(self):
        directory = os.environ.get("KYS_BATTLE_SHOT_DIR")
        if not directory:
            return
        world = Engine.get_instance().tex_map.get(self.world_name)
        if world is None:
            return
        act = self.action
        if act is not None and act["t"] == act["hit"] + 4 and not getattr(self, "_dbg_hit", False):
            self._dbg_hit = True
            pygame.image.save(world.surf, os.path.join(directory, "b_hit.png"))
            if os.environ.get("KYS_BATTLE_TRACE"):
                import sys

                sys.stderr.write(
                    f"TRACE hit style={act['style']} frames={act['frames']} eft={act['eft']} "
                    f"eft_frames={act['eft_frames']} t={act['t']}\n")
        if self.fading and self.fade_alpha in (205, 105, 5) and getattr(self, "_dbg_fade", None) != self.fade_alpha:
            self._dbg_fade = self.fade_alpha
            pygame.image.save(world.surf, os.path.join(directory, f"b_fade_{self.fade_alpha}.png"))

    def draw(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        self.begin_world()
        if self.background is not None:
            eng.target.blit(self.background, (0, 0))
        else:
            eng.fill_color((18, 22, 20, 255), 0, 0, WORLD_W, WORLD_H)
        tm = TextureManager.get_instance()
        act = self.action
        for u in sorted(self.units, key=lambda u: (u.cell[0] + u.cell[1])):
            if u.removed:
                continue
            if act is not None and act["actor"] is u:
                pic = self._action_pic(u, act)
                tx = act["target"].pos[0] - u.pos[0]
                ty = act["target"].pos[1] - u.pos[1]
                length = max(1.0, (tx * tx + ty * ty) ** 0.5)
                near_hit = abs(act["t"] - act["hit"]) <= 3
                lunge = 10 if near_hit else 0
                px = int(u.pos[0] + tx / length * lunge)
                py = int(u.pos[1] + ty / length * lunge)
            else:
                pic = self._idle_pic(u)
                px, py = int(u.pos[0]), int(u.pos[1])
            color = (255, 255, 255, 255)
            if now < u.hit_until:
                color = (255, 120, 120, 255)
            info = RenderInfo(c=color)
            if u.hp <= 0 and self.fading:
                info.alpha = max(0, self.fade_alpha)
            tm.render_texture(f"fight/fight{u.head:03d}", pic, px, py, info)
        if act is not None and act["t"] >= act["hit"]:
            frame = min(act["eft_frames"] - 1, act["t"] - act["hit"])
            tm.render_texture(f"eft/eft{act['eft']:03d}", frame,
                              int(act["target"].pos[0]), int(act["target"].pos[1]))
        if self.phase == "target" and self.targets:
            t = self.targets[self.target_idx % len(self.targets)]
            pygame.draw.ellipse(eng.target, (255, 220, 60),
                                (int(t.pos[0]) - 24, int(t.pos[1]) + 14, 48, 14), 2)
        self.end_world()
        self._debug_capture()

        font = Font.get_instance()
        mode_name = "经典回合制" if self.mode == 0 else "半即时（进度条）"
        font.draw(f"{mode_name}   速度 x{self.speed_mult:g}", 20, 24, 14, (255, 230, 170, 255))
        font.draw("时间线v3 · 手动/特效/死亡淡出", 18, eng.ui_w - 310, 14, (150, 255, 170, 255))
        if self.mode == 0:
            font.draw(f"第 {max(1, self.round_no)} 回合", 18, 24, 44, (220, 220, 220, 255))
        if now < self.banner_until:
            font.draw(self.banner, 30, eng.ui_w // 2 - 80, 20, (255, 240, 180, 255))
        self._draw_side_panels()
        if self.phase == "command" and self.pending is not None:
            eng.fill_color((0, 0, 0, 190), 250, 534, 780, 54)
            font.draw(f"轮到我方 {self.pending.name}： [1] 攻击  [2] 武功  [3] 等待  [T] 自动",
                      26, 280, 546, (255, 240, 160, 255))
        elif self.phase == "target" and self.targets:
            t = self.targets[self.target_idx % len(self.targets)]
            eng.fill_color((0, 0, 0, 190), 250, 534, 780, 54)
            font.draw(f"选择目标：{t.name}   ←→ 切换   Enter 确认   Esc 返回",
                      26, 330, 546, (255, 240, 160, 255))
        for i, line in enumerate(self.log):
            font.draw(line, 16, 24, eng.ui_h - 150 + i * 22, (220, 220, 200, 255))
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
            font.draw("M 切换模式   1/2/3 速度   R 随机重开   Space 暂停   F 单帧   Esc 退出", 16,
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
            alpha = 255 if u.hp > 0 else 70
            tm.render_texture("head", u.head, x, y, RenderInfo(alpha=alpha), 80, 80)
            tx = x + 86 if u.ally else x - 170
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
            if u.hp <= 0 or u.removed:
                continue
            x = 300 + int(u.progress / 2)
            TextureManager.get_instance().render_texture("head", u.head, x, h - 88,
                                                         RenderInfo(), 56, 56)

    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        if self.phase == "command":
            if e.key == ord("1"):
                self.cmd = 1
                self.targets = self._alive_enemies(self.pending)
                self.target_idx = 0
                self.phase = "target"
            elif e.key == ord("2"):
                if self.pending is not None and self.pending.mp >= 10:
                    self.cmd = 2
                    self.targets = self._alive_enemies(self.pending)
                    self.target_idx = 0
                    self.phase = "target"
            elif e.key == ord("3"):
                self._commit(3)
            elif e.key == ord("t"):
                self.auto = True
                self._commit(1 if random.random() < 0.6 else 2)
            return
        if self.phase == "target":
            if e.key in (events.K_LEFT, events.K_UP):
                self.target_idx = (self.target_idx - 1) % max(1, len(self.targets))
            elif e.key in (events.K_RIGHT, events.K_DOWN):
                self.target_idx = (self.target_idx + 1) % max(1, len(self.targets))
            elif e.key in (events.K_RETURN, events.K_SPACE):
                self._commit(self.cmd)
            elif e.key == events.K_ESCAPE:
                self.phase = "command"
            return
        if e.key == ord("t") and self.action is None and not self.fading:
            self.auto = not self.auto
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
        elif e.key == ord("f"):
            self._step_frame(Engine.get_instance().get_ticks())
        elif e.key == ord("g") and self.action is not None:
            if not self.action["hit_done"]:
                self._apply_hit(self.action, Engine.get_ticks())
            self.action["t"] = self.action["cycle"] - 1
