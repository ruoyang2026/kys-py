import os
import re

import pygame

pygame.init()
pygame.display.set_mode((10, 10))
g = r"E:\ai-ad\gamer\kys-cpp-4in1\game\resource"
for d in sorted(os.listdir(g)):
    p = os.path.join(g, d)
    if not os.path.isdir(p):
        continue
    files = os.listdir(p)
    sub = [f for f in files if re.match(r"^\d+_\d+\.(png|webp)$", f)]
    if sub:
        print(d, "subframes", len(sub), sub[:4])

for name in ["title/126.png", "title/101.png", "title/102.png", "title/3.png",
             "head/0.png", "item/0.png", "cloud/0.png", "eft/0.png"]:
    p = os.path.join(g, name.replace("/", os.sep))
    if os.path.exists(p):
        print(name, pygame.image.load(p).get_size())
