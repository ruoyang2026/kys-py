import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle import (
    ActionKind,
    ActionTimeline,
    BattleConstants,
    BattleGrid,
    BattleSession,
    BattleUnit,
    BlockAnimation,
    Command,
    DictContentRepository,
    ItemDef,
    MagicDef,
    MemoryInventory,
    ScriptedRandom,
)


class ConstantRandom:
    def __init__(self, value=0.5):
        self.value = value

    def set_seed(self, seed=None):
        pass

    def rand(self):
        return self.value

    def rand_int(self, n):
        return int(self.rand() * n)

    def rand_int_range(self, n1, n2):
        return n1 + int(self.rand() * (n2 - n1))


def make_content(magics=(), items=()):
    return DictContentRepository(
        magics=list(magics), items=list(items), constants=BattleConstants(),
        inventory=MemoryInventory(slots=32),
    )


def make_unit(unit_id=1, team=0, x=0, y=0, speed=50, **kwargs):
    values = dict(
        ID=unit_id, Name=f"unit{unit_id}", Team=team, X=x, Y=y,
        Speed=speed, HP=100, MaxHP=100, MP=100, MaxMP=100,
        PhysicalPower=100, Attack=50, Defence=10, Medicine=0,
        UsePoison=0, Detoxification=0, AntiPoison=0, HiddenWeapon=0,
        MagicID=[-1] * 10, MagicLevel=[0] * 10,
        TakingItem=[-1] * 4, TakingItemCount=[0] * 4,
    )
    values.update(kwargs)
    return BattleUnit(**values)


def make_session(units, content, expedition33=True, easy_block=False, rng=None):
    grid = BattleGrid(None, units)
    session = BattleSession(
        content, grid, inventory=content.inventory(),
        rng=rng or ConstantRandom(0.5),
        expedition33=expedition33, easy_block=easy_block,
    )
    session.start()
    return session


def magic_fixture(**kwargs):
    values = dict(
        ID=7, Name="掌", MagicType=1, EffectID=9, HurtType=0,
        AttackAreaType=0, NeedMP=0, Attack=(30,) + (0,) * 9,
        SelectDistance=(1,) * 10, AttackDistance=(0,) * 10,
    )
    values.update(kwargs)
    return MagicDef(**values)


def test_expedition_shield_initialization_and_absorb():
    magic = magic_fixture()
    content = make_content([magic])
    ally = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, Level=25, MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content)
    assert ally.Sheild == 0
    assert enemy.Sheild == 3
    enemy.Sheild = 1
    outcome = session.execute(Command(ActionKind.MAGIC, ally, magic_id=7,
                                      action_x=6, action_y=5))
    assert outcome.acted is True
    assert outcome.blocked is False
    assert enemy.Sheild == 0
    assert enemy.HP == 100
    assert all(c.hp_delta == 0 for hit in outcome.hits for c in hit.changes)
    outcome2 = session.execute(Command(ActionKind.MAGIC, ally, magic_id=7,
                                       action_x=6, action_y=5))
    assert enemy.HP == 50


def test_expedition_player_timing_success_pierces_and_boosts():
    magic = magic_fixture()
    content = make_content([magic])
    ally = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content)
    enemy.Sheild = 1
    cmd = Command(ActionKind.MAGIC, ally, magic_id=7, action_x=6, action_y=5,
                  timing_success=True, timing_decided=True)
    outcome = session.execute(cmd)
    assert outcome.timing_success is True
    assert enemy.HP == 50
    assert enemy.Sheild == 0
    assert "完美" not in "".join(outcome.messages) or outcome.timing_success

    ally2 = make_unit(3, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy2 = make_unit(4, 1, 6, 5, speed=10, MagicID=[7] + [-1] * 9)
    session2 = make_session([ally2, enemy2], content)
    enemy2.Sheild = 0
    cmd2 = Command(ActionKind.MAGIC, ally2, magic_id=7, action_x=6, action_y=5,
                   timing_success=True, timing_decided=True)
    outcome2 = session2.execute(cmd2)
    assert enemy2.HP == 0


def test_expedition_enemy_block_shield_gain_and_counter():
    magic = magic_fixture()
    content = make_content([magic])
    ally = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9,
                     Attack=50, Defence=10)
    enemy = make_unit(2, 1, 6, 5, speed=10, Attack=50, Defence=10,
                      MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content)
    assert enemy.Sheild == 1
    ally.Sheild = 0
    cmd = Command(ActionKind.MAGIC, enemy, magic_id=7, action_x=5, action_y=5,
                  timing_success=True, timing_decided=True)
    outcome = session.execute(cmd)
    assert outcome.blocked is True
    assert ally.HP == 100
    assert ally.Sheild == 1
    assert enemy.Sheild == 0
    assert enemy.HP == 100

    ally2 = make_unit(3, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9,
                      Attack=50, Defence=10)
    enemy2 = make_unit(4, 1, 6, 5, speed=10, Attack=50, Defence=10,
                       MagicID=[7] + [-1] * 9)
    session2 = make_session([ally2, enemy2], content)
    enemy2.Sheild = 0
    outcome2 = session2.execute(Command(
        ActionKind.MAGIC, enemy2, magic_id=7, action_x=5, action_y=5,
        timing_success=True, timing_decided=True))
    assert outcome2.blocked is True
    assert ally2.HP == 100
    assert ally2.Sheild == 1
    assert enemy2.HP == 50
    assert outcome2.counter_magics


def test_expedition_easy_block_and_attack_twice_single_hit():
    magic = magic_fixture()
    content = make_content([magic])
    ally = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content, easy_block=True)
    enemy.Sheild = 0
    outcome = session.execute(Command(ActionKind.MAGIC, enemy, magic_id=7,
                                      action_x=5, action_y=5))
    assert outcome.blocked is True
    assert ally.HP == 100
    assert ally.Sheild == 1

    ally2 = make_unit(3, 0, 5, 5, speed=100, AttackTwice=1,
                      MagicID=[7] + [-1] * 9)
    enemy2 = make_unit(4, 1, 6, 5, speed=10, HP=200, MaxHP=200,
                       MagicID=[7] + [-1] * 9)
    session2 = make_session([ally2, enemy2], content)
    enemy2.Sheild = 0
    out = session2.execute(Command(ActionKind.MAGIC, ally2, magic_id=7,
                                   action_x=6, action_y=5))
    assert len(out.hits) == 1
    assert enemy2.HP == 150


def test_expedition_hidden_weapon_shield_block_and_counter():
    weapon = ItemDef(ID=30, Name="飞刀", ItemType=4, AddHP=10,
                     HiddenWeaponEffectID=15)
    magic = magic_fixture()
    content = make_content([magic], [weapon])
    inv = MemoryInventory([(30, 5)], slots=8)
    content._inventory = inv
    ally = make_unit(1, 0, 5, 5, speed=100, HiddenWeapon=50,
                     MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, HP=100, MaxHP=100,
                      MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content)
    enemy.Sheild = 1
    out = session.execute(Command(ActionKind.HIDDEN_WEAPON, ally, item_id=30,
                                  action_x=6, action_y=5))
    assert enemy.HP == 100 and enemy.Sheild == 0
    out2 = session.execute(Command(ActionKind.HIDDEN_WEAPON, ally, item_id=30,
                                   action_x=6, action_y=5))
    assert enemy.HP == 60

    ally2 = make_unit(3, 0, 5, 5, speed=100,
                      MagicID=[7] + [-1] * 9)
    enemy2 = make_unit(4, 1, 6, 5, speed=10, HiddenWeapon=50,
                       MagicID=[7] + [-1] * 9)
    inv2 = MemoryInventory([(30, 5)], slots=8)
    content2 = DictContentRepository(
        magics=[magic], items=[weapon], constants=BattleConstants(),
        inventory=inv2)
    session2 = make_session([ally2, enemy2], content2)
    enemy2.Sheild = 0
    blocked = session2.execute(Command(
        ActionKind.HIDDEN_WEAPON, enemy2, item_id=30, action_x=5, action_y=5,
        timing_success=True, timing_decided=True))
    assert blocked.blocked is True
    assert ally2.HP == 100
    assert ally2.Sheild == 1
    assert enemy2.HP == 50


def test_block_and_perfect_presentation_sequences():
    magic = magic_fixture()
    content = make_content([magic])
    ally = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content)
    enemy.Sheild = 0
    positions = {id(ally): (5, 5), id(enemy): (6, 5)}
    blocked = session.execute(Command(
        ActionKind.MAGIC, enemy, magic_id=7, action_x=5, action_y=5,
        timing_success=True, timing_decided=True))
    assert blocked.blocked is True
    assert blocked.blocked_roles == [ally]
    ba = BlockAnimation(blocked, lambda u: [10, 0, 0, 0, 0],
                        lambda eid: 3, positions, mode="block")
    assert ba.take_sounds() == ["atk10"]
    phases = set()
    saw_light = saw_point = False
    saw_offset = False
    for _ in range(120):
        if ba.tick():
            break
        phases.add(ba.display_phase)
        if ba.light_overlay() is not None:
            saw_light = True
        if ba.point_effects():
            saw_point = True
        if ba.offset(ally) != (0, 0):
            saw_offset = True
        if ba.display_phase == "light":
            assert ba.role_pic(ally) is not None
    assert ba.done is True
    assert {"light", "dodge", "rush", "effect"} <= phases
    assert saw_light and saw_point and saw_offset

    ally2 = make_unit(3, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy2 = make_unit(4, 1, 6, 5, speed=10, MagicID=[7] + [-1] * 9)
    session2 = make_session([ally2, enemy2], content)
    enemy2.Sheild = 0
    positions2 = {id(ally2): (5, 5), id(enemy2): (6, 5)}
    perfect = session2.execute(Command(
        ActionKind.MAGIC, ally2, magic_id=7, action_x=6, action_y=5,
        timing_success=True, timing_decided=True))
    assert perfect.timing_success is True and perfect.blocked is False
    assert perfect.timing_roles == [enemy2]
    bp = BlockAnimation(perfect, lambda u: [10, 0, 0, 0, 0],
                        lambda eid: 3, positions2, mode="perfect")
    assert bp.take_sounds() == ["atk10"]
    phases = set()
    saw_layer = False
    saw_offset = False
    for _ in range(80):
        if bp.tick():
            break
        phases.add(bp.display_phase)
        if bp.layer_effects():
            saw_layer = True
        if bp.offset(ally2) != (0, 0):
            saw_offset = True
        if bp.display_phase in ("back", "rush"):
            assert bp.role_pic(ally2) is not None
    assert bp.done is True
    assert {"back", "rush", "effect"} <= phases
    assert saw_layer and saw_offset


def test_timeline_style_fallback_depends_on_expedition33():
    magic = magic_fixture()
    content = make_content([magic])
    ally = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, MagicID=[7] + [-1] * 9)
    session = make_session([ally, enemy], content)
    outcome = session.execute(Command(ActionKind.MAGIC, ally, magic_id=7,
                                      action_x=6, action_y=5))
    counts = [0, 0, 3, 0, 0]
    tl_plain = ActionTimeline(outcome, counts, effect_frames=1,
                              face_towards=1)
    assert tl_plain.frame_count == 0
    assert tl_plain.actor_pic() is None
    tl_33 = ActionTimeline(outcome, counts, effect_frames=1,
                           face_towards=1, expedition33=True)
    assert tl_33.style == 2
    assert tl_33.frame_count == 3
    assert tl_33.actor_pic() is not None
