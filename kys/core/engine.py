"""Ported from src/Engine.h, src/Engine.cpp (rendering and window subset)."""
from __future__ import annotations

import os

import pygame


class Tex:
    __slots__ = ("surf", "color", "alpha", "blend")

    def __init__(self, surf: pygame.Surface):
        self.surf = surf
        self.color = (255, 255, 255)
        self.alpha = 255
        self.blend = 0

    def get_size(self):
        return self.surf.get_size()


class Engine:
    _inst: "Engine | None" = None

    def __init__(self):
        self.inited = False
        self.window = None
        self.main_surface = None
        self.target = None
        self.ui_w = 1280
        self.ui_h = 720
        self.base_ui_w = 1280
        self.base_ui_h = 720
        self.keep_ratio = True
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.ratio_x = 1.0
        self.ratio_y = 1.0
        self.tex_map: dict[str, Tex] = {}
        self.render_times = 0
        self.frame = 0
        self.shot_path = None
        self.shot_after = 0
        self.shot_done = False
        self.stop = False
        self.title = ""
        self.texture_top_left_highlight = True
        self._light_cache: dict[tuple, tuple] = {}

    @classmethod
    def get_instance(cls) -> "Engine":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def init(self, ui_w: int = 1280, ui_h: int = 720, title: str = "",
             fullscreen: int = 0) -> int:
        if self.inited:
            return 0
        self.inited = True
        self.set_ui_size(ui_w, ui_h)
        self.title = title
        try:
            from .config import GameUtil

            self.texture_top_left_highlight = GameUtil.get_instance().get_int(
                "game", "texture_top_left_highlight", 1) != 0
        except Exception:
            self.texture_top_left_highlight = True
        if os.name == "nt":
            try:
                import ctypes

                ctypes.windll.winmm.timeBeginPeriod(1)
            except Exception:
                pass
        pygame.display.init()
        pygame.font.init()
        flags = pygame.RESIZABLE
        if fullscreen:
            flags |= pygame.FULLSCREEN
        self.window = pygame.display.set_mode((ui_w, ui_h), flags)
        pygame.display.set_caption(title)
        self.main_surface = pygame.Surface((ui_w, ui_h)).convert()
        self.main_surface.fill((0, 0, 0))
        self.target = self.main_surface
        self.update_present_rect()
        self.clock = pygame.time.Clock()
        return 0

    def frame_sleep(self, fps: float = 60.0):
        if getattr(self, "clock", None) is None:
            self.clock = pygame.time.Clock()
        self.clock.tick(fps)

    def set_ui_size(self, w: int, h: int):
        self.ui_w = w
        self.ui_h = h
        self.base_ui_w = w
        self.base_ui_h = h

    def get_ui_size(self):
        return self.ui_w, self.ui_h

    def get_main_texture(self):
        return self.main_surface

    def set_fullscreen(self, fullscreen: bool):
        self.fullscreen = bool(fullscreen)
        if not self.inited or self.window is None:
            return
        try:
            flags = pygame.RESIZABLE | (pygame.FULLSCREEN if fullscreen else 0)
            self.window = pygame.display.set_mode((self.ui_w, self.ui_h), flags)
        except Exception:
            pass

    def setFullScreen(self, fullscreen: bool):
        self.set_fullscreen(fullscreen)

    def set_texture_top_left_highlight_enabled(self, enabled: bool):
        self.texture_top_left_highlight = bool(enabled)

    def setTextureTopLeftHighlightEnabled(self, enabled: bool):
        self.set_texture_top_left_highlight_enabled(enabled)

    def set_render_target(self, target):
        if isinstance(target, str):
            target = self.tex_map[target].surf
        self.target = target

    def get_render_target(self):
        return self.target

    def set_render_main_texture(self):
        self.target = self.main_surface

    def reset_render_target(self):
        self.target = None

    def create_assist_texture(self, name: str, w: int, h: int):
        self.tex_map[name] = Tex(pygame.Surface((max(1, w), max(1, h))).convert())

    def ensure_assist_texture(self, name: str, w: int, h: int):
        t = self.tex_map.get(name)
        if t is None or t.surf.get_size() != (max(1, w), max(1, h)):
            self.create_assist_texture(name, w, h)

    def render_texture_to_main(self, name: str, w: int = -1, h: int = -1):
        self.set_render_target(self.main_surface)
        t = self.tex_map.get(name)
        if t is None:
            return
        if w < 0:
            w = t.surf.get_width()
        if h < 0:
            h = t.surf.get_height()
        self.render_texture(t, 0, 0, w, h, cache=False)
        self.set_render_main_texture()

    def get_texture(self, name: str):
        t = self.tex_map.get(name)
        return t.surf if t else None

    def get_texture_size(self, t) -> tuple[int, int]:
        if t is None:
            return 0, 0
        if isinstance(t, Tex):
            return t.get_size()
        return t.get_size()

    def load_image(self, filename: str, as_white: int = 0):
        try:
            surf = pygame.image.load(filename)
        except Exception:
            return None
        return self._wrap(surf, as_white)

    def load_image_from_memory(self, content: bytes, as_white: int = 0):
        import io

        try:
            surf = pygame.image.load(io.BytesIO(content))
        except Exception:
            return None
        return self._wrap(surf, as_white)

    @staticmethod
    def _wrap(surf: pygame.Surface, as_white: int = 0) -> Tex:
        if surf.get_alpha() is not None or surf.get_flags() & pygame.SRCALPHA:
            surf = surf.convert_alpha()
        else:
            surf = surf.convert()
        if as_white:
            white = surf.copy()
            white.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGB_MAX)
            surf = white
        return Tex(surf)

    @staticmethod
    def to_white(surf: pygame.Surface) -> pygame.Surface:
        out = surf.copy()
        out.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGB_MAX)
        return out

    def set_color(self, tex, c):
        if isinstance(tex, Tex):
            tex.color = (c[0], c[1], c[2])
            tex.alpha = c[3]
        else:
            self._raw_color[id(tex)] = (c[0], c[1], c[2], c[3])

    _raw_color: dict[int, tuple] = {}

    def set_texture_alpha_mod(self, tex, alpha: int):
        if isinstance(tex, Tex):
            tex.alpha = alpha
        else:
            cur = self._raw_color.get(id(tex), (255, 255, 255, 255))
            self._raw_color[id(tex)] = (cur[0], cur[1], cur[2], alpha)

    def set_texture_blend_mode(self, tex, mode: int = 0):
        if isinstance(tex, Tex):
            tex.blend = mode

    def _prepare(self, tex):
        if isinstance(tex, Tex):
            surf, color, alpha = tex.surf, tex.color, tex.alpha
        else:
            surf = tex
            raw = self._raw_color.get(id(tex), (255, 255, 255, 255))
            color, alpha = raw[:3], raw[3]
        if color != (255, 255, 255) or alpha != 255:
            surf = surf.copy()
            if color != (255, 255, 255):
                surf.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGB_MULT)
            if alpha != 255:
                surf.set_alpha(alpha)
        return surf

    _texture_cache: dict[tuple, pygame.Surface] = {}

    _dynamic_cache: dict[tuple, pygame.Surface] = {}

    def prepared_surface(self, surf, color=(255, 255, 255), alpha: int = 255,
                         w: int = -1, h: int = -1, angle: float = 0,
                         cache: bool = True) -> pygame.Surface:
        if isinstance(surf, Tex):
            surf = surf.surf
        if w is None or w < 0:
            w = surf.get_width()
        if h is None or h < 0:
            h = surf.get_height()
        w = max(1, int(w))
        h = max(1, int(h))
        if not cache:
            if color == (255, 255, 255) and alpha == 255 and not angle:
                if surf.get_size() == (w, h):
                    return surf
                key = (id(surf), w, h)
                out = self._dynamic_cache.get(key)
                if out is None:
                    flags = pygame.SRCALPHA if surf.get_flags() & pygame.SRCALPHA else 0
                    out = pygame.Surface((w, h), flags).convert()
                    if len(self._dynamic_cache) > 64:
                        self._dynamic_cache.clear()
                    self._dynamic_cache[key] = out
                try:
                    pygame.transform.smoothscale(surf, (w, h), out)
                except TypeError:
                    out = pygame.transform.smoothscale(surf, (w, h))
                return out
            out = surf
            if color != (255, 255, 255) or alpha != 255:
                out = out.copy()
                if color != (255, 255, 255):
                    out.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGB_MULT)
                if alpha != 255:
                    out.set_alpha(alpha)
            if out.get_size() != (w, h):
                out = pygame.transform.smoothscale(out, (w, h))
            if angle:
                out = pygame.transform.rotate(out, -angle)
            return out
        key = (id(surf), color[0] & 0xF8, color[1] & 0xF8, color[2] & 0xF8,
               alpha & 0xF8, w, h, int(angle))
        out = self._texture_cache.get(key)
        if out is None:
            out = surf
            if color != (255, 255, 255) or alpha != 255:
                out = out.copy()
                if color != (255, 255, 255):
                    out.fill((color[0], color[1], color[2], 255), special_flags=pygame.BLEND_RGB_MULT)
                if alpha != 255:
                    out.set_alpha(alpha)
            if out.get_size() != (w, h):
                out = pygame.transform.smoothscale(out, (w, h))
            if angle:
                out = pygame.transform.rotate(out, -angle)
            self._texture_cache[key] = out
            if len(self._texture_cache) > 8000:
                self._texture_cache.clear()
        return out

    def render_texture(self, t, x=None, y=None, w=None, h=None, angle: float = 0,
                       in_present: int = 0, cache: bool = True):
        if t is None:
            return
        if isinstance(t, Tex):
            surf, color, alpha = t.surf, t.color, t.alpha
        else:
            surf = t
            raw = self._raw_color.get(id(t), (255, 255, 255, 255))
            color, alpha = raw[:3], raw[3]
        target = self.target if self.target is not None else self.window
        if x is None:
            dst = self.rect
        else:
            if in_present == 1:
                x += self.rect.x
                y += self.rect.y
            sw, sh = surf.get_size()
            if w is None or w < 0:
                w = sw
            if h is None or h < 0:
                h = sh
            dst = pygame.Rect(int(x), int(y), max(1, int(w)), max(1, int(h)))
        out = self.prepared_surface(surf, color, alpha, dst.w, dst.h, angle, cache)
        if angle:
            dst = out.get_rect(center=dst.center)
        flags = pygame.BLEND_RGB_ADD if (isinstance(t, Tex) and t.blend == 3) else 0
        target.blit(out, dst.topleft, special_flags=flags)
        self.render_times += 1

    @staticmethod
    def _surface_from_rgb(rgb, alpha=None) -> pygame.Surface:
        import numpy as np

        h, w = rgb.shape[0], rgb.shape[1]
        surf = pygame.Surface((w, h), pygame.SRCALPHA if alpha is not None else 0)
        try:
            px = pygame.surfarray.pixels3d(surf)
            px[:, :, :] = np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2)
            del px
            if alpha is not None:
                pa = pygame.surfarray.pixels_alpha(surf)
                pa[:, :] = np.clip(alpha, 0, 255).astype(np.uint8).T
                del pa
        except Exception:
            surf.fill((0, 0, 0))
        return surf

    @staticmethod
    def _interp_vertex_colors(colors, w: int, h: int):
        import numpy as np

        u = np.broadcast_to(np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :], (h, w))
        v = np.broadcast_to(np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None], (h, w))
        cs = []
        for i in range(4):
            if i < len(colors):
                c = colors[i]
                cs.append(np.array((c[0], c[1], c[2],
                                    c[3] if len(c) > 3 else 255), dtype=np.float32))
            else:
                cs.append(np.array((255, 255, 255, 255), dtype=np.float32))
        top = u >= v
        wtl = np.where(top, 1.0 - u, 1.0 - v)
        wtr = np.where(top, u - v, 0.0)
        wbr = np.where(top, v, u)
        wbl = np.where(top, 0.0, v - u)
        return (wtl[..., None] * cs[0] + wtr[..., None] * cs[1]
                + wbr[..., None] * cs[2] + wbl[..., None] * cs[3])

    def _light_layers(self, surf: pygame.Surface, colors, brightness_v, w: int, h: int,
                      alpha_scale: float):
        import numpy as np

        ckey = tuple(tuple(c) for c in colors[:4])
        bkey = tuple(brightness_v[:4]) if brightness_v else ()
        key = (id(surf), int(w), int(h), ckey, bkey,
               bool(self.texture_top_left_highlight), round(alpha_scale, 4))
        cached = self._light_cache.get(key)
        if cached is not None:
            return cached
        src = surf
        if src.get_size() != (w, h):
            src = pygame.transform.smoothscale(src, (w, h))
        arr3 = pygame.surfarray.pixels3d(src)
        rgb = np.transpose(np.array(arr3, dtype=np.float32), (1, 0, 2))
        del arr3
        if src.get_flags() & pygame.SRCALPHA:
            al = pygame.surfarray.pixels_alpha(src)
            alpha = np.transpose(np.array(al, dtype=np.float32))
            del al
        else:
            alpha = np.full((h, w), 255.0, dtype=np.float32)
        interp = self._interp_vertex_colors(colors, w, h)
        crgb = interp[..., :3] / 255.0
        ca = interp[..., 3] / 255.0
        base_rgb = rgb * crgb
        base_alpha = alpha * ca * float(alpha_scale)
        base_surf = self._surface_from_rgb(base_rgb, base_alpha)
        add_layers = []
        if brightness_v:
            b = [0.0, 0.0, 0.0, 0.0]
            for i in range(4):
                if i < len(brightness_v):
                    b[i] = max(0.0, float(brightness_v[i]))
            if not self.texture_top_left_highlight:
                b[0] = 0.0
            max_b = max(b)
            full = int(max_b)
            remain = max_b - full
            passes = [float(p) for p in range(full)]
            if remain > 0.0:
                passes.append(float(full))
            for pass_base in passes:
                ks = []
                for i in range(4):
                    k = max(0.0, min(1.0, b[i] - pass_base))
                    ks.append((255.0 * k, 255.0 * k, 255.0 * k, 255.0))
                kinterp = self._interp_vertex_colors(ks, w, h)
                k = kinterp[..., 0] / 255.0
                add_rgb = rgb * k[..., None] * (alpha[..., None] / 255.0) * float(alpha_scale)
                add_layers.append(self._surface_from_rgb(add_rgb, None))
        out = (base_surf, add_layers)
        if len(self._light_cache) > 2048:
            self._light_cache.clear()
        self._light_cache[key] = out
        return out

    def render_texture_light(self, t, rect0, rect1, colors, brightness_v=None, angle: float = 0):
        if not colors:
            self.render_texture(t, *rect1)
            return
        if t is None:
            return
        if isinstance(t, Tex):
            surf = t.surf
            alpha_scale = max(0.0, min(1.0, t.alpha / 255.0))
        else:
            surf = t
            alpha_scale = 1.0
        x, y, w, h = rect1
        if w is None or w < 0:
            w = surf.get_width()
        if h is None or h < 0:
            h = surf.get_height()
        w, h = max(1, int(w)), max(1, int(h))
        source = surf
        if rect0 is not None:
            rx, ry, rw, rh = rect0
            source = surf.subsurface(pygame.Rect(int(rx), int(ry),
                                                 max(1, int(rw)), max(1, int(rh)))).copy()
        if not brightness_v and len(colors) >= 4 and alpha_scale >= 0.999:
            normalized = []
            opaque = True
            for c in colors[:4]:
                alpha = int(c[3]) if len(c) > 3 else 255
                if alpha != 255:
                    opaque = False
                    break
                normalized.append((int(c[0]), int(c[1]), int(c[2])))
            if opaque:
                work = source.copy() if source.get_size() == (w, h) \
                    else pygame.transform.smoothscale(source, (w, h))
                tree = pygame.Surface((2, 2))
                tree.set_at((0, 0), normalized[0])
                tree.set_at((1, 0), normalized[1])
                tree.set_at((1, 1), normalized[2])
                tree.set_at((0, 1), normalized[3])
                mask = tree if (w, h) == (2, 2) else pygame.transform.smoothscale(tree, (w, h))
                work.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
                target = self.target if self.target is not None else self.window
                if angle:
                    work = pygame.transform.rotate(work, -angle)
                    dest = work.get_rect(center=(int(x) + w // 2, int(y) + h // 2))
                    target.blit(work, dest)
                else:
                    target.blit(work, (int(x), int(y)))
                self.render_times += 1
                return
        base, adds = self._light_layers(source, colors, brightness_v, w, h, alpha_scale)
        target = self.target if self.target is not None else self.window
        if angle:
            base = pygame.transform.rotate(base, -angle)
            adds = [pygame.transform.rotate(a, -angle) for a in adds]
            dest = base.get_rect(center=(int(x) + w // 2, int(y) + h // 2))
        else:
            dest = (int(x), int(y))
        target.blit(base, dest)
        self.render_times += 1
        for add in adds:
            target.blit(add, dest, special_flags=pygame.BLEND_RGB_ADD)
            self.render_times += 1

    def fill_color(self, color, x, y, w, h, blend: int = 1):
        from . import uirenderer

        if not uirenderer.UIRenderer.get_instance().is_executing() \
                and self.get_render_target() is self.main_surface:
            uirenderer.UIRenderer.get_instance().fill_color(color, x, y, w, h, blend)
            return
        target = self.target if self.target is not None else self.window
        tw, th = target.get_size()
        if w < 0 or h < 0:
            w, h = tw, th
        r = pygame.Rect(int(x), int(y), int(w), int(h))
        if r.w <= 0 or r.h <= 0:
            return
        a = color[3] if len(color) > 3 else 255
        if a >= 255 and blend in (0, 1):
            target.fill((color[0], color[1], color[2]), r)
            return
        surf = pygame.Surface((r.w, r.h), pygame.SRCALPHA)
        surf.fill((color[0], color[1], color[2], a))
        if blend == 1:
            target.blit(surf, r.topleft)
        elif blend == 3:
            target.fill((color[0], color[1], color[2], 255), r, special_flags=pygame.BLEND_RGB_ADD)
        elif blend == 0:
            target.fill((color[0], color[1], color[2]), r)
        else:
            target.blit(surf, r.topleft)

    def update_present_rect(self):
        ww, wh = self.window.get_size()
        sw = int(self.main_surface.get_width() * self.ratio_x)
        sh = int(self.main_surface.get_height() * self.ratio_y)
        if sw <= 0 or sh <= 0:
            return
        if self.keep_ratio:
            ratio = min(ww / sw, wh / sh)
            self.rect.x = int((ww - sw * ratio) / 2)
            self.rect.y = int((wh - sh * ratio) / 2)
            self.rect.w = int(sw * ratio)
            self.rect.h = int(sh * ratio)
        else:
            self.rect = pygame.Rect(0, 0, ww, wh)

    def get_present_rect(self):
        return self.rect

    def get_present_width(self):
        return self.rect.w

    def get_present_height(self):
        return self.rect.h

    def get_display_scale(self) -> float:
        if self.ui_w == 0:
            return 1.0
        return max(1.0, self.rect.w / self.ui_w)

    def present(self):
        from . import uirenderer

        self.target = None
        self.window.fill((0, 0, 0))
        self.update_present_rect()
        if self.rect.topleft == (0, 0) and self.rect.size == self.main_surface.get_size():
            self.window.blit(self.main_surface, (0, 0))
        else:
            scaled = pygame.transform.smoothscale(self.main_surface, (max(1, self.rect.w), max(1, self.rect.h)))
            self.window.blit(scaled, self.rect.topleft)
        uirenderer.UIRenderer.get_instance().execute()
        self.frame += 1
        if self.shot_after and not self.shot_done and self.frame >= self.shot_after:
            self.screenshot(self.shot_path)
            self.shot_done = True
            if self.stop_after_shot:
                self.stop = True
        pygame.display.flip()
        self.target = self.main_surface

    stop_after_shot = True

    def screenshot(self, path):
        if path:
            pygame.image.save(self.window, path)

    def window_to_ui_space(self, wx: int, wy: int, clamp_out: bool = False):
        px, py, pw, ph = self.rect
        if pw <= 0 or ph <= 0 or self.ui_w <= 0 or self.ui_h <= 0:
            return False, 0, 0
        inside = px <= wx < px + pw and py <= wy < py + ph
        if not inside and not clamp_out:
            return False, 0, 0
        cx = min(max(wx, px), px + pw - 1) if clamp_out else wx
        cy = min(max(wy, py), py + ph - 1) if clamp_out else wy
        ux = (cx - px) * self.ui_w // pw
        uy = (cy - py) * self.ui_h // ph
        ux = min(max(ux, 0), self.ui_w - 1)
        uy = min(max(uy, 0), self.ui_h - 1)
        return inside, ux, uy

    def ui_to_window_space(self, ux: int, uy: int):
        px, py, pw, ph = self.rect
        if pw <= 0 or ph <= 0 or self.ui_w <= 0 or self.ui_h <= 0:
            return px, py
        ux = min(max(ux, 0), self.ui_w - 1)
        uy = min(max(uy, 0), self.ui_h - 1)
        return px + ux * pw // self.ui_w, py + uy * ph // self.ui_h

    def get_mouse_state(self):
        return pygame.mouse.get_pos()

    def game_controller_get_button(self, key: int) -> bool:
        return False

    def game_controller_get_axis(self, axis: int) -> int:
        return 0

    def game_controller_rumble(self, low: int, high: int, ms: int):
        pass

    def check_game_controllers(self):
        pass

    _start_ticks = None

    @staticmethod
    def get_ticks() -> float:
        import time

        if Engine._start_ticks is None:
            Engine._start_ticks = time.perf_counter()
        return (time.perf_counter() - Engine._start_ticks) * 1000.0

    def get_window_width(self):
        return self.window.get_width()

    def get_window_height(self):
        return self.window.get_height()
