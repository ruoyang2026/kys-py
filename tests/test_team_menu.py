import os
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.core import events
from kys.game.battle import (
    BattleConstants,
    BattleFieldDef,
    BattleInfoDef,
    DictContentRepository,
    MagicDef,
    MemoryInventory,
    RoleDef,
)
from kys.game.save import ROLE_FIELDS
from kys.game.team_menu import TeamSelectMenu


class FakeBase:
    def __init__(self, team):
        self.Team = list(team)


class FakeSave:
    def __init__(self, team, role_ids=(1, 2)):
        self.base = FakeBase(team)
        self.role_by_id = {}
        self.role_list = []
        self.bag = []
        self.slot = 0
        self.story = {}
        self.write_calls = []
        for rid in role_ids:
            row = {name: 0 for name in ROLE_FIELDS}
            row.update(ID=rid, Name=f"角色{rid}", HeadID=rid)
            self.role_by_id[rid] = row
            self.role_list.append(row)

    def write(self, *args, **kwargs):
        self.write_calls.append((args, kwargs))
        return True


def test_team_select_menu_toggle_all_confirm_and_escape():
    save = FakeSave([1, 2, -1, -1, -1, -1])
    menu = TeamSelectMenu(save)
    assert [rid for rid, _ in menu.roles] == [1, 2]
    assert menu.item_count == 4
    assert menu.confirm() is False
    assert "至少" in menu.message

    menu.toggle(0)
    assert menu.selected == {1}
    menu.toggle(0)
    assert menu.selected == set()

    menu.toggle_all()
    assert menu.selected == {1, 2}
    menu.toggle_all()
    assert menu.selected == set()

    menu.deal_event(events.Event(events.EVENT_KEY_DOWN, key=ord("a")))
    assert menu.selected == {1, 2}
    menu.deal_event(events.Event(events.EVENT_KEY_DOWN, key=ord("o")))
    assert menu.result_ids == [1, 2]
    assert menu.exit_ is True and menu.result_ == 0

    menu2 = TeamSelectMenu(save)
    menu2.deal_event(events.Event(events.EVENT_KEY_DOWN, key=events.K_ESCAPE))
    assert menu2.result_ids is None
    assert menu2.exit_ is False


def test_game_script_host_runs_team_select_before_formal_battle(monkeypatch):
    from kys.game import script_host

    magic = MagicDef(ID=1, Name="掌", MagicType=1, HurtType=0, NeedMP=0,
                     Attack=(10,) * 10, SelectDistance=(1,) * 10)
    ally = RoleDef(ID=1, Name="我方", HP=100, MaxHP=100, Attack=10, Defence=10,
                   Speed=50, MagicID=(1,) + (-1,) * 9)
    enemy = RoleDef(ID=2, Name="敌方", HP=50, MaxHP=50, Attack=10, Defence=10,
                    Speed=10, MagicID=(1,) + (-1,) * 9)
    field = BattleFieldDef(ID=0)
    info = BattleInfoDef(
        ID=9, Name="选人战斗", BattleFieldID=0, Exp=66,
        TeamMate=(1, -1, -1, -1, -1, -1),
        AutoTeamMate=(-1, -1, -1, -1, -1, -1),
        TeamMateX=(30, 0, 0, 0, 0, 0), TeamMateY=(31, 0, 0, 0, 0, 0),
        Enemy=(2,) + (-1,) * 19, EnemyX=(34,) + (0,) * 19,
        EnemyY=(31,) + (0,) * 19,
    )
    content = DictContentRepository(
        roles=[ally, enemy], magics=[magic], items=[],
        battle_infos=[info], battle_fields=[field],
        constants=BattleConstants(), inventory=MemoryInventory(),
    )
    save = FakeSave([1, -1, -1, -1, -1, -1], role_ids=(1, 2))
    captured = {}
    menu_calls = []

    class FakeMenu:
        def __init__(self, s):
            menu_calls.append(s)
            self.roles = [(1, save.role_by_id[1])]
            self.result_ids = [1]

        def run(self):
            return 0

    class FakeBattle:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            self.settlement = SimpleNamespace(messages=["ok"])

        def run(self):
            return 0

    monkeypatch.setattr("kys.game.team_menu.TeamSelectMenu", FakeMenu)
    monkeypatch.setattr("kys.game.classic.ClassicBattle", FakeBattle)
    host = script_host.GameScriptHost(save)
    host.content_repo = content
    ok = host.battle(9, 0)
    assert ok is True
    assert menu_calls == [save]
    setup = captured["setup"]
    allies = [u for u in setup.units if u.Team == 0]
    assert [u.ID for u in allies] == [1]
    assert captured["formal"] is True
    assert save.write_calls
