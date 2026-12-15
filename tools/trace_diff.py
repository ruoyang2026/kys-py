"""Compare C++ and Python JSONL traces / probe outputs.

Usage:
  python tools/trace_diff.py cpp.jsonl py.jsonl [--ignore ts,frame] [--max-diff 20]
"""
from __future__ import annotations

import json
import sys


def load_jsonl(path: str) -> list[dict]:
    events = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def _strip(event: dict, ignore: set[str]) -> dict:
    return {k: v for k, v in event.items() if k not in ignore}


def diff_traces(expected: list[dict], actual: list[dict],
                ignore_keys=()) -> list[dict]:
    ignore = set(ignore_keys)
    diffs = []
    n = max(len(expected), len(actual))
    for i in range(n):
        left = _strip(expected[i], ignore) if i < len(expected) else None
        right = _strip(actual[i], ignore) if i < len(actual) else None
        if left == right:
            continue
        if left is None or right is None:
            diffs.append({"index": i, "kind": "length",
                          "expected": left, "actual": right})
            continue
        if left.get("kind") != right.get("kind"):
            diffs.append({"index": i, "kind": "kind_mismatch",
                          "expected": left.get("kind"), "actual": right.get("kind"),
                          "expected_event": left, "actual_event": right})
            continue
        fields = {}
        for key in sorted(set(left) | set(right)):
            if key in ignore:
                continue
            if left.get(key) != right.get(key):
                fields[key] = {"expected": left.get(key), "actual": right.get(key)}
        diffs.append({"index": i, "kind": left.get("kind"), "fields": fields,
                      "expected_event": left, "actual_event": right})
    return diffs


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    ignore = []
    max_diff = 20
    if "--ignore" in args:
        i = args.index("--ignore")
        ignore = [x.strip() for x in args[i + 1].split(",") if x.strip()]
        del args[i:i + 2]
    if "--max-diff" in args:
        i = args.index("--max-diff")
        max_diff = int(args[i + 1])
        del args[i:i + 2]
    if len(args) < 2:
        print(__doc__)
        return 2
    expected = load_jsonl(args[0])
    actual = load_jsonl(args[1])
    diffs = diff_traces(expected, actual, ignore)
    print(f"events: cpp={len(expected)} py={len(actual)} diffs={len(diffs)}")
    for diff in diffs[:max_diff]:
        print(json.dumps(diff, ensure_ascii=False, sort_keys=True))
    if len(diffs) > max_diff:
        print(f"... {len(diffs) - max_diff} more")
    return 0 if not diffs else 1


if __name__ == "__main__":
    raise SystemExit(main())
