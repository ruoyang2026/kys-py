import os
import sys
from types import SimpleNamespace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.framework.script import ScriptVM
from kys.game.battle import (
    BattleConstants,
    BattleFieldDef,
    BattleGrid,
    BattleInfoDef,
    BattleSession,
    BattleUnit,
    DictContentRepository,
    ItemDef,
    MagicDef,
    MemoryInventory,
    RoleDef,
    ScriptedRandom,
    formal_battle_setup,
    run_formal_battle_headless,
    settle_battle,
    sync_units_to_save,
)
from kys.game.save import ROLE_FIELDS


def make_unit(unit_id=1, team=0, speed=50, **kwargs):
    values = dict(
        ID=unit_id, Name=f"unit{unit_id}", Team=team, X=0, Y=0,
        Speed=speed, HP=100, MaxHP=100, MP=100, MaxMP=100,
        PhysicalPower=100, Attack=10, Defence=10, Level=1, Exp=0,
        IncLife=2, Medicine=0, UsePoison=0, Detoxification=0,
        AntiPoison=0, Fist=0, Sword=0, Knife=0, Unusual=0,
        HiddenWeapon=0, IQ=0, MagicID=[-1] * 10, MagicLevel=[0] * 10,
        TakingItem=[-1] * 4, TakingItemCount=[0] * 4,
    )
    values.update(kwargs)
    return BattleUnit(**values)


def make_session(units, content, rng_values=()):
    grid = BattleGrid(None, units)
    session = BattleSession(content, grid, inventory=content.inventory(),
                            rng=ScriptedRandom(list(rng_values)))
    session.start()
    return session


class FakeSave:
    def __init__(self, team):
        self.base = SimpleNamespace(Team=list(team))
        self.role_by_id = {}
        self.role_list = []
        self.bag = []
        self.slot = 0
        self.story = {}
        self.write_calls = []

    def add_role(self, role_id, **fields):
        row = {name: 0 for name in ROLE_FIELDS}
        row.update(ID=role_id, Name=f"role{role_id}")
        row.update(fields)
        self.role_by_id[role_id] = row
        self.role_list.append(row)
        return row

    def write(self, *args, **kwargs):
        self.write_calls.append((args, kwargs))
        return True


def test_settle_battle_exp_share_and_level_up():
    content = DictContentRepository(constants=BattleConstants(), inventory=MemoryInventory())
    ally = make_unit(1, 0, speed=100, Level=1, Exp=90, HP=100, MaxHP=100,
                     MP=100, MaxMP=100, Speed=100, Attack=10, Defence=10,
                     IncLife=2, PhysicalPower=100)
    enemy = make_unit(2, 1, speed=10, HP=50, MaxHP=50, Attack=1)
    session = make_session([ally, enemy], content, rng_values=[0, 0, 0, 0, 0])
    session.rules._level_up_list = [100] * 30
    session.result = 0
    settlement = settle_battle(session, battle_exp=50)
    assert settlement.exp_granted is True
    assert settlement.result == 0
    assert len(settlement.units) == 1
    entry = settlement.units[0]
    assert entry.unit is ally
    assert entry.exp_gained == 50
    assert ally.Level == 2
    assert ally.Exp == 40
    assert ally.ExpForMakeItem == 50
    assert entry.level_before == 1 and entry.level_after == 2
    assert entry.levels_gained == 1
    assert ally.MaxHP == 106
    assert ally.HP == 106
    assert ally.MaxMP == 120
    assert ally.MP == 120
    assert ally.PhysicalPower == 100


def test_settle_battle_practice_and_craft():
    practice = ItemDef(
        ID=70, Name="秘籍", ItemType=2, MagicID=1, NeedExp=5,
        NeedExpForMakeItem=50, NeedMaterial=60,
        MakeItem=(80, -1, -1, -1, -1), MakeItemCount=(2, 0, 0, 0, 0),
    )
    material = ItemDef(ID=60, Name="材料", ItemType=0)
    product = ItemDef(ID=80, Name="丹药", ItemType=3, AddHP=10)
    magic = MagicDef(ID=1, Name="掌", MagicType=1, Attack=(10,) * 10,
                     SelectDistance=(1,) * 10)
    inv = MemoryInventory([(60, 1)], slots=8)
    content = DictContentRepository(
        magics=[magic], items=[practice, material, product],
        constants=BattleConstants(), inventory=inv,
    )
    ally = make_unit(1, 0, speed=100, Level=1, Exp=0, ExpForItem=0,
                     PracticeItem=70, IQ=0, HP=100, MaxHP=100,
                     MagicID=[1] + [-1] * 9)
    enemy = make_unit(2, 1, speed=10, HP=50, MaxHP=50, Attack=1)
    session = make_session([ally, enemy], content, rng_values=[0.0])
    session.rules._level_up_list = [100000] * 30
    session.result = 0
    settlement = settle_battle(session, battle_exp=120)
    entry = settlement.units[0]
    assert ally.Exp == 60
    assert ally.ExpForItem == 25
    assert ally.ExpForMakeItem == 0
    assert ally.MagicLevel[0] == 100
    assert entry.practiced_item == 70
    assert entry.practice_times == 1
    assert entry.made_items == [(80, 2)]
    assert inv.count(60) == 0
    assert inv.count(80) == 2


def test_settle_battle_failure_exp_uses_initial_friends():
    content = DictContentRepository(constants=BattleConstants(), inventory=MemoryInventory())
    ally1 = make_unit(1, 0, speed=100, Exp=0, Attack=1)
    ally2 = make_unit(2, 0, speed=50, Exp=0, Attack=1)
    enemy = make_unit(3, 1, speed=10, HP=100, MaxHP=100)
    session = make_session([ally1, ally2, enemy], content)
    session.rules._level_up_list = [100000] * 30
    session.result = 1
    session.order[:] = [ally1, enemy]
    blocked = settle_battle(session, battle_exp=100, fail_exp=False)
    assert blocked.exp_granted is False
    assert ally1.Exp == 0 and ally2.Exp == 0
    settlement = settle_battle(session, battle_exp=100, fail_exp=True)
    assert settlement.exp_granted is True
    assert settlement.result == 1
    assert {id(e.unit) for e in settlement.units} == {id(ally1), id(ally2)}
    assert ally1.Exp == 50 and ally2.Exp == 50
    assert ally1.ExpGot == 50 and ally2.ExpGot == 50
    assert any("失敗" in message for message in settlement.messages)


def test_formal_battle_setup_and_headless_settlement():
    magic = MagicDef(ID=1, Name="掌", MagicType=1, EffectID=9, HurtType=0,
                     AttackAreaType=0, NeedMP=0, Attack=(300,) * 10,
                     SelectDistance=(1,) * 10)
    ally_role = RoleDef(
        ID=1, Name="我方", HeadID=0, HP=100, MaxHP=100, MP=100, MaxMP=100,
        Attack=50, Defence=10, Speed=100, PhysicalPower=100,
        MagicID=(1,) + (-1,) * 9,
    )
    enemy_role = RoleDef(
        ID=2, Name="敌方", HeadID=1, HP=30, MaxHP=30, MP=50, MaxMP=50,
        Attack=10, Defence=10, Speed=10, PhysicalPower=100,
        MagicID=(1,) + (-1,) * 9,
    )
    field = BattleFieldDef(ID=3)
    info = BattleInfoDef(
        ID=5, Name="测试战斗", BattleFieldID=3, Exp=100, Music=0,
        TeamMate=(1, -1, -1, -1, -1, -1),
        TeamMateX=(30, 0, 0, 0, 0, 0), TeamMateY=(31, 0, 0, 0, 0, 0),
        Enemy=(2, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1),
        EnemyX=(34,) + (0,) * 19, EnemyY=(31,) + (0,) * 19,
        AutoTeamMate=(-1, -1, -1, -1, -1, -1),
    )
    content = DictContentRepository(
        roles=[ally_role, enemy_role], magics=[magic], items=[],
        battle_infos=[info], battle_fields=[field],
        constants=BattleConstants(), inventory=MemoryInventory(),
    )
    save = FakeSave([1, -1, -1, -1, -1, -1])
    save.add_role(1, Level=1, Exp=0, HP=100, MaxHP=100, MagicLevel0=0)
    save.add_role(2, Level=1, Exp=0, HP=30, MaxHP=30)
    setup = formal_battle_setup(content, info, save=save,
                                inventory=MemoryInventory())
    assert setup.ally_count == 1 and setup.enemy_count == 1
    assert setup.battle_id == 5 and setup.battle_exp == 100
    assert setup.auto_allies is False
    allies = [u for u in setup.units if u.Team == 0]
    enemies = [u for u in setup.units if u.Team == 1]
    assert len(allies) == 1 and len(enemies) == 1
    assert (allies[0].X, allies[0].Y) == (30, 31)
    assert (enemies[0].X, enemies[0].Y) == (34, 31)
    assert allies[0].ID == 1 and enemies[0].ID == 2

    session, setup2, settlement = run_formal_battle_headless(
        content, save, info, seed=7)
    assert session.finished is True
    assert session.result == 0
    assert settlement.exp_granted is True
    assert settlement.exp_pool == 100
    ally_unit = next(u for u in session.friends)
    assert save.role_by_id[1]["Exp"] == ally_unit.Exp
    assert save.role_by_id[1]["Exp"] > 0

    info_auto = BattleInfoDef(
        ID=6, Name="自动队友", BattleFieldID=3, Exp=10,
        TeamMate=(-1, -1, -1, -1, -1, -1),
        AutoTeamMate=(1, -1, -1, -1, -1, -1),
        Enemy=(2, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1),
        EnemyX=(34,) + (0,) * 19, EnemyY=(31,) + (0,) * 19,
    )
    save_auto = FakeSave([-1] * 6)
    setup_auto = formal_battle_setup(content, info_auto, save=save_auto)
    assert setup_auto.auto_allies is True
    assert setup_auto.ally_count == 1

    info_bad = BattleInfoDef(
        ID=7, BattleFieldID=3,
        Enemy=tuple([-1] * 20),
    )
    with pytest.raises(ValueError):
        formal_battle_setup(content, info_bad, save=save)


def test_sync_units_to_save_updates_arrays():
    save = FakeSave([1, -1, -1, -1, -1, -1])
    save.add_role(1)
    unit = make_unit(1, 0, Level=3, Exp=123, HP=77, MaxHP=88, MP=11, MaxMP=22,
                     MagicID=[5] + [-1] * 9, MagicLevel=[200] + [0] * 9,
                     TakingItem=[9, -1, -1, -1], TakingItemCount=[4, 0, 0, 0])
    unit.EquipMagic = [1, 2, 3, 4]
    sync_units_to_save(save, [unit])
    row = save.role_by_id[1]
    assert row["Level"] == 3
    assert row["Exp"] == 123
    assert row["HP"] == 77 and row["MaxHP"] == 88
    assert row["MagicID0"] == 5
    assert row["MagicLevel0"] == 200
    assert row["TakingItem0"] == 9
    assert row["EquipMagic0"] == 1 and row["EquipMagic3"] == 4


def test_script_vm_battle_flags():
    class Host:
        def __init__(self, result):
            self.result = result
            self.calls = []
            self.said = []

        def battle(self, battle_id=0, get_exp=0):
            self.calls.append((battle_id, get_exp))
            return self.result

        def say(self, speaker, text):
            self.said.append(text)

    data = {"nodes": [
        {"op": "battle", "id": 3, "get_exp": 1,
         "win_label": "win", "lose_label": "lose"},
        {"op": "label", "name": "win"},
        {"op": "say", "speaker": "", "text": "win"},
        {"op": "end"},
        {"op": "label", "name": "lose"},
        {"op": "say", "speaker": "", "text": "lose"},
        {"op": "end"},
    ]}
    host = Host(True)
    ScriptVM(data, host, {}).run()
    assert host.calls == [(3, 1)]
    assert host.said == ["win"]

    host2 = Host(False)
    data["nodes"][0]["id"] = 4
    ScriptVM(data, host2, {}).run()
    assert host2.calls == [(4, 1)]
    assert host2.said == ["lose"]


def test_game_script_host_battle_glue(monkeypatch):
    from kys.game import script_host

    magic = MagicDef(ID=1, Name="掌", MagicType=1, HurtType=0, NeedMP=0,
                     Attack=(10,) * 10, SelectDistance=(1,) * 10)
    ally = RoleDef(ID=1, Name="我方", HP=100, MaxHP=100, Attack=10, Defence=10,
                   Speed=50, MagicID=(1,) + (-1,) * 9)
    enemy = RoleDef(ID=2, Name="敌方", HP=50, MaxHP=50, Attack=10, Defence=10,
                    Speed=10, MagicID=(1,) + (-1,) * 9)
    field = BattleFieldDef(ID=0)
    info = BattleInfoDef(
        ID=9, Name="脚本战斗", BattleFieldID=0, Exp=66,
        TeamMate=(1, -1, -1, -1, -1, -1),
        AutoTeamMate=(1, -1, -1, -1, -1, -1),
        TeamMateX=(30, 0, 0, 0, 0, 0), TeamMateY=(31, 0, 0, 0, 0, 0),
        Enemy=(2,) + (-1,) * 19, EnemyX=(34,) + (0,) * 19,
        EnemyY=(31,) + (0,) * 19,
    )
    content = DictContentRepository(
        roles=[ally, enemy], magics=[magic], items=[],
        battle_infos=[info], battle_fields=[field],
        constants=BattleConstants(), inventory=MemoryInventory(),
    )
    save = FakeSave([1, -1, -1, -1, -1, -1])
    save.add_role(1)
    captured = {}

    class FakeBattle:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            self.settlement = SimpleNamespace(messages=["结算消息"])

        def run(self):
            return 0

    monkeypatch.setattr("kys.game.classic.ClassicBattle", FakeBattle)
    host = script_host.GameScriptHost(save)
    host.content_repo = content
    ok = host.battle(9, 1)
    assert ok is True
    assert captured["formal"] is True
    assert captured["fail_exp"] is True
    assert captured["battle_info"].ID == 9
    assert host.last_settlement.messages == ["结算消息"]
    assert save.write_calls
    assert save.write_calls[-1][1]["roles"] is save.role_list
