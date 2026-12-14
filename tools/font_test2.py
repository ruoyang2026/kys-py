import os
import sys

sys.path.insert(0, r"E:\ai-ad\gamer\kys-py")
import pygame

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
font.set_simplified(0)
print("simplified", font.simplified, "cc", len(font.cc_map))
print("t2s:", font.t2s("框架演示"))
eng.set_render_target(eng.main_surface)
font.render_text("框架演示 贴图组 偏移 缩放 重新开始", 32, 10, 10, (255, 255, 255, 255), 255)
pygame.image.save(eng.main_surface, r"E:\ai-ad\gamer\kys-py\out\font_test2.png")
print("saved")
