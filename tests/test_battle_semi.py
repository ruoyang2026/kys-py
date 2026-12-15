import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle import (
    ActionKind,
    BattleConstants,
    BattleGrid,
    BattleSession,
    BattleUnit,
    Command,
    DictContentRepository,
    MagicDef,
    MemoryInventory,
    ScriptedRandom,
    StdRandom,
    trunc_div,
)


def make_content(magics=()):
    return DictContentRepository(
        magics=list(magics), constants=BattleConstants(),
        inventory=MemoryInventory(slots=32),
    )


def make_unit(unit_id=1, team=0, x=0, y=0, speed=40, **kwargs):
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


def make_session(units, content=None, semi_real=True, rng=None):
    content = content or make_content()
    grid = BattleGrid(None, units)
    session = BattleSession(content, grid, inventory=content.inventory(),
                            rng=rng or ScriptedRandom([]), semi_real=semi_real)
    session.start()
    return session


def test_semi_sort_order_and_initial_actor():
    content = make_content()
    a = make_unit(1, 0, speed=100)
    b = make_unit(2, 1, speed=10)
    classic = make_session([a, b], content, semi_real=False)
    assert [u.ID for u in classic.order] == [1, 2]
    assert classic.acting is a
    a2 = make_unit(1, 0, speed=100)
    b2 = make_unit(2, 1, speed=10)
    semi = make_session([a2, b2], content, semi_real=True)
    assert [u.ID for u in semi.order] == [2, 1]
    assert semi.acting is None


def test_semi_progress_accumulation_threshold_and_order_selection():
    a = make_unit(1, 0, speed=40)
    b = make_unit(2, 1, speed=20)
    session = make_session([a, b], semi_real=True)
    assert [u.ID for u in session.order] == [2, 1]
    a.Progress = 1000
    b.Progress = 0
    assert session.advance_atb() is None
    assert a.Progress == 1000 + trunc_div(40, 4)
    assert b.Progress == 0 + trunc_div(20, 4)
    assert session.acting is None
    ready = session.advance_atb()
    assert ready is a
    assert session.acting is a
    assert a.Progress == 1010
    assert b.Progress == 5

    a.Progress = 1200
    b.Progress = 1500
    session.acting = None
    ready = session.advance_atb()
    assert ready is b
    assert session.acting is b


def test_semi_acted_action_subtracts_progress_and_resets_acts():
    a = make_unit(1, 0, speed=40, HP=100, MaxHP=100, Poison=30)
    b = make_unit(2, 1, speed=20)
    session = make_session([a, b], semi_real=True)
    a.Progress = 1010
    b.Progress = 0
    b.Acted = 1
    b.Moved = 1
    assert session.advance_atb() is a
    outcome = session.execute(Command(ActionKind.REST, a))
    assert outcome.acted is True
    assert a.Progress == 10
    assert a.Acted == 0
    assert a.Moved == 0
    assert b.Acted == 0
    assert b.Moved == 0
    assert a.HP == 90
    assert session.acting is None
    assert [u.ID for u in session.order] == [2, 1]


def test_semi_move_does_not_consume_progress_or_end_ready_turn():
    a = make_unit(1, 0, x=5, y=5, speed=40)
    b = make_unit(2, 1, x=20, y=20, speed=20)
    session = make_session([a, b], semi_real=True)
    a.Progress = 1010
    b.Progress = 0
    b.Acted = 1
    b.Moved = 1
    assert session.advance_atb() is a
    outcome = session.execute(Command(ActionKind.MOVE, a, move_x=6, move_y=5))
    assert outcome.cancelled is False
    assert outcome.acted is False
    assert a.X == 6 and a.Y == 5
    assert a.Moved == 1
    assert a.Progress == 1010
    assert b.Acted == 1 and b.Moved == 1
    assert session.acting is None
    assert session.advance_atb() is a
    rest = session.execute(Command(ActionKind.REST, a))
    assert rest.acted is True
    assert a.Progress == 10
    assert b.Acted == 0 and b.Moved == 0


def test_semi_full_ai_battle_finishes_deterministically():
    magic = MagicDef(
        ID=7, Name="掌", MagicType=1, HurtType=0, AttackAreaType=0,
        NeedMP=10, Attack=(300,) * 10, SelectDistance=(1,) * 10,
    )

    def build(seed):
        allies = [
            make_unit(1, 0, 5, 5, speed=80, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9),
            make_unit(2, 0, 4, 5, speed=60, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9),
        ]
        enemies = [
            make_unit(3, 1, 6, 5, speed=70, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9),
            make_unit(4, 1, 7, 5, speed=50, Attack=50, MP=100,
                      MagicID=[7] + [-1] * 9),
        ]
        content = make_content([magic])
        grid = BattleGrid(None, allies + enemies)
        session = BattleSession(content, grid, inventory=content.inventory(),
                                rng=StdRandom(seed), semi_real=True)
        session.start()
        return session

    def run(seed):
        session = build(seed)
        steps = 0
        actions = 0
        while not session.finished and steps < 5000:
            actor = session.advance_atb()
            steps += 1
            if actor is None:
                continue
            command = session.ai_command(actor)
            assert command is not None
            session.execute(command)
            actions += 1
        return session.finished, session.result, steps, actions

    r1 = run(2024)
    r2 = run(2024)
    assert r1[0] is True
    assert r1[1] in (0, 1)
    assert r1[2] < 5000
    assert r1[3] > 0
    assert r1 == r2
