import json
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.core import trace as trace_mod
from kys.game.battle.model import ItemDef
from kys.game.types import RoleState, use_item
from tools.parity_probe import compare_case, python_probe
from tools.trace_diff import diff_traces, load_jsonl


def test_python_probe_is_deterministic_and_records_trace():
    args = {
        "role": {"ID": 1, "Name": "A", "HP": 80, "MaxHP": 100, "MP": 20,
                 "MaxMP": 50, "IQ": 100, "ExpForItem": 25,
                 "MagicID": [10] + [-1] * 9, "MagicLevel": [200] + [0] * 9},
        "item": {"ID": 5, "ItemType": 2, "MagicID": 10, "NeedExp": 10,
                 "AddHP": 10, "AddAttack": 2},
    }
    a = python_probe("use_item", args)
    b = python_probe("use_item", args)
    assert a == b
    assert a["ok"] and a["result"]["role"]["ExpForItem"] == 5
    assert [e["kind"] for e in a["trace"]] == ["types.use_item", "types.use_item.result"]


def test_trace_diff_reports_field_mismatch_and_ignores_keys():
    expected = [
        {"seq": 1, "kind": "save.load", "slot": 1, "ts": 1.0},
        {"seq": 2, "kind": "mainmap.walk", "tx": 3},
    ]
    actual = [
        {"seq": 1, "kind": "save.load", "slot": 2, "ts": 9.0},
        {"seq": 2, "kind": "mainmap.walk", "tx": 3},
    ]
    diffs = diff_traces(expected, actual)
    assert len(diffs) == 1
    assert diffs[0]["fields"]["slot"] == {"expected": 1, "actual": 2}
    assert diff_traces(expected, actual, ignore_keys=["slot", "ts"]) == []


def test_trace_writer_jsonl(tmp_path):
    path = tmp_path / "trace.jsonl"
    trace_mod.configure(path=str(path), enabled=True)
    trace_mod.TRACE.clear()
    try:
        role = RoleState(ID=1, Name="A", HP=10, MaxHP=20, IQ=100,
                         MagicID=[5] + [-1] * 9)
        item = ItemDef(ID=7, ItemType=2, MagicID=5, NeedExp=1, AddHP=5)
        use_item(role, item)
    finally:
        trace_mod.configure(path="", enabled=False)
    events = load_jsonl(str(path))
    assert len(events) == 2
    assert events[0]["kind"] == "types.use_item"
    assert events[1]["role_after"]["HP"] == 15


def test_compare_case_without_cpp_and_with_fake_probe(monkeypatch):
    args = {"time": 0.5}
    report = compare_case("daynight", args)
    assert report["ok"]
    assert report["python"]["result"]["ambient"]

    def fake_probe(command, case, args):
        py = python_probe(case, args)
        return py

    import tools.parity_probe as probe_mod
    monkeypatch.setattr(probe_mod, "run_cpp_probe", fake_probe)
    report = probe_mod.compare_case("daynight", args, "fake-probe")
    assert report["ok"]
