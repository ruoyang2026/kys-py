"""C++ probe + Python probe parity runner.

Protocol for an external C++ probe (stdin JSON line -> stdout JSON line):
  input:  {"case": "<name>", "args": {...}}
  output: {"ok": true, "result": {...}, "trace": [ ... ]}

Usage:
  python tools/parity_probe.py --case use_item --args case.json \
      --cpp-probe "path/to/kys_probe.exe"
  python tools/parity_probe.py --case use_item --args case.json   # Python only
  python tools/parity_probe.py --self-test
"""
from __future__ import annotations

import json
import shlex
import subprocess
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(
    __import__("os").path.abspath(__file__))))

from kys.core import trace as trace_mod


def _role_from_dict(data: dict):
    from kys.game.types import RoleState

    role = RoleState()
    for key, value in (data or {}).items():
        if hasattr(role, key):
            if isinstance(value, list):
                value = list(value)
            setattr(role, key, value)
    return role


def _item_from_dict(data: dict):
    from kys.game.battle.model import ItemDef

    values = dict(data or {})
    if "MakeItem" in values:
        values["MakeItem"] = tuple(values["MakeItem"])
    if "MakeItemCount" in values:
        values["MakeItemCount"] = tuple(values["MakeItemCount"])
    return ItemDef(**values)


class _SeqRng:
    def __init__(self, values):
        self.values = list(values or [])

    def rand_int(self, n):
        value = self.values.pop(0) if self.values else 0
        return int(value) % max(1, int(n))


def python_probe(case: str, args: dict) -> dict:
    from kys.game import types
    from kys.core.trace import snapshot_role

    trace_mod.configure(enabled=True, path="")
    trace_mod.TRACE.clear()
    args = dict(args or {})
    if case == "use_item":
        role = _role_from_dict(args.get("role"))
        item = _item_from_dict(args.get("item"))
        values = args.get("values")
        types.use_item(role, item, values)
        result = {"role": snapshot_role(role)}
    elif case == "equip":
        role = _role_from_dict(args.get("role"))
        item = _item_from_dict(args.get("item"))
        roles = {int(k): _role_from_dict(v) for k, v in (args.get("roles") or {}).items()}
        items = {}
        for k, v in (args.get("items") or {}).items():
            from kys.game.types import ItemState

            items[int(k)] = ItemState(_item_from_dict(v), v.get("User", -1))

        def get_role(rid):
            return roles.get(int(rid))

        def get_item(iid):
            return items.get(int(iid))

        types.equip(role, item, get_role, get_item)
        result = {"role": snapshot_role(role),
                  "roles": {str(k): snapshot_role(v) for k, v in roles.items()},
                  "users": {str(k): int(v.User) for k, v in items.items()}}
    elif case == "level_up":
        role = _role_from_dict(args.get("role"))
        rng = _SeqRng(args.get("rng"))
        values = args.get("values")
        types.level_up(role, rng, values, args.get("level_up_list"))
        result = {"role": snapshot_role(role)}
    elif case == "daynight":
        from kys.game.daynight import DayNightSystem

        day = DayNightSystem()
        time = args.get("time", 0.5)
        lighting = day.get_lighting(time)
        result = {"ambient": list(lighting["ambient"]),
                  "sky_zenith": list(lighting["sky_zenith"]),
                  "sky_mid": list(lighting["sky_mid"]),
                  "sky_horizon": list(lighting["sky_horizon"]),
                  "star_alpha": lighting["star_alpha"]}
    else:
        raise ValueError(f"unknown parity case: {case}")
    events = list(trace_mod.TRACE.events)
    trace_mod.configure(enabled=False, path="")
    return {"ok": True, "result": result, "trace": events}


def run_cpp_probe(command: str, case: str, args: dict) -> dict:
    proc = subprocess.run(shlex.split(command), input=json.dumps(
        {"case": case, "args": args}, ensure_ascii=False) + "\n",
        capture_output=True, text=True, encoding="utf-8", timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"C++ probe failed ({proc.returncode}): {proc.stderr}")
    line = [ln for ln in proc.stdout.splitlines() if ln.strip()][-1]
    return json.loads(line)


def compare_case(case: str, args: dict, cpp_command: str | None = None) -> dict:
    from tools.trace_diff import diff_traces

    py = python_probe(case, args)
    report = {"case": case, "python": py}
    if cpp_command:
        cpp = run_cpp_probe(cpp_command, case, args)
        report["cpp"] = cpp
        report["result_diffs"] = _diff_json(cpp.get("result"), py.get("result"))
        report["trace_diffs"] = diff_traces(cpp.get("trace", []), py.get("trace", []))
        report["ok"] = not report["result_diffs"] and not report["trace_diffs"]
    else:
        report["ok"] = True
    return report


def _diff_json(expected, actual, path=""):
    diffs = []
    if type(expected) is not type(actual):
        return [{"path": path or "$", "expected": expected, "actual": actual}]
    if isinstance(expected, dict):
        for key in sorted(set(expected) | set(actual)):
            if key not in expected or key not in actual:
                diffs.append({"path": f"{path}.{key}", "expected": expected.get(key),
                              "actual": actual.get(key)})
            else:
                diffs.extend(_diff_json(expected[key], actual[key], f"{path}.{key}"))
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            diffs.append({"path": f"{path}.length", "expected": len(expected),
                          "actual": len(actual)})
        for i in range(min(len(expected), len(actual))):
            diffs.extend(_diff_json(expected[i], actual[i], f"{path}[{i}]"))
    elif expected != actual:
        diffs.append({"path": path or "$", "expected": expected, "actual": actual})
    return diffs


def self_test() -> int:
    cases = {
        "use_item": {
            "role": {"ID": 1, "Name": "A", "HP": 80, "MaxHP": 100, "MP": 20,
                     "MaxMP": 50, "IQ": 100, "ExpForItem": 25,
                     "MagicID": [10] + [-1] * 9, "MagicLevel": [200] + [0] * 9},
            "item": {"ID": 5, "ItemType": 2, "MagicID": 10, "NeedExp": 10,
                     "AddHP": 10, "AddAttack": 2},
        },
        "level_up": {
            "role": {"ID": 1, "Name": "A", "Level": 1, "Exp": 100, "IncLife": 2,
                     "HP": 80, "MaxHP": 100, "MP": 40, "MaxMP": 50,
                     "Attack": 10, "Speed": 10, "Defence": 10},
            "rng": [1, 2, 3, 4, 5, 0, 1, 2],
        },
    }
    for name, args in cases.items():
        a = python_probe(name, args)
        b = python_probe(name, args)
        if a != b:
            print(f"self-test failed: {name} not deterministic")
            return 1
        print(f"ok {name}: {len(a['trace'])} trace events")
    return 0


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--self-test" in args:
        return self_test()
    case = "use_item"
    args_file = None
    cpp = None
    if "--case" in args:
        i = args.index("--case")
        case = args[i + 1]
        del args[i:i + 2]
    if "--args" in args:
        i = args.index("--args")
        args_file = args[i + 1]
        del args[i:i + 2]
    if "--cpp-probe" in args:
        i = args.index("--cpp-probe")
        cpp = args[i + 1]
        del args[i:i + 2]
    payload = {}
    if args_file:
        payload = json.load(open(args_file, encoding="utf-8"))
        if "args" in payload and isinstance(payload["args"], dict):
            payload = payload["args"]
    report = compare_case(case, payload, cpp)
    print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
