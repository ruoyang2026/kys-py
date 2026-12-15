"""Validate story content: commands, labels, references, trigger conflicts."""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.framework.script import OPS

DATA = os.path.join(ROOT, "data")
GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))


def main():
    errors = []
    triggers_path = os.path.join(DATA, "triggers.json")
    triggers = json.load(open(triggers_path, encoding="utf-8")) if os.path.exists(triggers_path) else []
    seen = set()
    for t in triggers:
        tid = t.get("id", "")
        if not tid:
            errors.append("trigger without id")
        if tid in seen:
            errors.append(f"duplicate trigger id: {tid}")
        seen.add(tid)
        if not t.get("script"):
            errors.append(f"trigger {tid} has no script")

    items = roles = submaps = None
    try:
        from kys.core.config import GameUtil
        from kys.game.save import Save

        GameUtil.init(GAME)
        save = Save(GAME)
        if save.load(0):
            items = set(save.item_index)
            roles = set(save.role_by_id)
            submaps = {int(save.submap_info(i).get("ID", -1)) for i in range(len(save.submaps))}
    except Exception:
        pass

    for name in sorted(os.listdir(os.path.join(DATA, "scripts"))) if os.path.isdir(os.path.join(DATA, "scripts")) else []:
        base = os.path.join(DATA, "scripts", name)
        for dirpath, _, files in os.walk(base):
            for f in files:
                if not f.endswith(".json"):
                    continue
                path = os.path.join(dirpath, f)
                rel = os.path.relpath(path, os.path.join(DATA, "scripts"))[:-5].replace("\\", "/")
                try:
                    data = json.load(open(path, encoding="utf-8"))
                except Exception as exc:
                    errors.append(f"{rel}: invalid json: {exc}")
                    continue
                nodes = data.get("nodes", [])
                labels = {n.get("name") for n in nodes if n.get("op") == "label"}
                for i, node in enumerate(nodes):
                    op = node.get("op")
                    if op not in OPS:
                        errors.append(f"{rel}[{i}]: unknown op {op}")
                        continue
                    if op in ("jump", "if_flag") and node.get("label") not in labels:
                        errors.append(f"{rel}[{i}]: missing label {node.get('label')}")
                    if op == "choice":
                        for option in node.get("options", []):
                            if option.get("label") and option["label"] not in labels:
                                errors.append(f"{rel}[{i}]: missing choice label {option['label']}")
                    if items is not None and op in ("give_item", "take_item") \
                            and int(node.get("item", -1)) not in items:
                        errors.append(f"{rel}[{i}]: unknown item {node.get('item')}")
                    if roles is not None and op in ("add_team", "remove_team") \
                            and int(node.get("role", -1)) not in roles:
                        errors.append(f"{rel}[{i}]: unknown role {node.get('role')}")
                    if submaps is not None and op == "enter_submap" \
                            and int(node.get("id", -1)) not in submaps:
                        errors.append(f"{rel}[{i}]: unknown submap {node.get('id')}")

    from kys.framework.cifa import CifaParser

    scripts_dir = os.path.join(DATA, "scripts")
    for dirpath, _, files in os.walk(scripts_dir):
        for f in files:
            if not f.endswith(".cifa"):
                continue
            path = os.path.join(dirpath, f)
            rel = os.path.relpath(path, scripts_dir).replace("\\", "/")
            try:
                CifaParser(open(path, encoding="utf-8-sig").read()).parse()
            except Exception as exc:
                errors.append(f"{rel}: cifa parse error: {exc}")

    for err in errors:
        print("ERROR", err)
    print(f"triggers: {len(triggers)}, errors: {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
