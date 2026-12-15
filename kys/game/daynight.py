"""Ported from src/DayNightSystem.cpp and src/Cloud.cpp (presentation subset)."""
from __future__ import annotations

import math
import random

import pygame

from ..core.config import GameUtil
from ..core.engine import Engine


def _mix(a, b, factor: float):
    factor = max(0.0, min(1.0, float(factor)))
    out = [int(a[i] + (b[i] - a[i]) * factor) for i in range(4)]
    return tuple(max(0, min(255, v)) for v in out[:3]) + (255,)


def _smooth(edge0: float, edge1: float, value: float) -> float:
    if edge1 == edge0:
        return 0.0 if value < edge0 else 1.0
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


class DayNightSystem:
    _inst = None

    def __init__(self):
        self.time_of_day = -1.0
        self.previous_ticks = 0.0

    @classmethod
    def get_instance(cls):
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def time_mode(self) -> int:
        try:
            game = GameUtil.get_instance()
            legacy = 0 if game.get_int("game", "dynamic_day_night", 1) != 0 else 1
            return game.get_int("game", "time_mode", legacy)
        except Exception:
            return 1

    def is_dynamic(self) -> bool:
        return self.time_mode() == 0

    def back_run(self):
        now = Engine.get_ticks()
        if not self.is_dynamic():
            self.previous_ticks = now
            return
        if self.time_of_day < 0.0:
            self.time_of_day = random.random()
            self.previous_ticks = now
            return
        elapsed = (now - self.previous_ticks) / 1000.0
        self.previous_ticks = now
        try:
            cycle = GameUtil.get_instance().get_float(
                "game", "day_night_cycle_seconds", 1800.0)
        except Exception:
            cycle = 1800.0
        cycle = max(1.0, cycle)
        self.time_of_day = (self.time_of_day + elapsed / cycle) % 1.0

    def get_time_of_day(self) -> float:
        mode = self.time_mode()
        if mode == 1:
            return 0.5
        if mode == 2:
            return 0.0
        return 0.5 if self.time_of_day < 0.0 else self.time_of_day

    def get_lighting(self, time: float | None = None) -> dict:
        if time is None:
            time = self.get_time_of_day()
        sun_height = math.sin((time - 0.25) * 2.0 * math.pi)
        daylight = _smooth(-0.14, 0.22, sun_height)
        twilight = math.exp(-sun_height * sun_height * 18.0) * (1.0 - daylight * 0.55)
        night = 1.0 - daylight
        night_zenith = (6, 13, 34, 255)
        night_mid = (16, 26, 52, 255)
        night_horizon = (31, 41, 68, 255)
        day_zenith = (54, 107, 169, 255)
        day_mid = (104, 157, 204, 255)
        day_horizon = (176, 208, 228, 255)
        twilight_zenith = (100, 65, 116, 255)
        twilight_mid = (164, 98, 115, 255)
        twilight_horizon = (224, 151, 108, 255)
        sky_zenith = _mix(night_zenith, day_zenith, daylight)
        sky_mid = _mix(night_mid, day_mid, daylight)
        sky_horizon = _mix(night_horizon, day_horizon, daylight)
        sky_zenith = _mix(sky_zenith, twilight_zenith, twilight * 0.65)
        sky_mid = _mix(sky_mid, twilight_mid, twilight * 0.75)
        sky_horizon = _mix(sky_horizon, twilight_horizon, twilight)
        night_ambient = (100, 116, 150, 255)
        day_ambient = (255, 255, 255, 255)
        twilight_ambient = (255, 194, 156, 255)
        ambient = _mix(night_ambient, day_ambient, daylight)
        ambient = _mix(ambient, twilight_ambient, twilight * 0.5)
        sun_inner = _mix((224, 232, 255, 205), (255, 246, 180, 205), daylight)
        sun_outer = _mix((105, 124, 180, 24), (255, 255, 220, 16), daylight)
        sun_outer = _mix(sun_outer, (235, 118, 86, 24), twilight)
        return {
            "ambient": ambient[:3],
            "sky_zenith": sky_zenith[:3],
            "sky_mid": sky_mid[:3],
            "sky_horizon": sky_horizon[:3],
            "sun_inner": sun_inner,
            "sun_outer": sun_outer,
            "sun_azimuth": -math.pi + time * 2.0 * math.pi,
            "sun_elevation": max(-0.12, min(0.52, sun_height * 0.52)),
            "star_alpha": _smooth(0.10, 0.48, night),
        }


_lantern_cache: dict[tuple, pygame.Surface] = {}


def lantern_surface(radius: int, ambient) -> pygame.Surface:
    radius = max(8, int(radius))
    key = (radius, tuple(ambient[:3]))
    cached = _lantern_cache.get(key)
    if cached is not None:
        return cached
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    steps = 24
    darkness = 1.0 - (ambient[0] + ambient[1] + ambient[2]) / (3.0 * 255.0)
    darkness = max(0.0, min(1.0, darkness))
    for i in range(steps, 0, -1):
        t = i / steps
        fringe = max(0.0, 1.0 - t)
        light = fringe * fringe * (3.0 - 2.0 * fringe)
        alpha = int(180 * darkness * t * t)
        if alpha <= 0:
            continue
        pygame.draw.circle(surf, (255, 232, 196, alpha),
                           (radius, radius), int(radius * t))
    _lantern_cache[key] = surf
    return surf


def apply_ambient_and_lantern(target: pygame.Surface, ambient, lamp_pos,
                              radius: int) -> None:
    if ambient[:3] != (255, 255, 255):
        target.fill(ambient[:3], special_flags=pygame.BLEND_RGB_MULT)
        glow = lantern_surface(radius, ambient)
        r = glow.get_width() // 2
        target.blit(glow, (int(lamp_pos[0]) - r, int(lamp_pos[1]) - r),
                    special_flags=pygame.BLEND_RGB_ADD)


def _lround(value: float) -> int:
    return int(math.floor(float(value) + 0.5))


def apply_lantern_scene(target: pygame.Surface, ambient, lamp_pos,
                        radius: int, spacing: int) -> None:
    """Port of Scene::renderLanternScene mesh sampling (per-pixel multiply)."""
    ambient = tuple(int(v) for v in ambient[:3])
    if ambient == (255, 255, 255):
        return
    try:
        import numpy as np
    except Exception:
        apply_ambient_and_lantern(target, ambient, lamp_pos, radius)
        return
    w, h = target.get_size()
    spacing = max(1, int(spacing))
    cols = (w + spacing - 1) // spacing
    rows = (h + spacing - 1) // spacing
    lx, ly = float(lamp_pos[0]), float(lamp_pos[1])
    radius = max(1.0, float(radius))
    warm = (255, 239, 208)
    vx = np.array([min(x * spacing, w) for x in range(cols + 1)], dtype=np.float32)
    vy = np.array([min(y * spacing, h) for y in range(rows + 1)], dtype=np.float32)
    dx = vx[None, :] - lx
    dy = vy[:, None] - ly
    dist = np.sqrt(dx * dx + dy * dy)
    t = np.clip(1.0 - dist / radius, 0.0, 1.0)
    light = t * t * (3.0 - 2.0 * t)
    grid = np.empty((rows + 1, cols + 1, 3), dtype=np.float32)
    for c in range(3):
        base = float(ambient[c])
        grid[..., c] = np.floor(base + (max(base, float(warm[c])) - base) * light + 0.5)
    grid = np.clip(grid, 0.0, 255.0)

    px = np.broadcast_to(np.arange(w, dtype=np.float32)[None, :], (h, w))
    py = np.broadcast_to(np.arange(h, dtype=np.float32)[:, None], (h, w))
    gx = np.clip((px // spacing).astype(np.int32), 0, max(0, cols - 1))
    gy = np.clip((py // spacing).astype(np.int32), 0, max(0, rows - 1))
    x0 = np.minimum(gx * spacing, w).astype(np.float32)
    x1 = np.minimum((gx + 1) * spacing, w).astype(np.float32)
    y0 = np.minimum(gy * spacing, h).astype(np.float32)
    y1 = np.minimum((gy + 1) * spacing, h).astype(np.float32)
    u = np.where(x1 > x0, (px - x0) / np.maximum(1.0, x1 - x0), 0.0)
    v = np.where(y1 > y0, (py - y0) / np.maximum(1.0, y1 - y0), 0.0)
    top = u >= v
    wtl = np.where(top, 1.0 - u, 1.0 - v)
    wtr = np.where(top, u - v, 0.0)
    wbr = np.where(top, v, u)
    wbl = np.where(top, 0.0, v - u)
    c00 = grid[gy, gx]
    c01 = grid[gy, gx + 1]
    c11 = grid[gy + 1, gx + 1]
    c10 = grid[gy + 1, gx]
    color = (wtl[..., None] * c00 + wtr[..., None] * c01
             + wbr[..., None] * c11 + wbl[..., None] * c10)
    try:
        pixels = pygame.surfarray.pixels3d(target)
        rgb = np.asarray(pixels, dtype=np.float32)
        rgb *= color.transpose(1, 0, 2) / 255.0
        pixels[:, :, :] = np.clip(rgb, 0, 255).astype(np.uint8)
        del pixels
    except Exception:
        pass


class Cloud:
    def __init__(self, max_x: int, max_y: int, num_style: int = 4):
        self.max_x = max_x
        self.max_y = max_y
        self.num_style = max(1, num_style)
        self.init_rand()

    def init_rand(self):
        self.x = random.randrange(max(1, self.max_x))
        self.y = random.randrange(max(1, self.max_y))
        self.speed_x = 1 + random.randrange(3)
        self.speed_y = 0
        self.num = random.randrange(self.num_style)
        self.alpha = 64 + random.randrange(192)
        self.color = (random.randrange(256), random.randrange(256),
                      random.randrange(256), 255)

    def flow(self):
        self.x += self.speed_x
        self.y += self.speed_y
        if self.x < 0:
            self.x = self.max_x
        elif self.x > self.max_x:
            self.x = 0
        if self.y < 0:
            self.y = self.max_y
        elif self.y > self.max_y:
            self.y = 0


class CloudGroup:
    def __init__(self, count: int, max_x: int, max_y: int):
        self.max_x = max(1, max_x)
        self.max_y = max(1, max_y)
        self.clouds = [Cloud(max_x, max_y) for _ in range(max(0, count))]

    def flow(self):
        for cloud in self.clouds:
            cloud.flow()

    def draw(self, target, man_x: int, man_y: int, tile_w: int, tile_h: int,
             center_x: int, center_y: int, texture_manager):
        if not self.clouds:
            return
        for cloud in self.clouds:
            sx = cloud.x - (-man_y * tile_w + man_x * tile_w + self.max_x // 2 - center_x)
            sy = cloud.y - (man_y * tile_h + man_x * tile_h + tile_h - center_y)
            if sx < -256 or sy < -256 or sx > target.get_width() or sy > target.get_height():
                continue
            tex = texture_manager.get_texture("cloud", cloud.num)
            if tex is None:
                continue
            from ..core.textures import RenderInfo

            info = RenderInfo(c=cloud.color, alpha=cloud.alpha)
            info.color_v = [cloud.color] * 4
            info.brightness_v = [1.0, 0, 0, 0]
            texture_manager.render_texture(tex, int(sx), int(sy), info)
