import os
import sys

sys.path.insert(0, r"E:\ai-ad\gamer\kys-py")
from kys.core.config import GameUtil
from kys.core.engine import Engine
from kys.core.font import Font
from kys.core.textures import TextureManager
from kys.core.theme import Theme
from kys.game.mainmap import MainMapScene

game_dir = r"E:\ai-ad\gamer\kys-cpp-4in1\game"
game = GameUtil.init(game_dir)
theme = Theme(r"E:\ai-ad\gamer\kys-py\assets\default\theme.json", game.PATH())
eng = Engine.get_instance()
eng.init(640, 360, "path")
TextureManager.get_instance().set_theme(theme)
Font.get_instance().set_fonts(theme.font_main, theme.font_fallback)

scene = MainMapScene()
scene.on_entrance()
scene.man_x, scene.man_y = 180, 200
print("can_walk start", scene.can_walk(180, 200))
print("can_walk water", scene.can_walk(200, 200))
path = scene.find_path(184, 204)
print("path len", len(path), path[:5])
print("path end", path[-1] if path else None)

tx, ty = 183, 202
a = tx - scene.man_x
b = ty - scene.man_y
sx = (a - b) * scene.tile_w + scene.world_w // 2
sy = (a + b) * scene.tile_h + scene.world_h // 2
ax = (sx - scene.world_w // 2) / scene.tile_w
ay = (sy - scene.world_h // 2) / scene.tile_h
print("roundtrip", round(scene.man_x + (ax + ay) / 2), round(scene.man_y + (ay - ax) / 2))
