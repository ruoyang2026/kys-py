"""Ported from src/TextureManager.h, src/TextureManager.cpp."""
from __future__ import annotations

import os
import random
import re
import struct
import zipfile
from dataclasses import dataclass, field

from . import engine as engine_mod
from .config import GameUtil


@dataclass
class RenderInfo:
    c: tuple = (255, 255, 255, 255)
    alpha: int = 255
    zoom_x: float = 1.0
    zoom_y: float = 1.0
    angle: float = 0.0
    white: int = 0
    color_v: list = field(default_factory=list)
    brightness_v: list = field(default_factory=list)


class GroupInfo:
    __slots__ = ("path", "ext", "zip", "names")

    def __init__(self, path: str):
        self.path = path
        self.ext = ".png"
        self.zip: zipfile.ZipFile | None = None
        self.names: set[str] = set()

    def opened(self) -> bool:
        return self.zip is not None

    def read_file(self, name: str) -> bytes | None:
        if self.zip is not None:
            try:
                return self.zip.read(name)
            except KeyError:
                return None
        full = os.path.join(self.path, name)
        if os.path.exists(full):
            with open(full, "rb") as f:
                return f.read()
        return None


class TextureWarpper:
    SUB_TEXTURE_COUNT = 10

    def __init__(self, group: "TextureGroup", num: int):
        self.group = group
        self.num = num
        self.info: GroupInfo = group.info
        self.tex: list = [None] * self.SUB_TEXTURE_COUNT
        self.tex_white = None
        self.w = 0
        self.h = 0
        self.dx = 0
        self.dy = 0
        self.loaded = False
        self.count = 1
        self.prev_show = -1

    @property
    def scale(self) -> float:
        return self.group.scale

    @property
    def logical_w(self) -> int:
        return int(self.w / self.scale) if self.scale else self.w

    @property
    def logical_h(self) -> int:
        return int(self.h / self.scale) if self.scale else self.h

    @property
    def logical_dx(self) -> float:
        return self.dx / self.scale if self.scale else self.dx

    @property
    def logical_dy(self) -> float:
        return self.dy / self.scale if self.scale else self.dy

    def set_tex(self, t):
        self.tex[0] = t
        self.count = 1
        self.loaded = True
        eng = engine_mod.Engine.get_instance()
        self.w, self.h = eng.get_texture_size(t)

    def _load_one(self, name: str, as_white: int = 0):
        eng = engine_mod.Engine.get_instance()
        if self.info.opened():
            data = self.info.read_file(name)
            if data is None:
                return None
            return eng.load_image_from_memory(data, as_white)
        return eng.load_image(os.path.join(self.info.path, name), as_white)

    def load(self):
        if self.loaded:
            return
        self.loaded = True
        ext = self.info.ext
        self.tex[0] = self._load_one(f"{self.num}{ext}")
        if self.tex[0] is not None:
            self.count = 1
        else:
            for i in range(self.SUB_TEXTURE_COUNT):
                self.tex[i] = self._load_one(f"{self.num}_{i}{ext}")
                if self.tex[i] is None:
                    self.count = i
                    break
        eng = engine_mod.Engine.get_instance()
        self.w, self.h = eng.get_texture_size(self.tex[0])
        for t in self.tex:
            if t is not None:
                eng.set_texture_alpha_mod(t, 255)

    def create_white_texture(self):
        if self.tex_white is None:
            self.tex_white = self._load_one(f"{self.num}{self.info.ext}", 1)


class TextureGroup:
    def __init__(self):
        self.group: list[TextureWarpper] = []
        self.inited = False
        self.info = GroupInfo("")
        self.scale = 1.0

    def get_file_content(self, filename: str) -> str:
        if not self.inited:
            return ""
        data = self.info.read_file(filename)
        if data is None:
            return ""
        return data.decode("utf-8", errors="replace")

    def init(self, path: str, load_from_path: int, load_all: int, scale: float = 1.0):
        if self.inited:
            if load_all:
                for w in self.group:
                    w.load()
            return
        self.inited = True
        self.scale = scale or 1.0
        self.info.path = path
        if not load_from_path and os.path.exists(path + ".zip"):
            try:
                self.info.zip = zipfile.ZipFile(path + ".zip")
            except Exception:
                self.info.zip = None

        if self.info.opened():
            files = [n for n in self.info.zip.namelist() if not n.endswith("/")]
        else:
            try:
                files = os.listdir(path)
            except Exception:
                files = []

        max_num = -1
        image_ext = ""
        mixed = False
        for f in files:
            base = os.path.basename(f)
            name, ext = os.path.splitext(base)
            ext = ext.lower().lstrip(".")
            if ext not in ("png", "webp"):
                continue
            if not image_ext:
                image_ext = ext
            elif image_ext != ext:
                mixed = True
                break
            nums = re.findall(r"\d+", name)
            if nums:
                max_num = max(max_num, int(nums[0]))
        if mixed:
            return
        if image_ext:
            self.info.ext = "." + image_ext

        self.group = [TextureWarpper(self, i) for i in range(max(0, max_num + 1))]

        index_txt = self.get_file_content("index.txt")
        if index_txt:
            for line in index_txt.replace("\r", "").split("\n"):
                nums = re.findall(r"-?\d+", line)
                if len(nums) >= 3:
                    idx = int(nums[0])
                    if 0 <= idx < len(self.group):
                        self.group[idx].dx = int(nums[1])
                        self.group[idx].dy = int(nums[2])
        else:
            data = self.info.read_file("index.ka")
            if data:
                n = min(len(self.group), len(data) // 4)
                vals = struct.unpack("<" + "h" * (n * 2), data[: n * 4])
                for i in range(n):
                    self.group[i].dx = vals[i * 2]
                    self.group[i].dy = vals[i * 2 + 1]

        if load_all:
            for w in self.group:
                w.load()

    def get_texture_count(self) -> int:
        return len(self.group)


class TextureManager:
    _inst: "TextureManager | None" = None

    def __init__(self):
        self.path_ = GameUtil.PATH() + "resource/"
        self.load_from_path_ = 0
        self.load_all_ = 0
        self.map_: dict[str, TextureGroup] = {}
        self.theme = None

    def set_theme(self, theme):
        self.theme = theme
        self.clear()

    def clear(self):
        self.map_.clear()

    def _locate(self, path: str):
        if self.theme is not None:
            return self.theme.group_location(path)
        return os.path.join(self.path_, path), 1.0, True

    def image(self, key: str):
        if self.theme is not None:
            alias = self.theme.alias(key)
            if alias:
                return self.get_texture(alias[0], alias[1])
        return self.get_texture(key, 0)

    def render_alias(self, key: str, x, y, *args, **kwargs):
        tex = self.image(key)
        if tex is None:
            return
        self.render_texture(tex, x, y, *args, **kwargs)

    @classmethod
    def get_instance(cls) -> "TextureManager":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def set_load_from_path(self, v: int):
        self.load_from_path_ = v

    def set_load_all(self, v: int):
        self.load_all_ = v

    def get_texture_group(self, path: str) -> TextureGroup:
        group = self.map_.get(path)
        if group is None:
            group = TextureGroup()
            self.map_[path] = group
        if not group.inited:
            location, scale, allow_zip = self._locate(path)
            group.init(location, self.load_from_path_ or (0 if allow_zip else 1),
                       self.load_all_, scale)
        return group

    def get_texture_group_count(self, path: str) -> int:
        return self.get_texture_group(path).get_texture_count()

    def get_texture(self, path: str, num: int):
        group = self.get_texture_group(path)
        if not group.group:
            return None
        if num < 0 or num >= len(group.group):
            return None
        return group.group[num]

    def render_texture(self, *args):
        if not args:
            return
        if isinstance(args[0], str):
            tex = self.get_texture(args[0], args[1])
            x, y = args[2], args[3]
            rest = args[4:]
        else:
            tex = args[0]
            x, y = args[1], args[2]
            rest = args[3:]
        info = None
        if rest and isinstance(rest[0], RenderInfo):
            info = rest[0]
            rest = rest[1:]
        w = rest[0] if rest else -1
        h = rest[1] if len(rest) > 1 else -1
        if tex is None:
            return
        info = info or RenderInfo()
        eng = engine_mod.Engine.get_instance()
        from . import uirenderer

        if not uirenderer.UIRenderer.get_instance().is_executing() \
                and eng.get_render_target() is eng.get_main_texture():
            uirenderer.UIRenderer.get_instance().draw_texture(tex, x, y, info, w, h)
            return
        tex.load()
        if tex.tex[0] is None:
            return
        rw = w
        rh = h
        if rw < 0:
            rw = int(tex.logical_w * info.zoom_x)
        if rh < 0:
            rh = int(tex.logical_h * info.zoom_y)
        dx = tex.logical_dx
        dy = tex.logical_dy

        i = 0
        if tex.count > 1:
            from .runnode import RunNode

            now = RunNode.get_show_times()
            if now == tex.prev_show:
                i = random.randrange(tex.count)
            else:
                i = now % tex.count
            tex.prev_show = now

        c = (info.c[0], info.c[1], info.c[2], info.alpha)
        if not info.color_v and not info.brightness_v:
            eng.set_color(tex.tex[i], c)
            eng.render_texture(tex.tex[i], x - dx, y - dy, rw, rh, info.angle)
        else:
            eng.set_color(tex.tex[i], (255, 255, 255, info.alpha))
            r1 = (x - dx, y - dy, rw, rh)
            eng.render_texture_light(tex.tex[i], None, r1, info.color_v, info.brightness_v, info.angle)
        if info.white:
            tex.create_white_texture()
            eng.set_color(tex.tex_white, (255, 255, 255, info.white))
            eng.render_texture(tex.tex_white, x - dx, y - dy, rw, rh, info.angle)

