import os

import pygame

pygame.init()
pygame.display.set_mode((900, 200))
font_path = r"E:\ai-ad\gamer\kys-cpp-4in1\game\font\chinese.ttf"
f = pygame.font.Font(font_path, 32)
surf = pygame.Surface((900, 200))
surf.fill((0, 0, 0))
text = "框架演示 贴图组 偏移 缩放 重新开始"
surf.blit(f.render(text, True, (255, 255, 255)), (10, 10))
y = 70
for ch in "框架演示":
    s = f.render(ch, True, (255, 255, 255))
    surf.blit(s, (10, y))
    y += 40
pygame.image.save(surf, r"E:\ai-ad\gamer\kys-py\out\font_test.png")
print("ok", os.path.getsize(r"E:\ai-ad\gamer\kys-py\out\font_test.png"))
