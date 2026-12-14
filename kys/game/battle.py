"""Quick battle demo: classic turn-based (0) and semi-real-time ATB (1).

Random party vs random enemies, auto actions, so the pacing difference can be
felt immediately. Uses real role/head assets when a save slot is available.
"""
from __future__ import annotations

import random

import pygame

from ..core import events
from ..core.config import GameUtil
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import RenderInfo, TextureManager
from ..framework.scene import Scene

COLS, ROWS = 10, 6
TILE_W, TILE_H = 64, 32


class Unit:
    def __init__(self, name, head, hp, mp, atk, dfs, speed, ally):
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
        self.alive = True
        self.progress = 0.0
        self.pos = (0, 0)


class BattleScene(Scene):
    def __init__(self, mode: int = 0):
        super().__init__()
        self.mode = 1 if mode == 1 else 0
        self.speed_mult = 1.0
        self.units: list[Unit] = []
        self.background = None
        self.log: list[str] = []
        self.floaters: list[list] = []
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

    def on_entrance(self):
        eng = Engine.get_instance()
        self.setup_world(eng.ui_w, eng.ui_h)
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
        except Exception:
            self.save = None

    def _make_unit(self, ally: bool, index: int) -> Unit:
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
        return Unit(name, head, max_hp, mp, atk, dfs, speed, ally)

    def _reset(self):
        allies = [self._make_unit(True, i) for i in range(3)]
        enemies = [self._make_unit(False, i + 3) for i in range(3)]
        self.units = allies + enemies
        ally_slots = [(300, 340), (200, 460), (400, 460)]
        enemy_slots = [(980, 340), (1080, 460), (880, 460)]
        for unit, pos in zip(self.units, ally_slots + enemy_slots):
            unit.pos = pos
        self.log = ["战斗开始：随机队伍 vs 随机敌人"]
        self.floaters = []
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
        if self.mode == 0:
            self._new_round()

    def _cell_pos(self, c: int, r: int):
        return (self.world_w // 2 - 128 + (c - r) * TILE_W, 110 + (c + r) * TILE_H)

    def _bake_background(self):
        surf = pygame.Surface((self.world_w, self.world_h)).convert_alpha()
        surf.fill((18, 22, 28))
        for r in range(ROWS):
            for c in range(COLS):
                x, y = self._cell_pos(c, r)
                pts = [(x, y - TILE_H // 2), (x + TILE_W // 2, y), (x, y + TILE_H // 2), (x - TILE_W // 2, y)]
                color = (44, 54, 48) if (c + r) % 2 == 0 else (38, 47, 42)
                pygame.draw.polygon(surf, color, pts)
                pygame.draw.polygon(surf, (28, 34, 34), pts, 1)
        self.background = surf

    # ---------- classic: one action per living unit per round, ordered by speed ----------
    def _new_round(self):
        living = [u for u in self.units if u.alive]
        self.order = sorted(living, key=lambda u: (-u.speed, -u.atk))
        self.order_idx = 0
        self.round_no += 1
        self.next_action_at = Engine.get_ticks() + 300.0 / self.speed_mult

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
            self._act(unit)
            self.next_action_at = now + 420.0 / self.speed_mult

    # ---------- semi-real: ATB progress, Speed/4 per frame, act at 1000 ----------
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
        self._act(unit)
        self.cooldown = 14.0 / self.speed_mult

    def _act(self, unit: Unit):
        targets = [u for u in self.units if u.alive and u.ally != unit.ally]
        if not targets:
            return
        target = random.choice(targets)
        use_magic = unit.mp >= 10 and random.random() < 0.4
        base = unit.atk + random.randint(0, 8) - target.dfs // 2
        if use_magic:
            unit.mp -= 10
            dmg = max(1, int(max(1, base) * 1.4) + 8)
            text = f"{unit.name} 施展武功 → {target.name} -{dmg}"
        else:
            dmg = max(1, base)
            text = f"{unit.name} 攻击 {target.name} -{dmg}"
        self.acting = unit
        target.hp -= dmg
        self.floaters.append([target.pos[0], target.pos[1] - 40, f"-{dmg}",
                              (255, 120, 120) if target.ally else (255, 220, 120), 900.0])
        self.log.append(text)
        self.log = self.log[-5:]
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
        if self.mode == 0:
            self._update_classic(now)
        else:
            self._update_semi(now, dt)

    def draw(self):
        eng = Engine.get_instance()
        self.begin_world()
        if self.background is not None:
            eng.target.blit(self.background, (0, 0))
        tm = TextureManager.get_instance()
        for u in self.units:
            if not u.alive:
                continue
            x, y = u.pos
            tm.render_texture("head", u.head, x - 36, y - 70, RenderInfo(), 72, 72)
            if self.acting is u:
                eng.fill_color((255, 220, 90, 255), x - 44, y + 8, 88, 3)
            bar_w = 64
            ratio = max(0, min(1, u.hp / max(1, u.max_hp)))
            eng.fill_color((40, 40, 40, 255), x - bar_w // 2, y + 14, bar_w, 6)
            eng.fill_color((90, 210, 90, 255) if u.ally else (220, 80, 80, 255),
                           x - bar_w // 2, y + 14, int(bar_w * ratio), 6)
        self.end_world()

        font = Font.get_instance()
        mode_name = "经典回合制" if self.mode == 0 else "半即时（进度条）"
        Font.get_instance().draw(f"{mode_name}   速度 x{self.speed_mult:g}", 22, 24, 18, (255, 230, 170, 255))
        if self.mode == 0:
            font.draw(f"第 {max(1, self.round_no)} 回合", 20, 24, 50, (220, 220, 220, 255))
        for i, line in enumerate(self.log):
            font.draw(line, 18, 24, 88 + i * 24, (220, 220, 200, 255))
        for u in self.units:
            if not u.alive:
                continue
            font.draw(f"{u.name} {u.hp}/{u.max_hp}", 16, u.pos[0] - 44, u.pos[1] + 24,
                      (200, 255, 200, 255) if u.ally else (255, 200, 200, 255))
        for fx, fy, text, color, ttl in self.floaters:
            font.draw(text, 26, int(fx), int(fy - (900 - ttl) * 0.04), color, 255)
        if self.mode == 1:
            self._draw_atb_bar()
        if self.winner:
            font.draw(self.winner, 40, 560, 330, (255, 230, 120, 255))
            font.draw("R 重新随机   M 切换模式   Esc 退出", 22, 470, 390, (200, 220, 255, 255))
        else:
            font.draw("M 切换模式   1/2/3 速度   R 随机重开   Space 暂停   Esc 退出", 18,
                      24, 694, (180, 220, 255, 255))

    def _draw_atb_bar(self):
        eng = Engine.get_instance()
        w, h = eng.ui_w, eng.ui_h
        eng.fill_color((0, 0, 0, 150), 0, h - 112, w, 112)
        for u in self.units:
            if not u.alive:
                continue
            x = 300 + int(u.progress / 2)
            TextureManager.get_instance().render_texture("head", u.head, x, h - 100,
                                                         RenderInfo(), 64, 64)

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
