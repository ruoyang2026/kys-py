import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle import (
    ActionKind,
    BattleConstants,
    BattleGrid,
    BattleRules,
    BattleSession,
    BattleUnit,
    Command,
    DictContentRepository,
    ItemDef,
    MagicDef,
    MemoryInventory,
    ScriptedRandom,
    StdRandom,
)


class ConstantRandom:
    def __init__(self, value=0.0):
        self.value = value

    def set_seed(self, seed=None):
        pass

    def rand(self):
        return self.value

    def rand_int(self, n):
        return int(self.rand() * n)

    def rand_int_range(self, n1, n2):
        return n1 + int(self.rand() * (n2 - n1))


def make_content(magics=(), items=(), inventory=None, constants=None):
    return DictContentRepository(magics=list(magics), items=list(items),
                                 constants=constants or BattleConstants(),
                                 inventory=inventory or MemoryInventory(slots=32))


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


def make_session(units, magics=(), items=(), inventory=None, rng=None):
    content = make_content(magics, items, inventory)
    grid = BattleGrid(None, units)
    session = BattleSession(content, grid, inventory=content.inventory(),
                            rng=rng or ScriptedRandom([]))
    session.start()
    return session


def test_available_actions_visibility():
    content = make_content()
    grid = BattleGrid(None, [])
    session = BattleSession(content, grid, rng=ScriptedRandom([]))
    unit = make_unit(PhysicalPower=100, Medicine=10, UsePoison=10,
                     Detoxification=10, HiddenWeapon=16,
                     MagicID=[1] + [-1] * 9)
    cmds = session.commands
    assert cmds.available_actions(unit) == [
        ActionKind.MOVE, ActionKind.MAGIC, ActionKind.USE_POISON,
        ActionKind.DETOXIFICATION, ActionKind.MEDICINE,
        ActionKind.HIDDEN_WEAPON, ActionKind.DRUG, ActionKind.STATUS,
        ActionKind.AUTO, ActionKind.REST,
    ]
    unit.Moved = 1
    unit.PhysicalPower = 29
    actions = cmds.available_actions(unit)
    assert ActionKind.MOVE not in actions
    assert ActionKind.MAGIC in actions
    assert ActionKind.USE_POISON not in actions
    assert ActionKind.DETOXIFICATION not in actions
    unit.PhysicalPower = 9
    actions = cmds.available_actions(unit)
    assert ActionKind.MAGIC not in actions
    assert ActionKind.DRUG in actions
    unit.HiddenWeapon = 15
    unit.PhysicalPower = 100
    assert ActionKind.HIDDEN_WEAPON not in cmds.available_actions(unit)


def test_move_command_and_partial_turn():
    actor = make_unit(1, 0, 5, 5, speed=60)
    enemy = make_unit(2, 1, 20, 20, speed=10, HP=100, MaxHP=100)
    session = make_session([actor, enemy])
    assert session.acting is actor
    outcome = session.execute(Command(ActionKind.MOVE, actor, move_x=6, move_y=6))
    assert outcome.cancelled is False
    assert outcome.acted is False
    assert actor.X == 6 and actor.Y == 6
    assert actor.Moved == 1
    assert actor.PhysicalPower == 98
    assert actor.ExpGot == 1
    assert outcome.move_path[-1] == (6, 6)
    assert session.acting is actor
    bad = session.execute(Command(ActionKind.MOVE, actor, move_x=6, move_y=7))
    assert bad.cancelled is True
    assert actor.X == 6 and actor.Y == 6
    rest = session.execute(Command(ActionKind.REST, actor))
    assert rest.acted is True
    assert actor.Acted == 1
    assert session.acting is enemy


def test_magic_command_damage_mp_level_and_rotation():
    magic = MagicDef(ID=7, Name="掌", MagicType=1, EffectID=9, SoundID=3,
                     HurtType=0, AttackAreaType=0, NeedMP=10,
                     Attack=(30,) + (0,) * 9,
                     SelectDistance=(1,) * 10)
    actor = make_unit(1, 0, 5, 5, speed=100, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, HP=100, MaxHP=100, Defence=10)
    session = make_session([actor, enemy], magics=[magic],
                           rng=ScriptedRandom([0.5, 0.5, 0.0]))
    command = Command(ActionKind.MAGIC, actor, magic_id=7,
                      action_x=6, action_y=5)
    outcome = session.execute(command)
    assert outcome.cancelled is False
    assert outcome.acted is True
    assert outcome.title == "掌"
    assert outcome.effect_id == 9 and outcome.sound_id == 3
    assert enemy.HP == 50
    assert actor.MP == 90
    assert actor.PhysicalPower == 97
    assert actor.MagicLevel[0] == 1
    assert actor.ExpGot == 50
    assert session.acting is enemy


def test_magic_cancel_does_not_act():
    magic = MagicDef(ID=7, Name="掌", NeedMP=10, Attack=(30,) + (0,) * 9,
                     SelectDistance=(1,) * 10)
    actor = make_unit(1, 0, 5, 5, speed=100, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 20, 20, speed=10)
    session = make_session([actor, enemy], magics=[magic], rng=ScriptedRandom([]))
    outcome = session.execute(Command(ActionKind.MAGIC, actor, magic_id=7,
                                      action_x=20, action_y=20))
    assert outcome.cancelled is True
    assert actor.Acted == 0
    assert actor.MP == 100
    assert session.acting is actor


def test_medicine_detox_poison_commands():
    def build():
        actor = make_unit(1, 0, 5, 5, speed=100, Medicine=30,
                          Detoxification=30, UsePoison=30)
        ally = make_unit(2, 0, 6, 5, speed=10, HP=40, MaxHP=100, Poison=40)
        enemy = make_unit(3, 1, 4, 5, speed=5, HP=100, MaxHP=100)
        return make_session([actor, ally, enemy], rng=ScriptedRandom([])), actor, ally, enemy

    session, actor, ally, enemy = build()
    med = session.execute(Command(ActionKind.MEDICINE, actor, action_x=6, action_y=5))
    assert med.acted is True
    assert ally.HP == 70
    assert actor.PhysicalPower == 95
    assert actor.ExpGot == 30
    assert session.acting is ally

    session, actor, ally, enemy = build()
    det = session.execute(Command(ActionKind.DETOXIFICATION, actor, action_x=6, action_y=5))
    assert det.acted is True
    assert ally.Poison == 30
    assert actor.PhysicalPower == 95
    assert actor.ExpGot == -10

    session, actor, ally, enemy = build()
    poison = session.execute(Command(ActionKind.USE_POISON, actor, action_x=4, action_y=5))
    assert poison.acted is True
    assert enemy.Poison == 10
    assert actor.PhysicalPower == 97
    assert actor.ExpGot == 10


def test_rest_poison_after_action():
    actor = make_unit(1, 0, 5, 5, speed=100, HP=50, MaxHP=100,
                      Poison=30, AntiPoison=0)
    enemy = make_unit(2, 1, 20, 20, speed=10)
    session = make_session([actor, enemy])
    outcome = session.execute(Command(ActionKind.REST, actor))
    assert outcome.acted is True
    assert actor.HP == 45
    assert actor.Poison == 30
    assert session.acting is enemy


def test_hidden_weapon_and_drug_commands():
    weapon = ItemDef(ID=30, Name="飞刀", ItemType=4, AddHP=10,
                     HiddenWeaponEffectID=15)
    drug = ItemDef(ID=40, Name="金创药", ItemType=3, AddHP=20, AddMP=5,
                   AddAttack=3, AddMaxHP=50)
    inventory = MemoryInventory([(30, 2), (40, 1)], slots=8)
    actor = make_unit(1, 0, 5, 5, speed=100, HiddenWeapon=50, HP=50, MaxHP=100)
    enemy = make_unit(2, 1, 6, 5, speed=10, HP=100, MaxHP=100)
    session = make_session([actor, enemy], items=[weapon, drug],
                           inventory=inventory,
                           rng=ScriptedRandom([0.5, 0.5, 0.5, 0.5]))
    hidden = session.execute(Command(ActionKind.HIDDEN_WEAPON, actor,
                                     item_id=30, action_x=6, action_y=5))
    assert hidden.acted is True
    assert enemy.HP == 60
    assert actor.PhysicalPower == 95
    assert actor.ExpGot == 40
    assert inventory.count(30) == 1
    assert session.acting is enemy

    actor2 = make_unit(3, 0, 5, 6, speed=100, HP=50, MaxHP=100)
    enemy2 = make_unit(4, 1, 20, 20, speed=10)
    session2 = make_session([actor2, enemy2], items=[weapon, drug],
                            inventory=inventory, rng=ScriptedRandom([]))
    drug_out = session2.execute(Command(ActionKind.DRUG, actor2, item_id=40))
    assert drug_out.acted is True
    assert actor2.HP == 70
    assert actor2.MP == 100
    assert actor2.MaxHP == 150
    assert actor2.Attack == 53
    assert inventory.count(40) == 0


def test_status_and_auto_do_not_end_turn():
    actor = make_unit(1, 0, 5, 5, speed=100)
    enemy = make_unit(2, 1, 10, 10, speed=10)
    session = make_session([actor, enemy])
    status = session.execute(Command(ActionKind.STATUS, actor))
    assert status.show_status is True
    assert status.acted is False
    assert session.acting is actor
    auto = session.execute(Command(ActionKind.AUTO, actor))
    assert auto.acted is False
    assert all(u.Auto == 1 for u in session.order)
    assert session.acting is actor


def test_ai_plans_move_magic_hidden_and_drug():
    magic = MagicDef(ID=7, Name="掌", MagicType=1, HurtType=0,
                     AttackAreaType=0, NeedMP=10,
                     Attack=(60,) + (0,) * 9, SelectDistance=(2,) * 10,
                     AttackDistance=(0,) * 10)
    actor = make_unit(1, 0, 5, 5, speed=100, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9, Morality=0)
    enemy = make_unit(2, 1, 6, 5, speed=10, HP=100, MaxHP=100, Defence=10)
    session = make_session([actor, enemy], magics=[magic],
                           rng=ConstantRandom(0.0))
    kind = session.ai.auto_select(actor)
    assert kind == ActionKind.MOVE
    assert actor.AI_Action == int(ActionKind.MAGIC)
    assert actor.AI_Magic == 7
    assert (actor.AI_ActionX, actor.AI_ActionY) == (6, 5)
    move_cmd = session.ai_command(actor)
    assert move_cmd.kind == ActionKind.MOVE
    turn = session.execute(move_cmd)
    assert turn.cancelled is False
    cmd = session.ai_command(actor)
    assert cmd.kind == ActionKind.MAGIC
    assert cmd.magic_id == 7

    far_actor = make_unit(3, 0, 5, 5, speed=30)
    far_enemy = make_unit(4, 1, 20, 5, speed=10)
    session2 = make_session([far_actor, far_enemy], rng=ConstantRandom(0.0))
    kind2 = session2.ai.auto_select(far_actor)
    assert kind2 == ActionKind.MOVE
    old_dis = abs(far_actor.X - far_enemy.X) + abs(far_actor.Y - far_enemy.Y)
    new_dis = abs(far_actor.AI_MoveX - far_enemy.X) + abs(far_actor.AI_MoveY - far_enemy.Y)
    assert new_dis < old_dis

    weapon = ItemDef(ID=30, Name="飞刀", ItemType=4, AddHP=0,
                     HiddenWeaponEffectID=15)
    inv = MemoryInventory([(30, 3)], slots=8)
    h_actor = make_unit(5, 0, 5, 5, speed=100, HiddenWeapon=50,
                        PhysicalPower=100)
    h_enemy = make_unit(6, 1, 6, 5, speed=10, HP=100, MaxHP=100)
    session3 = make_session([h_actor, h_enemy], items=[weapon], inventory=inv,
                            rng=ConstantRandom(0.0))
    kind3 = session3.ai.auto_select(h_actor)
    assert h_actor.AI_Action == int(ActionKind.HIDDEN_WEAPON)
    assert h_actor.AI_Item == 30
    if kind3 == ActionKind.MOVE:
        session3.execute(session3.ai_command(h_actor))
        kind3 = session3.ai.auto_select(h_actor)
    assert kind3 == ActionKind.HIDDEN_WEAPON

    drug = ItemDef(ID=40, Name="药", ItemType=3, AddHP=50)
    inv2 = MemoryInventory([(40, 1)], slots=8)
    d_actor = make_unit(7, 0, 5, 5, speed=100, HP=10, MaxHP=100, Morality=0)
    d_enemy = make_unit(8, 1, 20, 20, speed=10)
    session4 = make_session([d_actor, d_enemy], items=[drug], inventory=inv2,
                            rng=ConstantRandom(0.0))
    first_kind = session4.ai.auto_select(d_actor)
    if first_kind == ActionKind.MOVE:
        cmd4 = session4.ai_command(d_actor)
        session4.execute(cmd4)
        second_kind = session4.ai.auto_select(d_actor)
        assert second_kind == ActionKind.DRUG
    else:
        assert first_kind == ActionKind.DRUG
    assert d_actor.AI_Item == 40


def test_full_ai_battle_finishes():
    magic = MagicDef(ID=7, Name="掌", MagicType=1, HurtType=0,
                     AttackAreaType=0, NeedMP=10,
                     Attack=(300,) + (0,) * 9, SelectDistance=(2,) * 10,
                     AttackDistance=(0,) * 10)
    items = [ItemDef(ID=40, Name="药", ItemType=3, AddHP=30),
             ItemDef(ID=30, Name="镖", ItemType=4, AddHP=0,
                     HiddenWeaponEffectID=15)]

    def build(seed):
        inv = MemoryInventory([(40, 2)], slots=8)
        allies = [
            make_unit(1, 0, 5, 5, speed=80, Attack=50, MP=100, HP=100, MaxHP=100,
                      MagicID=[7] + [-1] * 9, Morality=0),
            make_unit(2, 0, 4, 5, speed=60, Attack=50, MP=100, HP=100, MaxHP=100,
                      MagicID=[7] + [-1] * 9, Morality=0),
        ]
        enemies = [
            make_unit(3, 1, 6, 5, speed=70, Attack=50, MP=100, HP=100, MaxHP=100,
                      MagicID=[7] + [-1] * 9, Morality=0,
                      TakingItem=[30, -1, -1, -1], TakingItemCount=[1, 0, 0, 0]),
            make_unit(4, 1, 7, 5, speed=50, Attack=50, MP=100, HP=100, MaxHP=100,
                      MagicID=[7] + [-1] * 9, Morality=0),
        ]
        content = make_content([magic], items, inv)
        grid = BattleGrid(None, allies + enemies)
        session = BattleSession(content, grid, inventory=inv, rng=StdRandom(seed))
        session.start()
        return session

    def run(session):
        steps = 0
        while not session.finished and steps < 400:
            actor = session.acting
            assert actor is not None
            cmd = session.ai_command(actor)
            assert cmd is not None
            session.execute(cmd)
            steps += 1
        return steps

    s1 = build(123)
    steps1 = run(s1)
    assert s1.finished is True
    assert s1.result in (0, 1)
    assert steps1 < 400

    s2 = build(123)
    steps2 = run(s2)
    assert s2.finished is True
    assert s2.result == s1.result
    assert steps2 == steps1
