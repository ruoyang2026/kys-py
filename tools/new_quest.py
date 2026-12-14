"""Create a new quest stub: trigger + script (json/cifa) + validation.

Usage:
  python tools/new_quest.py --id base/my_quest --map submap --map-id 70 --trigger enter
  python tools/new_quest.py --id base/my_event --map main --cell 356,235 --trigger interact --kind cifa
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

TEMPLATE_JSON = {
    "id": "",
    "version": 1,
    "nodes": [
        {"op": "say", "speaker": "", "text": "新的剧情占位。"},
        {"op": "set_flag", "name": "PLACEHOLDER_done", "value": 1},
        {"op": "end"},
    ],
}

TEMPLATE_CIFA = """say("", "新的剧情占位。");
set_flag("PLACEHOLDER_done", 1);
return 0;
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--map", choices=["main", "submap"], default="submap")
    parser.add_argument("--map-id", type=int, default=70)
    parser.add_argument("--cell", default="")
    parser.add_argument("--trigger", choices=["enter", "interact", "pass"], default="enter")
    parser.add_argument("--kind", choices=["json", "cifa"], default="json")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    trigger = {
        "id": args.id,
        "map": {"type": args.map},
        "trigger": args.trigger,
        "once": args.once,
        "script": args.id,
    }
    if args.map == "submap":
        trigger["map"]["id"] = args.map_id
    if args.cell:
        trigger["map"]["cells"] = [[int(v) for v in args.cell.split(",")]]

    triggers_path = os.path.join(DATA, "triggers.json")
    triggers = json.load(open(triggers_path, encoding="utf-8")) if os.path.exists(triggers_path) else []
    if any(t.get("id") == args.id for t in triggers):
        print(f"trigger id already exists: {args.id}")
        return 1
    triggers.append(trigger)
    json.dump(triggers, open(triggers_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    script_path = os.path.join(DATA, "scripts", args.id + ("." + args.kind))
    os.makedirs(os.path.dirname(script_path), exist_ok=True)
    placeholder = args.id.replace("/", "_")
    if args.kind == "json":
        data = json.loads(json.dumps(TEMPLATE_JSON))
        data["id"] = args.id
        data["nodes"][1]["name"] = placeholder + "_done"
        json.dump(data, open(script_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    else:
        open(script_path, "w", encoding="utf-8").write(
            TEMPLATE_CIFA.replace("PLACEHOLDER_done", placeholder + "_done"))
    print("created", script_path)
    subprocess.call([sys.executable, os.path.join(ROOT, "tools", "validate_content.py")])
    subprocess.call([sys.executable, os.path.join(ROOT, "tools", "smoke_content.py")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
