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
    Command,
    DictContentRepository,
    ItemDef,
    MagicDef,
    MemoryInventory,
    ScriptedRandom,
)


def make_content(magics=(), items=(), inventory=None):
    return DictContentRepository(magics=list(magics), items=list(items),
                                 constants=BattleConstants(),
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


def magic_fixture(**kwargs):
    values = dict(
        ID=7, Name="掌", MagicType=1, EffectID=9, SoundID=3,
        HurtType=0, AttackAreaType=0, NeedMP=10,
        Attack=(30,) + (0,) * 9, SelectDistance=(1,) * 10,
        AttackDistance=(0,) * 10,
    )
    values.update(kwargs)
    return MagicDef(**values)


def test_timeline_frames_effect_float_and_gradual_values():
    magic = magic_fixture()
    actor = make_unit(1, 0, 5, 5, speed=100, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, Defence=10)
    content = make_content([magic])
    grid = BattleGrid(None, [actor, enemy])
    session = BattleSession(content, grid, inventory=content.inventory(),
                            rng=ScriptedRandom([0.5, 0.5, 0.0]))
    session.start()
    start_values = {id(u): (u.HP, u.MP, u.Poison) for u in [actor, enemy]}
    positions = {id(u): (u.X, u.Y) for u in [actor, enemy]}
    outcome = session.execute(Command(ActionKind.MAGIC, actor, magic_id=7,
                                      action_x=6, action_y=5))
    assert enemy.HP == 50
    hits = outcome.hits
    assert len(hits) == 1
    assert any(c.unit is enemy and c.hp_delta == -50 for c in hits[0].changes)
    assert (6, 5) in outcome.effect_cells

    tl = ActionTimeline(outcome, [5, 4, 0, 0, 0], effect_frames=3,
                        face_towards=1, start_values=start_values,
                        positions=positions)
    assert tl.style == 1
    assert tl.frame_count == 4
    assert tl.hit_frame == 2
    assert tl.display_value(enemy, "hp") == 100
    assert tl.display_value(actor, "mp") == 100

    sounds = []
    pics = []
    effect_frames = []
    shown_hp = []
    hit_tick = None
    for tick in range(1, 60):
        done = tl.tick()
        sounds.extend(tl.take_sounds())
        pics.append(tl.actor_pic())
        effect_frames.append(tl.effect_frame)
        shown_hp.append(tl.display_value(enemy, "hp"))
        if tl.floats and hit_tick is None:
            hit_tick = tick
            assert tl.floats[0].text == "-50"
            assert tl.floats[0].color == (255, 20, 20)
        if done:
            break
    assert hit_tick == 3
    assert sounds[:3] == ["atk03", "atk01", "e09"]
    assert pics[:4] == [24, 25, 26, 27]
    assert effect_frames[2] == 0
    assert effect_frames[3] == 1
    assert shown_hp[:2] == [100, 100]
    assert shown_hp[2] == 100
    assert shown_hp[3] == 92
    assert tl.display_value(enemy, "hp") == 50
    assert tl.display_value(actor, "mp") == 90
    assert tl.done is True
    assert tl.actor_pic() is None


def test_timeline_death_fade_and_snapshot_position():
    magic = magic_fixture(Attack=(300,) + (0,) * 9)
    actor = make_unit(1, 0, 5, 5, speed=100, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, HP=40, MaxHP=40)
    content = make_content([magic])
    grid = BattleGrid(None, [actor, enemy])
    session = BattleSession(content, grid, inventory=content.inventory(),
                            rng=ScriptedRandom([0.5, 0.5, 0.0]))
    session.start()
    start_values = {id(u): (u.HP, u.MP, u.Poison) for u in [actor, enemy]}
    positions = {id(u): (u.X, u.Y) for u in [actor, enemy]}
    outcome = session.execute(Command(ActionKind.MAGIC, actor, magic_id=7,
                                      action_x=6, action_y=5))
    assert enemy not in session.order
    assert enemy.X == -1 and enemy.Y == -1
    assert any(c.unit is enemy and c.hp_delta < 0
               for c in outcome.hits[0].changes)

    tl = ActionTimeline(outcome, [10, 0, 0, 0, 0], effect_frames=2,
                        face_towards=1, start_values=start_values,
                        positions=positions)
    assert tl.dead_units == [enemy]
    assert tl.position(enemy) == (6, 5)
    assert tl.alpha_for(enemy) == 255
    saw_fade = False
    alphas = []
    for _ in range(80):
        if tl.tick():
            break
        if tl.fading:
            saw_fade = True
            alphas.append(tl.alpha_for(enemy))
    assert saw_fade
    assert alphas[0] == 255
    assert 230 in alphas
    assert tl.done is True
    assert tl.alpha_for(enemy) == 0
    assert tl.display_value(enemy, "hp") == 0


def test_timeline_multi_hit_attack_twice():
    magic = magic_fixture()
    actor = make_unit(1, 0, 5, 5, speed=100, Attack=50, MP=100,
                      AttackTwice=1, MagicID=[7] + [-1] * 9)
    enemy = make_unit(2, 1, 6, 5, speed=10, Defence=10, HP=200, MaxHP=200)
    content = make_content([magic])
    grid = BattleGrid(None, [actor, enemy])
    session = BattleSession(content, grid, inventory=content.inventory(),
                            rng=ScriptedRandom([0.5, 0.5, 0.0, 0.5, 0.5, 0.0]))
    session.start()
    start_values = {id(u): (u.HP, u.MP, u.Poison) for u in [actor, enemy]}
    positions = {id(u): (u.X, u.Y) for u in [actor, enemy]}
    outcome = session.execute(Command(ActionKind.MAGIC, actor, magic_id=7,
                                      action_x=6, action_y=5))
    assert len(outcome.hits) == 2
    for hit in outcome.hits:
        assert any(c.unit is enemy and c.hp_delta == -50 for c in hit.changes)
    assert enemy.HP == 100
    assert actor.MP == 80

    tl = ActionTimeline(outcome, [5, 4, 0, 0, 0], effect_frames=2,
                        face_towards=1, start_values=start_values,
                        positions=positions)
    for _ in range(100):
        if tl.tick():
            break
    assert tl.done is True
    assert tl.display_value(actor, "mp") == 80
    assert tl.display_value(enemy, "hp") == 100


def test_timeline_drug_no_action_animation():
    drug = ItemDef(ID=40, Name="金创药", ItemType=3, AddHP=20)
    inventory = MemoryInventory([(40, 1)], slots=8)
    actor = make_unit(1, 0, 5, 5, speed=100, HP=50, MaxHP=100)
    enemy = make_unit(2, 1, 20, 20, speed=10)
    content = make_content(items=[drug], inventory=inventory)
    grid = BattleGrid(None, [actor, enemy])
    session = BattleSession(content, grid, inventory=inventory,
                            rng=ScriptedRandom([]))
    session.start()
    start_values = {id(u): (u.HP, u.MP, u.Poison) for u in [actor, enemy]}
    positions = {id(u): (u.X, u.Y) for u in [actor, enemy]}
    outcome = session.execute(Command(ActionKind.DRUG, actor, item_id=40))
    assert outcome.style == -1
    assert outcome.hits[0].changes[0].hp_delta == 20
    tl = ActionTimeline(outcome, [10, 0, 0, 0, 0], effect_frames=0,
                        face_towards=1, start_values=start_values,
                        positions=positions)
    assert tl.actor_pic() is None
    assert tl.display_value(actor, "hp") == 50
    for _ in range(20):
        if tl.tick():
            break
    assert tl.done is True
    assert tl.actor_pic() is None
    assert tl.display_value(actor, "hp") == 70


def test_magic_data_change_flows_to_range_damage_effect_and_title():
    def run(magic, enemy_x):
        actor = make_unit(1, 0, 5, 5, speed=100, Attack=50, MP=100,
                          MagicID=[7] + [-1] * 9)
        enemy = make_unit(2, 1, enemy_x, 5, speed=10, Defence=10)
        content = make_content([magic])
        grid = BattleGrid(None, [actor, enemy])
        session = BattleSession(content, grid, inventory=content.inventory(),
                                rng=ScriptedRandom([0.5, 0.5, 0.0]))
        session.start()
        session.commands.fill_select_layer(actor, ActionKind.MAGIC, magic)
        selectable = grid.can_select(enemy_x, 5)
        outcome = session.execute(Command(ActionKind.MAGIC, actor, magic_id=7,
                                          action_x=enemy_x, action_y=5))
        return outcome, enemy, selectable, session

    old = magic_fixture(Name="旧招", Attack=(30,) + (0,) * 9,
                        SelectDistance=(1,) * 10, EffectID=9)
    new = magic_fixture(Name="新招", Attack=(90,) + (0,) * 9,
                        SelectDistance=(2,) * 10, EffectID=14)

    out_old, enemy_old, sel_old, _ = run(old, 6)
    out_new, enemy_new, sel_new, _ = run(new, 6)
    assert sel_old and sel_new
    assert out_old.title == "旧招" and out_new.title == "新招"
    assert out_old.effect_id == 9 and out_new.effect_id == 14
    assert enemy_old.HP == 50
    assert enemy_new.HP == 30

    out_rng_old, enemy_rng_old, sel_rng_old, session_old = run(old, 7)
    out_rng_new, enemy_rng_new, sel_rng_new, _ = run(new, 7)
    assert sel_rng_old is False and out_rng_old.cancelled is True
    assert sel_rng_new is True and out_rng_new.acted is True
    assert enemy_rng_old.HP == 100
    assert enemy_rng_new.HP < 100
    assert session_old.acting is not None
