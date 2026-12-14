"""Ported from src/ParticleSystem.h/.cpp and src/ParticleExample.h/.cpp.

State is stored in numpy arrays so thousands of particles stay cheap.
"""
from __future__ import annotations

import math

import numpy as np

from ..core.engine import Engine
from ..core.textures import TextureManager
from .node import RunNode

DURATION_INFINITY = -1
START_SIZE_EQUAL_TO_END_SIZE = -1
START_RADIUS_EQUAL_TO_END_RADIUS = -1

_FIELDS = (
    "posx", "posy", "startPosX", "startPosY",
    "colorR", "colorG", "colorB", "colorA",
    "deltaColorR", "deltaColorG", "deltaColorB", "deltaColorA",
    "size", "deltaSize", "rotation", "deltaRotation", "ttl",
    "dirX", "dirY", "radialAccel", "tangentialAccel",
    "pangle", "degreesPerSecond", "pradius", "deltaRadius",
)


def _m11(n):
    return np.random.uniform(-1.0, 1.0, n).astype(np.float32)


def _clamp01(a):
    return np.clip(a, 0.0, 1.0)


class Color4F:
    __slots__ = ("r", "g", "b", "a")

    def __init__(self, r=0.0, g=0.0, b=0.0, a=0.0):
        self.r = r
        self.g = g
        self.b = b
        self.a = a


class ParticleSystem(RunNode):
    GRAVITY = 0
    RADIUS = 1

    def __init__(self):
        super().__init__()
        self.path_ = "title"
        self.num_ = 201
        self.total_particles = 0
        self.particle_count = 0
        self.is_active = False
        self.paused = False
        self.elapsed = 0.0
        self.duration = 0.0
        self.emit_counter = 0.0
        self.emission_rate = 0.0
        self.emitter_mode = ParticleSystem.GRAVITY
        self.source_position = (0.0, 0.0)
        self.pos_var = (0.0, 0.0)
        self.life = 0.0
        self.life_var = 0.0
        self.angle = 0.0
        self.angle_var = 0.0
        self.start_size = 0.0
        self.start_size_var = 0.0
        self.end_size = 0.0
        self.end_size_var = 0.0
        self.start_color = Color4F()
        self.start_color_var = Color4F()
        self.end_color = Color4F()
        self.end_color_var = Color4F()
        self.start_spin = 0.0
        self.start_spin_var = 0.0
        self.end_spin = 0.0
        self.end_spin_var = 0.0
        self.gravity = (0.0, 0.0)
        self.speed = 0.0
        self.speed_var = 0.0
        self.radial_accel = 0.0
        self.radial_accel_var = 0.0
        self.tangential_accel = 0.0
        self.tangential_accel_var = 0.0
        self.rotation_is_dir = False
        self.start_radius = 0.0
        self.start_radius_var = 0.0
        self.end_radius = 0.0
        self.end_radius_var = 0.0
        self.rotate_per_second = 0.0
        self.rotate_per_second_var = 0.0
        self.y_coord_flipped = 1
        self.auto_remove_on_finish = False
        self._lut = {}
        self._lut_tex = None
        self._alloc(0)
        self.stop_system()

    def _alloc(self, n: int):
        n = max(0, int(n))
        old_count = getattr(self, "particle_count", 0)
        old = {}
        if hasattr(self, "posx"):
            for name in _FIELDS:
                old[name] = getattr(self, name)
        for name in _FIELDS:
            arr = np.zeros(n, dtype=np.float32)
            if name in old and old_count > 0:
                m = min(n, len(old[name]), old_count)
                arr[:m] = old[name][:m]
            setattr(self, name, arr)

    def set_texture(self, path: str, num: int):
        self.path_ = path
        self.num_ = num
        self._lut_tex = None

    def init_with_total_particles(self, n: int):
        self.total_particles = n
        self.is_active = True
        self.emitter_mode = ParticleSystem.GRAVITY
        self.auto_remove_on_finish = False
        self.reset_total_particles(n)

    def reset_total_particles(self, n: int):
        if n > len(self.ttl):
            self._alloc(n)

    def set_total_particles(self, n: int):
        n = max(0, int(n))
        self.reset_total_particles(n)
        self.total_particles = n
        if self.particle_count > n:
            self.particle_count = n

    def set_pos_var(self, v):
        self.pos_var = (float(v[0]), float(v[1]))

    def set_source_position(self, v):
        self.source_position = (float(v[0]), float(v[1]))

    def set_gravity(self, v):
        self.gravity = (float(v[0]), float(v[1]))

    def set_emission_rate(self, rate: float):
        self.emission_rate = rate

    def set_duration(self, duration: float):
        self.duration = duration

    def set_emitter_mode(self, mode: int):
        self.emitter_mode = mode

    def set_speed(self, speed: float):
        self.speed = speed

    def set_speed_var(self, speed_var: float):
        self.speed_var = speed_var

    def set_radial_accel(self, v: float):
        self.radial_accel = v

    def set_radial_accel_var(self, v: float):
        self.radial_accel_var = v

    def set_tangential_accel(self, v: float):
        self.tangential_accel = v

    def set_tangential_accel_var(self, v: float):
        self.tangential_accel_var = v

    def set_rotation_is_dir(self, v: bool):
        self.rotation_is_dir = v

    def set_life(self, v: float):
        self.life = v

    def set_life_var(self, v: float):
        self.life_var = v

    def set_angle(self, v: float):
        self.angle = v

    def set_angle_var(self, v: float):
        self.angle_var = v

    def set_start_size(self, v: float):
        self.start_size = v

    def set_start_size_var(self, v: float):
        self.start_size_var = v

    def set_end_size(self, v: float):
        self.end_size = v

    def set_end_size_var(self, v: float):
        self.end_size_var = v

    def set_start_color(self, c: Color4F):
        self.start_color = c

    def set_start_color_var(self, c: Color4F):
        self.start_color_var = c

    def set_end_color(self, c: Color4F):
        self.end_color = c

    def set_end_color_var(self, c: Color4F):
        self.end_color_var = c

    def set_start_spin(self, v: float):
        self.start_spin = v

    def set_start_spin_var(self, v: float):
        self.start_spin_var = v

    def set_end_spin(self, v: float):
        self.end_spin = v

    def set_end_spin_var(self, v: float):
        self.end_spin_var = v

    def stop_system(self):
        self.is_active = False
        self.elapsed = self.duration
        self.emit_counter = 0.0

    def reset_system(self):
        self.is_active = True
        self.elapsed = 0.0

    def is_full(self) -> bool:
        return self.particle_count == self.total_particles

    def pause_emissions(self):
        self.paused = True

    def resume_emissions(self):
        self.paused = False

    def add_particles(self, count: int):
        if self.paused or count <= 0:
            return
        start = self.particle_count
        end = min(self.total_particles, start + count)
        k = end - start
        if k <= 0:
            return
        idx = slice(start, end)
        r = _m11(k)
        self.ttl[idx] = np.maximum(0.0, self.life + self.life_var * r)
        self.posx[idx] = self.source_position[0] + self.pos_var[0] * _m11(k)
        self.posy[idx] = self.source_position[1] + self.pos_var[1] * _m11(k)

        sc, scv = self.start_color, self.start_color_var
        ec, ecv = self.end_color, self.end_color_var
        self.colorR[idx] = _clamp01(sc.r + scv.r * _m11(k))
        self.colorG[idx] = _clamp01(sc.g + scv.g * _m11(k))
        self.colorB[idx] = _clamp01(sc.b + scv.b * _m11(k))
        self.colorA[idx] = _clamp01(sc.a + scv.a * _m11(k))
        er = _clamp01(ec.r + ecv.r * _m11(k))
        eg = _clamp01(ec.g + ecv.g * _m11(k))
        eb = _clamp01(ec.b + ecv.b * _m11(k))
        ea = _clamp01(ec.a + ecv.a * _m11(k))
        ttl = np.maximum(self.ttl[idx], 1e-6)
        self.deltaColorR[idx] = (er - self.colorR[idx]) / ttl
        self.deltaColorG[idx] = (eg - self.colorG[idx]) / ttl
        self.deltaColorB[idx] = (eb - self.colorB[idx]) / ttl
        self.deltaColorA[idx] = (ea - self.colorA[idx]) / ttl

        self.size[idx] = np.maximum(0.0, self.start_size + self.start_size_var * _m11(k))
        if self.end_size != START_SIZE_EQUAL_TO_END_SIZE:
            end_size = np.maximum(0.0, self.end_size + self.end_size_var * _m11(k))
            self.deltaSize[idx] = (end_size - self.size[idx]) / ttl
        else:
            self.deltaSize[idx] = 0.0

        self.rotation[idx] = self.start_spin + self.start_spin_var * _m11(k)
        end_spin = self.end_spin + self.end_spin_var * _m11(k)
        self.deltaRotation[idx] = (end_spin - self.rotation[idx]) / ttl

        self.startPosX[idx] = float(self.x_)
        self.startPosY[idx] = float(self.y_)

        if self.emitter_mode == ParticleSystem.GRAVITY:
            self.radialAccel[idx] = self.radial_accel + self.radial_accel_var * _m11(k)
            self.tangentialAccel[idx] = self.tangential_accel + self.tangential_accel_var * _m11(k)
            a = np.radians(self.angle + self.angle_var * _m11(k))
            s = self.speed + self.speed_var * _m11(k)
            self.dirX[idx] = np.cos(a) * s
            self.dirY[idx] = np.sin(a) * s
            if self.rotation_is_dir:
                self.rotation[idx] = -np.degrees(np.arctan2(self.dirY[idx], self.dirX[idx]))
        else:
            self.pradius[idx] = self.start_radius + self.start_radius_var * _m11(k)
            self.pangle[idx] = np.radians(self.angle + self.angle_var * _m11(k))
            self.degreesPerSecond[idx] = np.radians(
                self.rotate_per_second + self.rotate_per_second_var * _m11(k))
            if self.end_radius == START_RADIUS_EQUAL_TO_END_RADIUS:
                self.deltaRadius[idx] = 0.0
            else:
                end_r = self.end_radius + self.end_radius_var * _m11(k)
                self.deltaRadius[idx] = (end_r - self.pradius[idx]) / ttl

        self.particle_count = end

    def update(self, dt: float = 1.0 / 25):
        if self.is_active and self.emission_rate:
            rate = 1.0 / self.emission_rate
            if self.particle_count < self.total_particles:
                self.emit_counter += dt
                if self.emit_counter < 0:
                    self.emit_counter = 0.0
            emit_count = int(min(float(self.total_particles - self.particle_count),
                                 self.emit_counter / rate))
            self.add_particles(emit_count)
            self.emit_counter -= rate * emit_count
            self.elapsed += dt
            if self.elapsed < 0:
                self.elapsed = 0.0
            if self.duration != DURATION_INFINITY and self.duration < self.elapsed:
                self.stop_system()

        count = self.particle_count
        if count <= 0:
            return
        idx = slice(0, count)
        self.ttl[idx] -= dt

        alive = self.ttl[idx] > 0
        if not alive.all():
            keep = np.nonzero(alive)[0]
            count = len(keep)
            for name in _FIELDS:
                arr = getattr(self, name)
                arr[:count] = arr[keep]
            self.particle_count = count
            if count <= 0:
                return
            idx = slice(0, count)

        if self.emitter_mode == ParticleSystem.GRAVITY:
            px = self.posx[idx]
            py = self.posy[idx]
            length = np.hypot(px, py)
            length[length == 0] = 1.0
            rx = px / length
            ry = py / length
            tx = ry
            ty = rx
            rad = self.radialAccel[idx]
            tan = self.tangentialAccel[idx]
            rx = rx * rad
            ry = ry * rad
            tx = tx * -tan
            ty = ty * tan
            gx, gy = self.gravity
            self.dirX[idx] += (rx + tx + gx) * dt
            self.dirY[idx] += (ry + ty + gy) * dt
            self.posx[idx] += self.dirX[idx] * dt * self.y_coord_flipped
            self.posy[idx] += self.dirY[idx] * dt * self.y_coord_flipped
        else:
            self.pangle[idx] += self.degreesPerSecond[idx] * dt
            self.pradius[idx] += self.deltaRadius[idx] * dt
            self.posx[idx] = -np.cos(self.pangle[idx]) * self.pradius[idx]
            self.posy[idx] = -np.sin(self.pangle[idx]) * self.pradius[idx] * self.y_coord_flipped

        self.colorR[idx] += self.deltaColorR[idx] * dt
        self.colorG[idx] += self.deltaColorG[idx] * dt
        self.colorB[idx] += self.deltaColorB[idx] * dt
        self.colorA[idx] += self.deltaColorA[idx] * dt
        self.size[idx] = np.maximum(0.0, self.size[idx] + self.deltaSize[idx] * dt)
        self.rotation[idx] += self.deltaRotation[idx] * dt

    def draw(self):
        tex = TextureManager.get_instance().get_texture(self.path_, self.num_)
        if tex is None:
            return
        tex.load()
        surf = tex.tex[0]
        if surf is None:
            return
        eng = Engine.get_instance()
        from ..core import uirenderer

        if eng.get_render_target() is eng.get_main_texture():
            uirenderer.UIRenderer.get_instance().flush_to_main()
        count = self.particle_count
        if count > 0:
            idx = slice(0, count)
            size = self.size[idx]
            xs = (self.posx[idx] + self.startPosX[idx] - size * 0.5).astype(np.int32).tolist()
            ys = (self.posy[idx] + self.startPosY[idx] - size * 0.5).astype(np.int32).tolist()
            sizes = size.astype(np.int32).tolist()
            rot = self.rotation[idx].astype(np.int32).tolist()
            cr = np.clip(self.colorR[idx] * 255, 0, 255).astype(np.uint8).tolist()
            cg = np.clip(self.colorG[idx] * 255, 0, 255).astype(np.uint8).tolist()
            cb = np.clip(self.colorB[idx] * 255, 0, 255).astype(np.uint8).tolist()
            ca = np.clip(self.colorA[idx] * 255, 0, 255).astype(np.uint8).tolist()
            if self._lut_tex is not surf:
                self._lut = {}
                self._lut_tex = surf
            lut = self._lut
            prepare = eng.prepared_surface
            dx = int(tex.logical_dx)
            dy = int(tex.logical_dy)
            items = []
            append = items.append
            for i in range(count):
                s = sizes[i]
                if s <= 0 or ca[i] == 0:
                    continue
                key = (s, cr[i] >> 3, cg[i] >> 3, cb[i] >> 3, ca[i] >> 3, rot[i])
                part = lut.get(key)
                if part is None:
                    part = prepare(surf, (cr[i], cg[i], cb[i]), ca[i], s, s, rot[i])
                    lut[key] = part
                    if len(lut) > 4096:
                        lut.clear()
                append((part, (xs[i] - dx, ys[i] - dy)))
            if items:
                target = eng.target if eng.target is not None else eng.window
                target.blits(items, doreturn=False)
                eng.render_times += len(items)
        self.update()


class ParticleExample(ParticleSystem):
    NONE = 0
    FIRE = 1
    FIRE_WORK = 2
    SUN = 3
    GALAXY = 4
    FLOWER = 5
    METEOR = 6
    SPIRAL = 7
    EXPLOSION = 8
    SMOKE = 9
    SNOW = 10
    RAIN = 11

    def __init__(self, style: int = 0):
        super().__init__()
        self.style_ = ParticleExample.NONE
        if style:
            self.set_style(style)

    def set_style(self, style: int):
        if self.style_ == style:
            return
        self.style_ = style
        if style == ParticleExample.NONE:
            self.stop_system()
            return
        if style == ParticleExample.FIRE:
            self.init_with_total_particles(250)
            self.duration = DURATION_INFINITY
            self.emitter_mode = ParticleSystem.GRAVITY
            self.gravity = (0, 0)
            self.radial_accel = 0
            self.radial_accel_var = 0
            self.speed = -60
            self.speed_var = 20
            self.angle = 90
            self.angle_var = 10
            self.life = 3
            self.life_var = 0.25
            self.start_size = 54.0
            self.start_size_var = 10.0
            self.end_size = START_SIZE_EQUAL_TO_END_SIZE
            self.emission_rate = self.total_particles / self.life
            self.start_color = Color4F(0.76, 0.25, 0.12, 1.0)
            self.end_color = Color4F(0.0, 0.0, 0.0, 0.0)
            self.pos_var = (40.0, 20.0)
        elif style == ParticleExample.RAIN:
            self.init_with_total_particles(1000)
            self.duration = DURATION_INFINITY
            self.emitter_mode = ParticleSystem.GRAVITY
            self.gravity = (10, 10)
            self.radial_accel = 0
            self.radial_accel_var = 1
            self.tangential_accel = 0
            self.tangential_accel_var = 1
            self.speed = -130
            self.speed_var = 30
            self.angle = -90
            self.angle_var = 5
            self.life = 4.5
            self.life_var = 0
            self.start_size = 4.0
            self.start_size_var = 2.0
            self.end_size = START_SIZE_EQUAL_TO_END_SIZE
            self.emission_rate = 20
            self.start_color = Color4F(0.7, 0.8, 1.0, 1.0)
            self.end_color = Color4F(0.7, 0.8, 1.0, 0.5)
            self.pos_var = (1.0 * self.x_, 0.0)
        elif style == ParticleExample.SNOW:
            self.init_with_total_particles(700)
            self.duration = DURATION_INFINITY
            self.emitter_mode = ParticleSystem.GRAVITY
            self.gravity = (0, 1)
            self.speed = -5
            self.speed_var = 1
            self.radial_accel = 0
            self.radial_accel_var = 1
            self.tangential_accel = 0
            self.tangential_accel_var = 1
            self.angle = -90
            self.angle_var = 5
            self.life = 45
            self.life_var = 15
            self.start_size = 10.0
            self.start_size_var = 5.0
            self.end_size = START_SIZE_EQUAL_TO_END_SIZE
            self.emission_rate = 10
            self.start_color = Color4F(1.0, 1.0, 1.0, 1.0)
            self.end_color = Color4F(1.0, 1.0, 1.0, 0.0)
            self.pos_var = (1.0 * self.x_, 0.0)
        elif style == ParticleExample.EXPLOSION:
            self.init_with_total_particles(700)
            self.duration = 0.1
            self.emitter_mode = ParticleSystem.GRAVITY
            self.gravity = (0, 0)
            self.speed = -70
            self.speed_var = 40
            self.angle = 90
            self.angle_var = 360
            self.life = 5.0
            self.life_var = 2
            self.start_size = 15.0
            self.start_size_var = 10.0
            self.end_size = START_SIZE_EQUAL_TO_END_SIZE
            self.emission_rate = self.total_particles / self.duration
            self.start_color = Color4F(0.7, 0.1, 0.2, 1.0)
            self.start_color_var = Color4F(0.5, 0.5, 0.5, 0.0)
            self.end_color = Color4F(0.5, 0.5, 0.5, 0.0)
            self.end_color_var = Color4F(0.5, 0.5, 0.5, 0.0)
            self.pos_var = (0, 0)
        else:
            self.stop_system()
