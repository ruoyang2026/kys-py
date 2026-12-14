"""Scene base + camera + world render target."""
from __future__ import annotations

from ..core.engine import Engine
from .node import RunNode


class Camera:
    def __init__(self, w: int, h: int):
        self.x = 0.0
        self.y = 0.0
        self.w = w
        self.h = h
        self.map_w = w
        self.map_h = h

    def set_map_size(self, w: int, h: int):
        self.map_w = w
        self.map_h = h
        self.clamp()

    def clamp(self):
        self.x = max(0, min(self.x, max(0, self.map_w - self.w)))
        self.y = max(0, min(self.y, max(0, self.map_h - self.h)))

    def move(self, dx: float, dy: float):
        self.x += dx
        self.y += dy
        self.clamp()

    def follow(self, tx: float, ty: float, lerp: float = 0.15):
        self.x += (tx - self.w / 2 - self.x) * lerp
        self.y += (ty - self.h / 2 - self.y) * lerp
        self.clamp()

    def to_screen(self, x: float, y: float):
        return int(x - self.x), int(y - self.y)

    def visible_rect(self):
        return int(self.x), int(self.y), self.w, self.h


class Scene(RunNode):
    def __init__(self, world_name: str = "world"):
        super().__init__()
        self.full_window_ = 1
        self.world_name = world_name
        self.camera = Camera(0, 0)
        self.world_w = 0
        self.world_h = 0
        self.stretch_world = True

    def setup_world(self, w: int, h: int):
        self.world_w = w
        self.world_h = h
        self.camera = Camera(w, h)
        Engine.get_instance().ensure_assist_texture(self.world_name, w, h)

    def begin_world(self):
        Engine.get_instance().set_render_target(self.world_name)

    def end_world(self):
        eng = Engine.get_instance()
        if self.stretch_world:
            eng.render_texture_to_main(self.world_name, eng.ui_w, eng.ui_h)
        else:
            eng.render_texture_to_main(self.world_name)
