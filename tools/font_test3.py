import sys

sys.path.insert(0, r"E:\ai-ad\gamer\kys-py")
import pygame

from kys.core import uirenderer
from kys.core.config import GameUtil
from kys.core.engine import Engine
from kys.core.font import Font
from kys.core.textures import TextureManager
from kys.core.theme import Theme

game = GameUtil.init(r"E:\ai-ad\gamer\kys-cpp-4in1\game")
theme = Theme(r"E:\ai-ad\gamer\kys-py\assets\default\theme.json", game.PATH())
eng = Engine.get_instance()
eng.init(900, 200, "font")
TextureManager.get_instance().set_theme(theme)
font = Font.get_instance()
font.set_fonts(theme.font_main, theme.font_fallback)

for simplified in (0, 1):
    font.set_simplified(simplified)
    font.clear_buffer()
    eng.main_surface.fill((0, 0, 0))
    eng.set_render_main_texture()
    font.draw("框架演示 贴图组 偏移 缩放 重新开始", 32, 10, 20)
    font.draw("F1 调试  F5 重载主题", 24, 10, 90)
    eng.present()
    pygame.image.save(eng.window, rf"E:\ai-ad\gamer\kys-py\out\font_deferred_{simplified}.png")
    print("saved", simplified, "simplified", font.simplified)
