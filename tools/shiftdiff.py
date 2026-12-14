import sys

from PIL import Image, ImageChops

a = Image.open(sys.argv[1]).convert("L")
b = Image.open(sys.argv[2]).convert("L")
best = None
for dy in range(-4, 5):
    for dx in range(-4, 5):
        box = (max(0, dx), max(0, dy), min(a.width, b.width + dx), min(a.height, b.height + dy))
        if box[2] - box[0] < 10 or box[3] - box[1] < 10:
            continue
        ca = a.crop(box)
        cb = b.crop((box[0] - dx, box[1] - dy, box[2] - dx, box[3] - dy))
        diff = ImageChops.difference(ca, cb)
        hist = diff.histogram()
        total = ca.width * ca.height
        over32 = sum(hist[33:]) / total
        if best is None or over32 < best[0]:
            best = (over32, dx, dy)
print("best over32 %.2f%% at shift dx=%d dy=%d" % (best[0] * 100, best[1], best[2]))
