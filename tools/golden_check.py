"""Golden checkpoint comparison helper for C++ vs Python screenshots.

Usage:
  python tools/golden_check.py cpp.png py.png [--max-changed 0.02] [--max-over8 0.005]
"""
from __future__ import annotations

import json
import sys


def compare_images(a_path: str, b_path: str, blur: float = 0.0):
    from PIL import Image, ImageChops, ImageFilter

    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")
    size_mismatch = a.size != b.size
    if size_mismatch:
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
    return {
        "size_mismatch": size_mismatch,
        "size": list(a.size),
        "changed": changed / total,
        "over8": over8 / total,
        "over32": over32 / total,
        "bbox": gray.getbbox(),
    }


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    max_changed = 1.0
    max_over8 = 1.0
    max_over32 = 1.0
    blur = 0.0
    if "--max-changed" in args:
        i = args.index("--max-changed")
        max_changed = float(args[i + 1]); del args[i:i + 2]
    if "--max-over8" in args:
        i = args.index("--max-over8")
        max_over8 = float(args[i + 1]); del args[i:i + 2]
    if "--max-over32" in args:
        i = args.index("--max-over32")
        max_over32 = float(args[i + 1]); del args[i:i + 2]
    if "--blur" in args:
        i = args.index("--blur")
        blur = float(args[i + 1]); del args[i:i + 2]
    if len(args) < 2:
        print(__doc__)
        return 2
    result = compare_images(args[0], args[1], blur)
    ok = (not result["size_mismatch"] and result["changed"] <= max_changed
          and result["over8"] <= max_over8 and result["over32"] <= max_over32)
    result["ok"] = ok
    print(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
