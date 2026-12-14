import sys

from PIL import Image, ImageChops, ImageFilter


def main():
    args = [a for a in sys.argv[1:]]
    blur = 0.0
    if "--blur" in args:
        i = args.index("--blur")
        blur = float(args[i + 1])
        del args[i:i + 2]
    a_path, b_path = args[0], args[1]
    out = args[2] if len(args) > 2 else "out/diff.png"
    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")
    if a.size != b.size:
        print(f"size mismatch: {a.size} vs {b.size}")
        b = b.resize(a.size)
    if blur > 0:
        a = a.filter(ImageFilter.GaussianBlur(blur))
        b = b.filter(ImageFilter.GaussianBlur(blur))
    diff = ImageChops.difference(a, b)
    gray = diff.convert("L")
    hist = gray.histogram()
    total = a.size[0] * a.size[1]
    changed = total - hist[0]
    over8 = sum(hist[9:])
    over32 = sum(hist[33:])
    bbox = gray.getbbox()
    print(f"blur: {blur}")
    print(f"changed any: {changed / total:.2%}")
    print(f"changed >8:  {over8 / total:.2%}")
    print(f"changed >32: {over32 / total:.2%}")
    print(f"bbox: {bbox}")
    diff.point(lambda v: min(255, v * 4)).save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
