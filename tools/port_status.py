"""Port coverage report: C++ source vs Python modules."""
from __future__ import annotations

import os
import sys

SRC = r"E:\ai-ad\gamer\kys-cpp-master\kys-cpp-master\src"
PY = r"E:\ai-ad\gamer\kys-py\kys"

MAP = {
    "Application.cpp": ["core/engine.py"],
    "Engine.cpp": ["core/engine.py"],
    "Engine.h": ["core/engine.py"],
    "TextureManager.cpp": ["core/textures.py"],
    "TextureManager.h": ["core/textures.py"],
    "Font.cpp": ["core/font.py"],
    "Font.h": ["core/font.py"],
    "UIRenderer.cpp": ["core/uirenderer.py"],
    "UIRenderer.h": ["core/uirenderer.py"],
    "GameUtil.cpp": ["core/config.py"],
    "GameUtil.h": ["core/config.py"],
    "GameEventQueue.cpp": ["core/events.py"],
    "GameEventQueue.h": ["core/events.py"],
    "Audio.cpp": ["core/audio.py"],
    "Audio.h": ["core/audio.py"],
    "RunNode.cpp": ["framework/node.py"],
    "RunNode.h": ["framework/node.py"],
    "Menu.cpp": ["framework/ui.py"],
    "Menu.h": ["framework/ui.py"],
    "Button.cpp": ["framework/ui.py"],
    "Button.h": ["framework/ui.py"],
    "TextBox.cpp": ["framework/ui.py"],
    "TextBox.h": ["framework/ui.py"],
    "Scene.cpp": ["framework/scene.py"],
    "Scene.h": ["framework/scene.py"],
    "Camera.cpp": ["framework/scene.py"],
    "Camera.h": ["framework/scene.py"],
    "ParticleSystem.cpp": ["framework/particles.py"],
    "ParticleSystem.h": ["framework/particles.py"],
    "ParticleExample.cpp": ["framework/particles.py"],
    "ParticleExample.h": ["framework/particles.py"],
    "TitleScene.cpp": ["game/title.py"],
    "TitleScene.h": ["game/title.py"],
    "MainScene.cpp": ["game/mainmap.py"],
    "MainScene.h": ["game/mainmap.py"],
    "SubScene.cpp": ["game/subscene.py"],
    "SubScene.h": ["game/subscene.py"],
    "Save.cpp": ["game/save.py"],
    "Save.h": ["game/save.py"],
    "SaveSlot.h": ["game/save.py"],
    "NewSave.cpp": ["game/save.py"],
    "NewSave.h": ["game/save.py"],
}


def lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def main():
    rows = []
    total = 0
    ported = 0
    for name in sorted(os.listdir(SRC)):
        if not name.endswith((".cpp", ".h")):
            continue
        n = lines(os.path.join(SRC, name))
        total += n
        targets = MAP.get(name, [])
        exists = [t for t in targets if os.path.exists(os.path.join(PY, t))]
        status = "ported" if targets and exists else ("missing" if n > 60 else "small")
        if status == "ported":
            ported += n
        rows.append((status, n, name, ", ".join(targets)))

    order = {"missing": 0, "small": 1, "ported": 2}
    rows.sort(key=lambda r: (order[r[0]], -r[1]))
    print(f"{'status':8} {'lines':>6}  file")
    for status, n, name, target in rows:
        print(f"{status:8} {n:6d}  {name:28} {target}")
    print()
    print(f"total C++ lines: {total}")
    print(f"mapped lines:    {ported} ({ported / total:.1%})")
    print(f"files: {len(rows)}")
    if "--todo" in sys.argv:
        print()
        print("top missing:")
        for status, n, name, _ in rows:
            if status == "missing":
                print(f"  {n:6d}  {name}")
                if n < 400:
                    break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
