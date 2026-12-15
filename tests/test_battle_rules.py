import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kys.game.battle import (
    BattleConstants,
    BattleFieldDef,
    BattleGrid,
    BattleInfoDef,
    BattleRules,
    BattleUnit,
    DictContentRepository,
    ItemDef,
    MagicDef,
    RoleDef,
    ScriptedRandom,
    SquareLayer,
    Towards,
    cal_distance,
    cal_role_pic,
    cal_towards,
    get_towards_position,
    is_out_line,
    is_out_screen,
    trunc_div,
)



def make_grid(earth=None, building=None, units=None):
    earth_values = [0] * 4096
    building_values = [0] * 4096
    for (x, y), value in (earth or {}).items():
        earth_values[x + y * 64] = value
    for (x, y), value in (building or {}).items():
        building_values[x + y * 64] = value
    field = BattleFieldDef(earth=tuple(earth_values), building=tuple(building_values))
    return BattleGrid(field, units or [])


def unit(unit_id=1, team=0, x=0, y=0, hp=100, **kwargs):
    values = dict(ID=unit_id, Team=team, X=x, Y=y, HP=hp, MaxHP=100, MP=100, MaxMP=100)
    values.update(kwargs)
    return BattleUnit(**values)


def test_geometry_helpers():
    assert cal_distance(2, 3, 5, 7) == 7
    assert cal_towards(0, 0, 0, -1) == Towards.RightUp
    assert cal_towards(0, 0, 1, 0) == Towards.RightDown
    assert cal_towards(0, 0, -1, 0) == Towards.LeftUp
    assert cal_towards(0, 0, 0, 1) == Towards.LeftDown
    assert cal_towards(0, 0, 0, 0) == Towards.None_
    assert get_towards_position(5, 5, Towards.RightUp) == (5, 4)
    assert get_towards_position(5, 5, Towards.RightDown) == (6, 5)
    assert get_towards_position(5, 5, Towards.LeftUp) == (4, 5)
    assert get_towards_position(5, 5, Towards.LeftDown) == (5, 6)
    assert get_towards_position(5, 5, Towards.None_) is None
    assert is_out_line(-1, 0) and is_out_line(64, 0) and not is_out_line(0, 63)
    assert is_out_screen(0, 0, 15, 19) is False
    assert is_out_screen(0, 0, 16, 0) is True
    assert is_out_screen(0, 0, 0, 20) is True
    assert trunc_div(7, 2) == 3
    assert trunc_div(-7, 2) == -3


def test_water_building_and_can_walk_follow_cpp():
    earth = {
        (1, 1): 358,
        (2, 1): 670,
        (3, 1): 522,
        (4, 1): 1022,
        (5, 1): 1324,
        (6, 1): 1348,
    }
    building = {(7, 1): 5000}
    grid = make_grid(earth=earth, building=building)
    assert grid.is_water(1, 1) is True
    assert grid.is_water(2, 1) is False
    assert grid.is_water(3, 1) is True
    assert grid.is_water(4, 1) is True
    assert grid.is_water(5, 1) is True
    assert grid.is_water(6, 1) is True
    assert grid.is_building(7, 1) is True
    assert grid.can_walk(1, 1) is False
    assert grid.can_walk(2, 1) is True
    assert grid.can_walk(7, 1) is False

    actor = unit(1, 0, 5, 5)
    ally = unit(2, 0, 6, 5)
    grid2 = make_grid(earth={(4, 5): 358}, building={(5, 4): 1},
                      units=[actor, ally])
    grid2.cal_select_layer(5, 5, 0, 0, 1)
    assert grid2.select_layer.data(5, 5) == 1
    assert grid2.select_layer.data(5, 6) == 0
    assert grid2.select_layer.data(4, 5) == -1
    assert grid2.select_layer.data(5, 4) == -1
    assert grid2.select_layer.data(6, 5) == -1
    assert grid2.can_select(5, 6) is True
    assert grid2.can_select(6, 5) is False


def test_select_layer_mode0_near_enemy_and_step():
    actor = unit(1, 0, 5, 5)
    enemy = unit(2, 1, 8, 5)
    grid = make_grid(units=[actor, enemy])
    grid.cal_select_layer(5, 5, 0, 0, 2)
    assert grid.select_layer.data(5, 5) == 2
    assert grid.select_layer.data(6, 5) == 1
    assert grid.select_layer.data(5, 4) == 1
    assert grid.select_layer.data(7, 5) == 0
    assert grid.select_layer.data(3, 5) == 0
    assert grid.select_layer.data(2, 5) == -1
    assert grid.can_select(7, 5) is True
    assert grid.can_select(8, 5) is False
    assert grid.role_at(5, 5) is actor
    assert grid.role_at(9, 9) is None


def test_select_layer_modes_1_2_3_4():
    grid = make_grid()
    grid.cal_select_layer(5, 5, 0, 1, 2)
    assert grid.select_layer.data(5, 5) == 2
    assert grid.select_layer.data(6, 5) == 1
    assert grid.select_layer.data(7, 5) == 0
    assert grid.select_layer.data(7, 6) == -1
    assert grid.select_layer.data(4, 5) == 1

    grid.cal_select_layer(5, 5, 0, 2)
    assert grid.select_layer.data(0, 0) == 0
    assert grid.select_layer.data(63, 63) == 0

    grid.cal_select_layer(5, 5, 0, 3, 2)
    assert grid.select_layer.data(5, 5) == -1
    assert grid.select_layer.data(5, 7) == 0
    assert grid.select_layer.data(5, 8) == -1
    assert grid.select_layer.data(7, 5) == 0
    assert grid.select_layer.data(8, 5) == -1
    assert grid.select_layer.data(6, 6) == -1

    grid.cal_select_layer(5, 5, 0, 4)
    assert grid.select_layer.data(5, 5) == 0
    assert grid.select_layer.data(5, 6) == -1


def test_select_layer_by_magic():
    grid = make_grid()
    magic_point = MagicDef(AttackAreaType=0, SelectDistance=(2,) * 10)
    grid.cal_select_layer_by_magic(5, 5, 0, magic_point, 0)
    assert grid.select_layer.data(7, 5) == 0
    assert grid.select_layer.data(8, 5) == -1

    magic_line = MagicDef(AttackAreaType=1, SelectDistance=(1,) * 10)
    grid.cal_select_layer_by_magic(5, 5, 0, magic_line, 0)
    assert grid.select_layer.data(6, 5) == 0
    assert grid.select_layer.data(5, 5) == -1
    assert grid.select_layer.data(6, 6) == -1

    magic_cross = MagicDef(AttackAreaType=2)
    grid.cal_select_layer_by_magic(5, 5, 0, magic_cross, 0)
    assert grid.select_layer.data(5, 5) == 0
    assert grid.select_layer.data(6, 5) == -1

    magic_area = MagicDef(AttackAreaType=3, SelectDistance=(2,) * 10)
    grid.cal_select_layer_by_magic(5, 5, 0, magic_area, 0)
    assert grid.select_layer.data(7, 5) == 0


def test_effect_layer_all_area_types():
    grid = make_grid()
    magic = MagicDef(AttackAreaType=0, SelectDistance=(2,) * 10, AttackDistance=(2,) * 10)
    grid.cal_effect_layer(5, 5, 7, 6, magic, 0)
    assert grid.have_effect(7, 6) is True
    assert grid.have_effect(7, 5) is False

    line = MagicDef(AttackAreaType=1, SelectDistance=(2,) * 10)
    grid.cal_effect_layer(5, 5, 7, 5, line, 0)
    assert grid.have_effect(6, 5) is True
    assert grid.have_effect(7, 5) is True
    assert grid.have_effect(4, 5) is False
    assert grid.have_effect(5, 5) is False
    assert grid.have_effect(6, 6) is False

    line_down = MagicDef(AttackAreaType=1, SelectDistance=(2,) * 10)
    grid.cal_effect_layer(5, 5, 5, 7, line_down, 0)
    assert grid.have_effect(5, 6) is True
    assert grid.have_effect(5, 7) is True
    assert grid.have_effect(5, 4) is False

    cross = MagicDef(AttackAreaType=2, SelectDistance=(2,) * 10)
    grid.cal_effect_layer(5, 5, 5, 5, cross, 0)
    assert grid.have_effect(5, 5) is True
    assert grid.have_effect(6, 5) is True
    assert grid.have_effect(3, 5) is True
    assert grid.have_effect(5, 6) is True
    assert grid.have_effect(5, 3) is True
    assert grid.have_effect(7, 5) is True
    assert grid.have_effect(8, 5) is False
    assert grid.have_effect(4, 4) is False

    area = MagicDef(AttackAreaType=3, SelectDistance=(2,) * 10, AttackDistance=(1,) * 10)
    grid.cal_effect_layer(5, 5, 7, 7, area, 0)
    assert grid.have_effect(6, 6) is True
    assert grid.have_effect(7, 7) is True
    assert grid.have_effect(8, 8) is True
    assert grid.have_effect(5, 7) is False
    assert grid.have_effect(9, 7) is False


def test_in_effect_respects_act_team():
    actor = unit(1, 0, 5, 5, ActTeam=0)
    ally = unit(2, 0, 6, 5)
    enemy = unit(3, 1, 6, 5)
    grid = make_grid(units=[actor, ally, enemy])
    grid.effect_layer.set_data(6, 5, 0)
    assert grid.in_effect(actor, ally) is True
    assert grid.in_effect(actor, enemy) is False
    actor.ActTeam = 1
    assert grid.in_effect(actor, ally) is False
    assert grid.in_effect(actor, enemy) is True


def test_distance_layer_bfs_and_obstacle():
    grid = make_grid(building={(6, 5): 1})
    layer = grid.cal_distance_layer(5, 5)
    assert layer.data(5, 5) == 0
    assert layer.data(6, 5) == 65
    assert layer.data(5, 6) == 1
    assert layer.data(7, 5) == 4
    assert layer.data(7, 6) == 3


def test_cal_role_pic_matches_cpp():
    frames = [5, 4, 0, 0, 0]
    assert cal_role_pic(frames, 2) == 10
    assert cal_role_pic(frames, 2, 0, 1) == 11
    assert cal_role_pic(frames, 2, 1, 0) == 28
    assert cal_role_pic(frames, 2, 1, 2) == 30
    assert cal_role_pic(frames, 2, 2, 0) == 10
    assert cal_role_pic(frames, 2, 7, 0) == 10
    assert cal_role_pic([0, 0, 0, 0, 0], 3) == 3


def make_rules(magics=(), items=(), rng_values=(), constants=None):
    roles = []
    content = DictContentRepository(roles=roles, magics=list(magics), items=list(items),
                                    constants=constants or BattleConstants())
    rng = ScriptedRandom(list(rng_values))
    return BattleRules(content, rng), rng


def test_action_and_move_step():
    item_speed = ItemDef(ID=1, AddSpeed=15)
    item_speed2 = ItemDef(ID=2, AddSpeed=30)
    rules, _ = make_rules(items=[item_speed, item_speed2])
    assert rules.cal_action_step(0) == 1
    assert rules.cal_action_step(14) == 1
    assert rules.cal_action_step(15) == 2
    assert rules.cal_action_step(29) == 2
    assert rules.cal_action_step(30) == 3
    u = unit(Speed=30)
    assert rules.cal_move_step(u) == 3
    u.Equip0 = 1
    assert rules.cal_move_step(u) == 4
    u.Equip1 = 2
    assert rules.cal_move_step(u) == 6
    u.Moved = 1
    assert rules.cal_move_step(u) == 0


def test_cal_magic_hurt_normal_formula():
    magic = MagicDef(ID=7, Name="掌", HurtType=0, NeedMP=20,
                     Attack=(30,) + (0,) * 9)
    items = [ItemDef(ID=1, AddAttack=10), ItemDef(ID=2, AddDefence=5)]
    rules, rng = make_rules(magics=[magic], items=items, rng_values=[0.4, 0.6])
    r1 = unit(1, 0, 0, 0, Attack=40, MP=100, MagicID=[7] + [-1] * 9)
    r2 = unit(2, 1, 2, 0, Defence=20, Equip1=2)
    r1.Equip0 = 1
    assert rules.cal_magic_hurt(r1, r2, magic) == 29

    rules2, _ = make_rules(magics=[magic], rng_values=[0.3])
    low_mp = unit(1, 0, 0, 0, Attack=40, MP=10, MagicID=[7] + [-1] * 9)
    target = unit(2, 1, 0, 0, Defence=20)
    assert rules2.cal_magic_hurt(low_mp, target, magic) == 4

    rules3, _ = make_rules(magics=[magic], rng_values=[0.0, 0.9, 0.5])
    weak = unit(1, 0, 0, 0, Attack=20, MP=100, MagicID=[7] + [-1] * 9)
    tank = unit(2, 1, 0, 0, Defence=25)
    assert rules3.cal_magic_hurt(weak, tank, magic) == 6


def test_cal_magic_hurt_mp_level_cap():
    magic = MagicDef(ID=7, Name="掌", HurtType=0, NeedMP=10,
                     Attack=(0, 90) + (0,) * 8)
    rules, _ = make_rules(magics=[magic], rng_values=[0.5, 0.5])
    r1 = unit(1, 0, 0, 0, Attack=20, MP=35, MagicID=[7] + [-1] * 9,
              MagicLevel=[700] + [0] * 9)
    r2 = unit(2, 1, 1, 0, Defence=0)
    assert rules.cal_magic_hurt(r1, r2, magic) == 50


def test_cal_magic_hurt_mp_drain_formula():
    magic = MagicDef(ID=8, Name="吸", HurtType=1, NeedMP=20,
                     HurtMP=(50,) + (0,) * 9)
    rules, _ = make_rules(magics=[magic], rng_values=[0.2, 0.7])
    r1 = unit(1, 0, 0, 0, MP=100, MagicID=[8] + [-1] * 9)
    r2 = unit(2, 1, 1, 0)
    assert rules.cal_magic_hurt(r1, r2, magic) == 45

    weak_magic = MagicDef(ID=8, Name="吸", HurtType=1, NeedMP=20,
                          HurtMP=(5,) + (0,) * 9)
    rules2, _ = make_rules(magics=[weak_magic], rng_values=[0.1, 0.8, 0.4])
    r3 = unit(1, 0, 0, 0, MP=100, MagicID=[8] + [-1] * 9)
    assert rules2.cal_magic_hurt(r3, r2, weak_magic) == 5

    zero_magic = MagicDef(ID=9, HurtType=2)
    rules3, _ = make_rules(magics=[zero_magic], rng_values=[])
    assert rules3.cal_magic_hurt(r3, r2, zero_magic) == 0


def test_magic_hurt_all_enemies_normal_and_drain():
    magic = MagicDef(ID=7, HurtType=0, NeedMP=0,
                     Attack=(0,) * 10)
    rules, _ = make_rules(magics=[magic], rng_values=[0.5, 0.5])
    r = unit(1, 0, 2, 2, Attack=30, MP=100, MagicID=[7] + [-1] * 9)
    enemy = unit(2, 1, 3, 2, Defence=10, HP=100, MaxHP=100)
    other_enemy = unit(3, 1, 10, 10, Defence=10)
    ally = unit(4, 0, 2, 3)
    grid = make_grid(units=[r, enemy, other_enemy, ally])
    grid.effect_layer.set_data(3, 2, 0)
    total = rules.cal_magic_hurt_all_enemies(r, magic, grid)
    assert total == 20
    assert enemy.Show.BattleHurt == 20
    assert enemy.Show.ProgressChange == -4
    assert r.ExpGot == 20
    assert enemy.HP == 100
    assert other_enemy.Show.BattleHurt == 0
    assert enemy.MP == 100

    enemy2 = unit(2, 1, 3, 2, Defence=10, HP=20, MaxHP=100)
    rules2, _ = make_rules(magics=[magic], rng_values=[0.5, 0.5])
    r2 = unit(1, 0, 2, 2, Attack=30, MP=100, MagicID=[7] + [-1] * 9)
    grid2 = make_grid(units=[r2, enemy2])
    grid2.effect_layer.set_data(3, 2, 0)
    assert rules2.cal_magic_hurt_all_enemies(r2, magic, grid2) == 20
    assert r2.ExpGot == 30

    drain = MagicDef(ID=8, HurtType=1, NeedMP=0, HurtMP=(30,) + (0,) * 9)
    rules3, _ = make_rules(magics=[drain], rng_values=[0.5, 0.5])
    r3 = unit(1, 0, 2, 2, MP=50, MaxMP=100, MagicID=[8] + [-1] * 9)
    e3 = unit(2, 1, 3, 2, MP=80, MaxMP=100)
    grid3 = make_grid(units=[r3, e3])
    grid3.effect_layer.set_data(3, 2, 0)
    assert rules3.cal_magic_hurt_all_enemies(r3, drain, grid3) == 30
    assert e3.MP == 50
    assert r3.MP == 80
    assert r3.ExpGot == 15
    assert e3.Show.BattleHurt == 30


def test_magic_hurt_all_enemies_simulation():
    magic = MagicDef(ID=7, HurtType=0, NeedMP=0, Attack=(0,) * 10)
    rules, _ = make_rules(magics=[magic], rng_values=[0.5, 0.5])
    r = unit(1, 0, 2, 2, Attack=30, MP=100, AttackTwice=1,
             MagicID=[7] + [-1] * 9)
    enemy = unit(2, 1, 3, 2, Defence=10, HP=20, MaxHP=100)
    grid = make_grid(units=[r, enemy])
    grid.effect_layer.set_data(3, 2, 0)
    total = rules.cal_magic_hurt_all_enemies(r, magic, grid, simulation=True)
    assert total == 25
    assert enemy.Show.BattleHurt == 0
    assert enemy.HP == 20
    assert r.ExpGot == 0

    drain = MagicDef(ID=8, HurtType=1, NeedMP=0, HurtMP=(30,) + (0,) * 9)
    rules2, _ = make_rules(magics=[drain], rng_values=[0.5, 0.5])
    r2 = unit(1, 0, 2, 2, MP=100, MagicID=[8] + [-1] * 9)
    e2 = unit(2, 1, 3, 2, HP=20, MaxHP=100)
    grid2 = make_grid(units=[r2, e2])
    grid2.effect_layer.set_data(3, 2, 0)
    assert rules2.cal_magic_hurt_all_enemies(r2, drain, grid2, simulation=True) == 6


def test_hidden_weapon_hurt():
    item = ItemDef(ID=30, AddHP=10)
    rules, _ = make_rules(items=[item], rng_values=[0.2, 0.7])
    r1 = unit(1, 0, 0, 0, HiddenWeapon=50)
    r2 = unit(2, 1, 2, 0)
    assert rules.cal_hidden_weapon_hurt(r1, r2, item) == 35

    rules2, _ = make_rules(items=[item], rng_values=[0.2, 0.7])
    r3 = unit(1, 0, 0, 0, HiddenWeapon=50)
    r4 = unit(2, 1, 11, 0)
    assert rules2.cal_hidden_weapon_hurt(r3, r4, item) == 12

    rules3, _ = make_rules(items=[ItemDef(ID=31, AddHP=100)], rng_values=[0.9, 0.0])
    weak = unit(1, 0, 0, 0, HiddenWeapon=0)
    target = unit(2, 1, 1, 0)
    assert rules3.cal_hidden_weapon_hurt(weak, target, ItemDef(ID=31, AddHP=100)) == 1


def test_medicine_detox_and_poison():
    rules, _ = make_rules(constants=BattleConstants(Poison=100))
    doctor = unit(1, 0, 0, 0, Medicine=20, Detoxification=20, UsePoison=30)
    target = unit(2, 0, 0, 0, HP=90, MaxHP=100, Poison=20)
    assert rules.medicine(doctor, target) == 10
    assert target.HP == 100
    assert rules.medicine(doctor, target) == 0
    assert rules.medicine(doctor, None) == 0

    assert rules.detoxification(doctor, target) == -6
    assert target.Poison == 14
    target.Poison = 95
    assert rules.use_poison(doctor, target) == 5
    assert target.Poison == 100
    assert rules.detoxification(unit(Detoxification=400), target) == -100
    assert target.Poison == 0
    assert rules.use_poison(doctor, None) == 0


def test_rest_formula():
    rules, _ = make_rules(constants=BattleConstants(PhysicalPower=100))
    u = unit(PhysicalPower=98, HP=50, MaxHP=100, MP=10, MaxMP=50)
    rules.rest(u)
    assert u.PhysicalPower == 100
    assert u.HP == 55
    assert u.MP == 12

    u2 = unit(PhysicalPower=200, HP=0, MaxHP=99, MP=0, MaxMP=99)
    rules.rest(u2)
    assert u2.PhysicalPower == 100
    assert u2.HP == 4
    assert u2.MP == 4
