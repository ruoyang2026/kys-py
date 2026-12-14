"""Extract C++ enums/constants into a JSON baseline for porting checks."""
from __future__ import annotations

import json
import os
import re
import sys

SRC = r"E:\ai-ad\gamer\kys-cpp-master\kys-cpp-master\src"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cpp_symbols.json")

ENUM_RE = re.compile(r"enum\s+(?:class\s+)?(\w+)?\s*(?::\s*\w+)?\s*\{(.*?)\}", re.S)
CONST_RE = re.compile(r"(?:constexpr|static\s+const)\s+\w+\s+(\w+)\s*=\s*([^;]+);")
DEFINE_RE = re.compile(r"#define\s+(\w+)\s+([-0-9][0-9xXa-fA-F]*)")


def strip_comments(text: str) -> str:
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return text


def parse_file(path: str):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = strip_comments(f.read())
    enums = {}
    for name, body in ENUM_RE.findall(text):
        entries = {}
        current = 0
        for item in body.split(","):
            item = item.strip()
            if not item:
                continue
            if "=" in item:
                key, value = item.split("=", 1)
                key = key.strip()
                value = value.strip()
                try:
                    current = int(value, 0)
                except ValueError:
                    entries[key] = value
                    continue
                entries[key] = current
            else:
                entries[item] = current
            current += 1
        enums[name or os.path.basename(path)] = entries
    consts = {}
    for name, value in CONST_RE.findall(text):
        try:
            consts[name] = int(value.strip(), 0)
        except ValueError:
            consts[name] = value.strip()
    for name, value in DEFINE_RE.findall(text):
        try:
            consts[name] = int(value, 0)
        except ValueError:
            consts[name] = value
    return enums, consts


def main():
    result = {"enums": {}, "constants": {}}
    for name in sorted(os.listdir(SRC)):
        if not name.endswith((".h", ".hpp")):
            continue
        enums, consts = parse_file(os.path.join(SRC, name))
        for key, value in enums.items():
            result["enums"][f"{name}:{key}"] = value
        for key, value in consts.items():
            result["constants"][f"{name}:{key}"] = value
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("enums:", len(result["enums"]), "constants:", len(result["constants"]), "->", OUT)
    if "--show" in sys.argv:
        for key in list(result["enums"])[:20]:
            print(key, result["enums"][key])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
