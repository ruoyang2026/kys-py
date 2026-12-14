"""Framework demo scene: tilemap + camera + sprites + particles + UI kit."""
from __future__ import annotations

import pygame

from ..core import events
from ..core.audio import Audio
from ..core.engine import Engine
from ..core.font import Font
from ..core.textures import TextureManager
from ..framework.particles import ParticleExample
from ..framework.scene import Scene
from ..framework.sprite import Sprite
from ..framework.tilemap import TileMap
from ..framework.ui import Button, Label, ListBox, Menu, Panel


class DemoScene(Scene):
    def __init__(self):
        super().__init__()
        self.tilemap = None
        self.sprites: list[Sprite] = []
        self.particles = None
        self.debug = True
        self.last_ticks = 0.0
        self.fps = 0.0
        self.panel = None
        self.labels = []
        self.listbox = None
        self.menu = None

    def on_entrance(self):
        eng = Engine.get_instance()
        tm = TextureManager.get_instance()
        world = tm.theme.world if tm.theme else {}
        self.setup_world(int(world.get("width", eng.ui_w)), int(world.get("height", eng.ui_h)))

        cols, rows, tile = 64, 36, 40
        data = [[(c * 7 + r * 13) % 24 for c in range(cols)] for r in range(rows)]
        self.tilemap = TileMap("item", cols, rows, tile, tile, data)
        self.camera.set_map_size(self.tilemap.pixel_w, self.tilemap.pixel_h)
        self.camera.x = 320
        self.camera.y = 180

        self.sprites = []
        for _ in range(6):
            s = Sprite("title", 2100, fps=10)
            s.zoom = 0.5
            self.sprites.append(s)
        self.particles = ParticleExample()
        self.particles.set_position(640, -30)
        self.particles.set_style(ParticleExample.RAIN)
        self.particles.set_total_particles(600)
        self.particles.set_pos_var((eng.ui_w, 10))
        self.particles.reset_system()
        self.particles.set_emission_rate(120)
        self.particles.set_gravity((60, 120))

        self.clear_childs()
        self.add_child(self.particles)
        self.panel = Panel(tm.image("ui/panel"), 26, "")
        self.panel.set_position(40, 40)
        self.panel.set_size(400, 260)
        self.add_child(self.panel)

        texts = [
            ("框架演示", 28, (255, 230, 180, 255)),
            ("贴图组 / 偏移 / 缩放", 22, (230, 230, 230, 255)),
            ("相机 / 瓦片 / 精灵", 22, (230, 230, 230, 255)),
            ("F1 调试   F5 重载主题", 22, (200, 220, 255, 255)),
        ]
        self.labels = []
        for i, (text, size, color) in enumerate(texts):
            label = Label(text, size, color)
            label.set_position(70, 70 + i * 42)
            self.add_child(label)
            self.labels.append(label)

        self.listbox = ListBox(["读取进度", "保存进度", "系统设置", "离开游戏"], 32, 22, tm.image("ui/panel"))
        self.listbox.set_position(980, 420)
        self.listbox.set_size(250, 190)
        self.add_child(self.listbox)

        self.menu = Menu()
        self.menu.set_position(470, 620)
        self.menu.add_child_at(Button(), 0, 0).set_texture("title", 3, 23, 23)
        self.menu.add_child_at(Button(), 170, 0).set_texture("title", 4, 24, 24)
        self.menu.add_child_at(Button(), 340, 0).set_texture("title", 6, 26, 26)
        self.add_child(self.menu)

        Audio.get_instance().play_music(16)
        self.last_ticks = Engine.get_ticks()

    def update_frame(self):
        eng = Engine.get_instance()
        now = eng.get_ticks()
        dt = min(100.0, now - self.last_ticks)
        self.last_ticks = now
        self.fps = 1000.0 / dt if dt > 0 else 0.0
        keys = pygame.key.get_pressed()
        speed = 0.35 * dt
        dx = (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * speed
        dy = (keys[pygame.K_DOWN] - keys[pygame.K_UP]) * speed
        if dx or dy:
            self.camera.move(dx, dy)
        for s in self.sprites:
            s.update(dt)

    def draw(self):
        eng = Engine.get_instance()
        self.begin_world()
        eng.fill_color((18, 20, 26, 255), 0, 0, -1, -1)
        self.tilemap.draw(self.camera)
        positions = [(180, 220), (420, 300), (660, 260), (900, 340), (1140, 280), (1380, 320)]
        for s, (x, y) in zip(self.sprites, positions):
            s.draw(x - int(self.camera.x), y - int(self.camera.y))
        self.end_world()

        if self.debug:
            Font.get_instance().draw(
                f"FPS {self.fps:5.1f}   camera {int(self.camera.x)},{int(self.camera.y)}"
                f"   world {self.world_w}x{self.world_h}   scale {TextureManager.get_instance().theme.scale}",
                18, 30, eng.ui_h - 34, (180, 255, 180, 255))

    def deal_event(self, e):
        if e.type != events.EVENT_KEY_DOWN:
            return
        if e.key == events.K_ESCAPE:
            self.set_exit(True)
            Engine.get_instance().stop = True
        elif e.key == pygame.K_F1:
            self.debug = not self.debug
        elif e.key == pygame.K_F5:
            self.reload_theme()

    def reload_theme(self):
        tm = TextureManager.get_instance()
        theme = tm.theme
        if theme is None:
            return
        tm.set_theme(theme.reload())
        self.on_entrance()
