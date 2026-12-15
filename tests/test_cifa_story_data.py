import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))
REPO_CIFA_DIR = Path(ROOT) / "data" / "script" / "event-cifa"
CIFA_DIR = REPO_CIFA_DIR if REPO_CIFA_DIR.exists() else Path(GAME) / "script" / "event-cifa"
HAS_CIFA = CIFA_DIR.exists() and any(CIFA_DIR.glob("*.cifa"))


def test_cifa_parser_supports_arrays_index_and_legacy_truncated_block():
    from kys.framework.cifa import CifaParser, CifaVM

    parser = CifaParser("""
    array = {10, 20, 30};
    n = getitemcountinbag(5);
    k = floor(n / 2 + random(-1, 1));
    if (k < 0) { exit(); }
    n = array[1];
    """)
    ast = parser.parse()
    assert ast
    parser2 = CifaParser('if (!foo())\n{\n    Talk("x", 1, 0, 0);')
    assert parser2.parse()


@pytest.mark.skipif(not HAS_CIFA, reason="original Cifa story scripts not available")
def test_all_original_cifa_scripts_dry_run():
    from kys.core.config import GameUtil
    from kys.framework.cifa import CifaVM
    from kys.game.rules import Rules
    from kys.game.save import Save
    from kys.game.script_host import GameScriptHost

    os.environ["KYS_SCRIPT_DRY_RUN"] = "1"
    os.environ["KYS_SCRIPT_HEADLESS"] = "1"
    try:
        GameUtil.init(GAME)
        Rules.load(GameUtil.get_instance())
        tmp = tempfile.mkdtemp(prefix="cifa_")
        try:
            save_dir = os.path.join(GAME, "save")
            if os.path.exists(os.path.join(save_dir, "0.zip")):
                shutil.copytree(save_dir, os.path.join(tmp, "save"))
                save = Save(tmp)
                assert save.load(0)
            else:
                save = Save(tmp)
            host = GameScriptHost(save)
            files = sorted(CIFA_DIR.glob("*.cifa"))
            assert len(files) >= 990
            for path in files:
                source = path.read_bytes().decode("utf-8-sig")
                CifaVM(source, host, {}).run(max_steps=200000)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        os.environ.pop("KYS_SCRIPT_DRY_RUN", None)
        os.environ.pop("KYS_SCRIPT_HEADLESS", None)


def test_legacy_kdef_vm_instruction_and_branch_encoding():
    from kys.game.event_kdef import run_event

    class Host:
        def __init__(self, battle=True):
            self.calls = []
            self.battle = battle
            self._cifa_force_exit_flag = False

        def call_function(self, name, args):
            self.calls.append((name, list(args)))
            if name == "askbattle":
                return 1 if self.battle else 0
            if name == "trybattle":
                return 1 if self.battle else 0
            if name == "forceexit":
                self._cifa_force_exit_flag = True
            return 0

    # [haveItemBool? no] askBattle: true -> addItem(7,1), false -> addItem(5,2)
    code = [5, 5, 0, 2, 5, 2, -1, 0, 2, 7, 1, -1]
    host_t = Host(True)
    run_event(host_t, code)
    assert ("additem", [7, 1]) in host_t.calls
    assert ("additem", [5, 2]) not in host_t.calls
    host_f = Host(False)
    run_event(host_f, code)
    assert ("additem", [5, 2]) in host_f.calls
    assert ("additem", [7, 1]) not in host_f.calls

    # tryBattle dedicated layout: [6, battle, win_delta, lose_delta, get_exp]
    code2 = [6, 9, 0, 4, 1, 2, 5, 2, -1, 2, 7, 1, -1]
    # win_delta=0 -> target 5; lose_delta=4 -> target 9
    host2 = Host(False)
    run_event(host2, code2)
    assert ("trybattle", [9, 1]) in host2.calls
    assert ("additem", [7, 1]) in host2.calls
    host3 = Host(True)
    run_event(host3, code2)
    assert ("additem", [5, 2]) in host3.calls


def test_talkbox_wrap_paging_and_cifa_talk_context():
    from kys.game.script_host import GameScriptHost, TalkBox

    lines = TalkBox.wrap_text("a" * 45 + "中" * 25)
    assert [len(x) for x in lines] == [40, 22, 8]
    box = TalkBox("x", head_id=1, style=0)
    box.on_entrance()
    box.advance()
    assert box.exit_ and box.result_ == 0
    host = GameScriptHost(None)
    host.headless = True
    assert host._cifa_talk("hello", 1, 0, 2) == 0
    assert host.last_talk == "hello"


@pytest.mark.skipif(not HAS_CIFA, reason="original Cifa story scripts not available")
def test_story_manager_finds_and_runs_original_event_script(monkeypatch):
    from kys.core.config import GameUtil
    from kys.game.save import Save
    from kys.game.story import StoryManager

    os.environ["KYS_SCRIPT_DRY_RUN"] = "1"
    os.environ["KYS_SCRIPT_HEADLESS"] = "1"
    try:
        GameUtil.init(GAME)
        tmp = tempfile.mkdtemp(prefix="cifa_story_")
        try:
            save_dir = os.path.join(GAME, "save")
            if os.path.exists(os.path.join(save_dir, "0.zip")):
                shutil.copytree(save_dir, os.path.join(tmp, "save"))
                save = Save(tmp)
                assert save.load(0)
            else:
                save = Save(tmp)
            sm = StoryManager()
            sm.save = save
            sm.loaded = True
            sm.triggers = []
            path = sm.find_event_cifa(1)
            assert path and path.endswith("1.cifa")
            assert sm.run_cifa_file(path, None, {
                "current_submap_id": 1,
                "current_event_index": 0,
                "current_event_x": 0,
                "current_event_y": 0,
                "current_item_id": -1,
            })
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        os.environ.pop("KYS_SCRIPT_DRY_RUN", None)
        os.environ.pop("KYS_SCRIPT_HEADLESS", None)
