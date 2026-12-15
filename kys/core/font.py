"""Ported from src/Font.h, src/Font.cpp."""
from __future__ import annotations

import os

import pygame

from . import engine as engine_mod
from .config import GameUtil


class Font:
    _inst: "Font | None" = None

    def __init__(self):
        path = GameUtil.PATH()
        self.fontnamec = os.path.join(path, "font", "chinese.ttf")
        self.fontnamee = self.fontnamec
        self.stat_message = 0
        try:
            self.simplified = GameUtil.get_instance().get_int(
                "game", "simplified_chinese", 0)
        except Exception:
            self.simplified = 0
        self.font_buffer: dict[tuple[str, int], pygame.font.Font] = {}
        self.buffer: dict[tuple[str, int], pygame.Surface] = {}
        self.t2s_buffer: dict[str, str] = {}
        self.cc_map: dict[str, str] = {}
        self.ts_phrases: list[tuple[str, str]] = []
        self._load_cc()

    @classmethod
    def get_instance(cls) -> "Font":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    @staticmethod
    def _read_cc_file(path: str):
        pairs = []
        if not os.path.exists(path):
            return pairs
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    parts = line.rstrip("\r\n").split("\t")
                    if len(parts) < 2:
                        parts = line.split()
                    if len(parts) >= 2 and parts[0] and parts[1]:
                        pairs.append((parts[0], parts[1]))
        except Exception:
            pass
        return pairs

    def _load_cc(self):
        base = os.path.join(GameUtil.PATH(), "cc")
        chars = self._read_cc_file(os.path.join(base, "TSCharacters.txt"))
        for src, dst in chars:
            if len(src) == 1 and len(dst) == 1:
                self.cc_map[src] = dst
        phrases = self._read_cc_file(os.path.join(base, "TSPhrases.txt"))
        self.ts_phrases = sorted(phrases, key=lambda pair: len(pair[0]), reverse=True)

    def set_fonts(self, main: str, fallback: str = ""):
        if main:
            self.fontnamec = main
            self.fontnamee = fallback or main
            self.font_buffer.clear()
            self.buffer.clear()

    def set_stat_message(self, s: int):
        self.stat_message = s

    def set_simplified(self, s: int):
        self.simplified = s

    def t2s(self, text: str) -> str:
        if not self.cc_map:
            return text
        out = self.t2s_buffer.get(text)
        if out is None:
            out = text
            for src, dst in self.ts_phrases:
                if src in out:
                    out = out.replace(src, dst)
            if self.cc_map:
                out = "".join(self.cc_map.get(ch, ch) for ch in out)
            self.t2s_buffer[text] = out
        return out

    @staticmethod
    def get_box_rect(text_len: int, size: int, x: int, y: int):
        return pygame.Rect(x - 10, y - 3, size * text_len // 2 + 20, size + 8)

    def draw(self, text: str, size: int, x: int, y: int,
             color=(255, 255, 255, 255), alpha: int = 255) -> int:
        if not text or size <= 0 or alpha == 0:
            return 0
        from . import uirenderer

        uirenderer.UIRenderer.get_instance().draw_text(text, size, x, y, color, alpha)
        lines = 1
        for ch in text:
            if ch == "\n":
                lines += 1
        return lines

    def draw_with_box(self, text: str, size: int, x: int, y: int,
                      color=(255, 255, 255, 255), alpha: int = 255, alpha_box: int = 255):
        from .textures import RenderInfo, TextureManager

        r = self.get_box_rect(self.get_text_draw_size(text), size, x, y)
        tm = TextureManager.get_instance()
        tm.render_texture(tm.get_texture("title", 126), r.x, r.y,
                          RenderInfo(alpha=alpha_box), r.w, r.h)
        self.draw(text, size, x, y, color, alpha)

    def _get_font(self, fontname: str, size: int) -> pygame.font.Font | None:
        key = (fontname, size)
        f = self.font_buffer.get(key)
        if f is None:
            try:
                f = pygame.font.Font(fontname, size)
            except Exception:
                return None
            self.font_buffer[key] = f
        return f

    def _get_glyph(self, ch: str, size: int, fontname: str) -> pygame.Surface | None:
        key = (fontname, size, ch)
        surf = self.buffer.get(key)
        if surf is None:
            f = self._get_font(fontname, size)
            if f is None:
                return None
            try:
                surf = f.render(ch, True, (255, 255, 255))
            except Exception:
                return None
            surf = surf.convert_alpha()
            self.buffer[key] = surf
        return surf

    def render_text(self, text: str, size: int, x: int, y: int,
                    color=(255, 255, 255, 255), alpha: int = 255) -> int:
        if not text or size <= 0 or alpha == 0:
            return 0
        import os
        import sys

        if os.environ.get("KYS_FONT_DEBUG"):
            sys.stderr.write("FONT " + ascii(text) + " " + str(size) + " simp=" + str(self.simplified) + "\n")
        eng = engine_mod.Engine.get_instance()
        if self.simplified:
            text = self.t2s(text)
        line = 1
        x0 = x
        col = (color[0], color[1], color[2], alpha)
        shadow = (color[0] // 10, color[1] // 10, color[2] // 10, alpha)
        for ch in text:
            if ch == "\n":
                y += size
                x = x0
                line += 1
                continue
            codepoint = ord(ch)
            fontname = self.fontnamee if codepoint < 128 else self.fontnamec
            glyph = self._get_glyph(ch, size, fontname)
            if glyph is None:
                x += size // 2 if codepoint < 128 else size
                continue
            if codepoint < 128:
                w = size // 2
                draw_w = min(glyph.get_width(), w)
                x1 = x + (w - draw_w) // 2
                y1 = y + 4
                if codepoint > ord(" "):
                    eng.set_color(glyph, shadow)
                    eng.render_texture(glyph, x1 + 1, y1, draw_w, size)
                    eng.set_color(glyph, col)
                    eng.render_texture(glyph, x1, y1, draw_w, size)
                x += w
            else:
                if codepoint > ord(" "):
                    eng.set_color(glyph, shadow)
                    eng.render_texture(glyph, x + 1, y, -1, -1)
                    eng.set_color(glyph, col)
                    eng.render_texture(glyph, x, y, -1, -1)
                x += size
        return line

    def execute_draw_calls(self):
        from . import uirenderer

        uirenderer.UIRenderer.get_instance().execute()

    def clear_buffer(self):
        self.buffer.clear()

    def get_buffer_size(self) -> int:
        return len(self.buffer)

    @staticmethod
    def get_text_draw_size(text: str) -> int:
        length = 0
        for ch in text:
            length += 2 if ord(ch) >= 0x80 else 1
        return length


