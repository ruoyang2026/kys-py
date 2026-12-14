import os
import sys
import time

driver = sys.argv[1] if len(sys.argv) > 1 else ""
if driver:
    os.environ["SDL_RENDER_DRIVER"] = driver
import pygame

t0 = time.perf_counter()
pygame.display.init()
pygame.font.init()
win = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
t1 = time.perf_counter()
surf = pygame.Surface((1280, 720)).convert()
surf.fill((20, 30, 40))
t2 = time.perf_counter()
for _ in range(120):
    win.fill((0, 0, 0))
    win.blit(surf, (0, 0))
    pygame.display.flip()
t3 = time.perf_counter()
print(f"driver={driver or 'default'} set_mode={1000*(t1-t0):.0f}ms surface={1000*(t2-t1):.0f}ms "
      f"frames={1000*(t3-t2)/120:.2f}ms")
pygame.quit()
