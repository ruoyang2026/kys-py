import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle import (
    BattleConstants,
    BattleFieldDef,
    BattleGrid,
    BattleSession,
    DictContentRepository,
    ItemDef,
    MagicDef,
    MemoryInventory,
    RoleDef,
    SaveContentRepository,
    StdRandom,
    random_battle_setup,
)
from kys.game.save import Save

GAME = os.environ.get("KYS_GAME", os.path.join(ROOT, "assets", "game"))


def make_content():
    magic = MagicDef(
        ID=1, Name="掌", MagicType=1, EffectID=9, SoundID=0,
        HurtType=0, AttackAreaType=0, NeedMP=10,
        Attack=(120,) * 10, SelectDistance=(1,) * 10, AttackDistance=(0,) * 10,
    )
    drug = ItemDef(ID=50, Name="金创药", ItemType=3, AddHP=50, AddMP=20)
    weapon = ItemDef(ID=60, Name="飞刀", ItemType=4, HiddenWeaponEffectID=15)
    roles = [
        RoleDef(
            ID=i + 1, Name=f"侠客{i}", HeadID=i % 8,
            HP=100, MaxHP=100, MP=100, MaxMP=100,
            Attack=50, Defence=10, Speed=20 + i,
            PhysicalPower=100, Medicine=10, UsePoison=10,
            Detoxification=10, HiddenWeapon=10,
            MagicID=(1,) + (-1,) * 9,
        )
        for i in range(16)
    ]
    return DictContentRepository(
        roles=roles, magics=[magic], items=[drug, weapon],
        constants=BattleConstants(), inventory=MemoryInventory(),
    )


def snapshot(setup):
    units = [
        (u.ID, u.Name, u.Team, u.X, u.Y, u.HP, u.MaxHP, u.MP, u.MaxMP,
         u.PhysicalPower, u.HiddenWeapon, u.Medicine, u.UsePoison,
         u.Detoxification, tuple(u.TakingItem), tuple(u.TakingItemCount))
        for u in setup.units
    ]
    inv = sorted((s.item_id, s.count) for s in setup.inventory.entries())
    return units, inv


def test_random_setup_deterministic_teams_magic_and_items():
    content = make_content()
    s1 = random_battle_setup(content, 123, ally_count=3, enemy_count=3,
                             field_id=None)
    s2 = random_battle_setup(make_content(), 123, ally_count=3, enemy_count=3,
                             field_id=None)
    assert snapshot(s1) == snapshot(s2)
    assert len(s1.units) == 6
    assert s1.ally_count == 3 and s1.enemy_count == 3
    assert sum(1 for u in s1.units if u.Team == 0) == 3
    assert sum(1 for u in s1.units if u.Team == 1) == 3
    assert len({u.ID for u in s1.units}) == 6
    positions = {(u.X, u.Y) for u in s1.units}
    assert len(positions) == 6
    for u in s1.units:
        assert content.magic(u.MagicID[0]) is not None
        assert u.HP == u.MaxHP and u.MP == u.MaxMP
        assert u.PhysicalPower == 100
        assert u.HiddenWeapon >= 30 and u.Medicine >= 30
        assert 0 <= u.X < 64 and 0 <= u.Y < 64
        if u.Team == 1:
            assert 50 in u.TakingItem and 60 in u.TakingItem
            assert u.TakingItemCount[u.TakingItem.index(50)] == 2
            assert u.TakingItemCount[u.TakingItem.index(60)] == 2
    inv = {(s.item_id, s.count) for s in s1.inventory.entries()}
    assert (50, 3) in inv and (60, 3) in inv

    s3 = random_battle_setup(content, 124, ally_count=3, enemy_count=3,
                             field_id=None)
    assert snapshot(s3) != snapshot(s1)


def test_random_setup_scenarios_and_obstacle_placement():
    content = make_content()
    duel = random_battle_setup(content, 1, scenario="duel", field_id=None)
    assert len(duel.units) == 2
    assert duel.ally_count == 1 and duel.enemy_count == 1
    large = random_battle_setup(content, 1, scenario="6v6", field_id=None)
    assert len(large.units) == 12
    assert large.ally_count == 6 and large.enemy_count == 6
    assert len({u.ID for u in large.units}) == 12

    earth = [0] * 4096
    building = [0] * 4096
    earth[34 + 31 * 64] = 358
    building[30 + 31 * 64] = 1
    field = BattleFieldDef(earth=tuple(earth), building=tuple(building))
    setup = random_battle_setup(content, 7, ally_count=1, enemy_count=1,
                                field=field)
    grid = BattleGrid(field, [])
    for u in setup.units:
        assert (u.X, u.Y) not in {(30, 31), (34, 31)}
        assert grid.can_walk(u.X, u.Y)
    assert len({(u.X, u.Y) for u in setup.units}) == 2


def test_random_setup_seed_reproduces_full_ai_battle():
    def run(seed):
        content = make_content()
        setup = random_battle_setup(content, seed, scenario="3v3",
                                    field_id=None)
        grid = BattleGrid(setup.field, setup.units)
        session = BattleSession(content, grid, inventory=setup.inventory,
                                rng=StdRandom(seed))
        session.start()
        messages = []
        steps = 0
        while not session.finished and steps < 500:
            actor = session.acting
            assert actor is not None
            command = session.ai_command(actor)
            assert command is not None
            outcome = session.execute(command)
            messages.extend(outcome.messages)
            steps += 1
        return session.finished, session.result, steps, messages

    r1 = run(42)
    r2 = run(42)
    assert r1[0] is True
    assert r1[1] in (0, 1)
    assert r1[2] < 500
    assert r1 == r2


@pytest.mark.skipif(not os.path.exists(os.path.join(GAME, "save", "0.zip")),
                    reason="no save data")
def test_real_save_random_setup():
    save = Save(GAME)
    assert save.load(0)
    repo = SaveContentRepository(save, game_dir=GAME)
    setup = random_battle_setup(repo, seed=77, scenario="3v3", field_id=5)
    assert len(setup.units) == 6
    assert len({u.ID for u in setup.units}) == 6
    assert setup.field is not None
    assert len(setup.field.earth) == 4096
    grid = BattleGrid(setup.field, [])
    for u in setup.units:
        assert repo.magic(u.MagicID[0]) is not None or any(
            repo.magic(mid) is not None for mid in u.MagicID if mid > 0)
        assert not grid.is_building(u.X, u.Y)
        assert not grid.is_water(u.X, u.Y)
    entries = {(s.item_id, s.count) for s in setup.inventory.entries()}
    assert entries
    enemies = [u for u in setup.units if u.Team == 1]
    assert enemies
    for u in enemies:
        assert any(iid >= 0 and cnt > 0 for iid, cnt in zip(u.TakingItem, u.TakingItemCount))
