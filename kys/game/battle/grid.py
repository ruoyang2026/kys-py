"""Ported from src/Scene.h, src/Scene.cpp, src/BattleScene.cpp @ dac70cb.

Pure map/layer queries. No rendering and no file access.
"""
from __future__ import annotations

from enum import IntEnum

from .model import BattleFieldDef

COORD_COUNT = 64
BATTLEMAP_COORD_COUNT = 64


class Towards(IntEnum):
    RightUp = 0
    RightDown = 1
    LeftUp = 2
    LeftDown = 3
    None_ = 4


def trunc_div(a: int, b: int) -> int:
    return int(a / b)


def cal_distance(x1: int, y1: int, x2: int, y2: int) -> int:
    return abs(x1 - x2) + abs(y1 - y2)


def cal_towards(x1: int, y1: int, x2: int, y2: int) -> int:
    d1 = y2 - y1
    d2 = x2 - x1
    dm = abs(d1) - abs(d2)
    if d1 != 0 or d2 != 0:
        if dm >= 0:
            if d1 < 0:
                return Towards.RightUp
            return Towards.LeftDown
        if d2 < 0:
            return Towards.LeftUp
        return Towards.RightDown
    return Towards.None_


def get_towards_position(x0: int, y0: int, tw: int) -> tuple[int, int] | None:
    if tw == Towards.None_:
        return None
    x1, y1 = x0, y0
    if tw == Towards.LeftUp:
        x1 -= 1
    elif tw == Towards.RightDown:
        x1 += 1
    elif tw == Towards.RightUp:
        y1 -= 1
    elif tw == Towards.LeftDown:
        y1 += 1
    return x1, y1


def is_out_line(x: int, y: int, size: int = COORD_COUNT) -> bool:
    return x < 0 or x >= size or y < 0 or y >= size


def is_out_screen(man_x: int, man_y: int, x: int, y: int) -> bool:
    return abs(man_x - x) >= 16 or abs(man_y - y) >= 20


def cal_role_pic(fight_frame, face_towards: int, style: int = -1, frame: int = 0) -> int:
    if style < 0 or style >= 5 or fight_frame[style] <= 0:
        style = -1
    if style == -1:
        for i in range(5):
            if fight_frame[i] > 0:
                return fight_frame[i] * face_towards
    else:
        total = 0
        for i in range(5):
            if i == style:
                return total + fight_frame[style] * face_towards + frame
            total += fight_frame[i] * 4
    return face_towards


class SquareLayer:
    def __init__(self, size: int = COORD_COUNT, fill: int = -1):
        self.size = size
        self._cells = [int(fill)] * (size * size)

    def data(self, x: int, y: int) -> int:
        return self._cells[x + self.size * y]

    def set_data(self, x: int, y: int, value: int) -> None:
        self._cells[x + self.size * y] = int(value)

    def set_all(self, value: int) -> None:
        self._cells = [int(value)] * (self.size * self.size)

    def get(self, x: int, y: int, default: int | None = None) -> int | None:
        if is_out_line(x, y, self.size):
            return default
        return self._cells[x + self.size * y]

    def cells(self) -> list[int]:
        return self._cells


class BattleGrid:
    def __init__(self, field: BattleFieldDef | None = None, units=None,
                 size: int = BATTLEMAP_COORD_COUNT):
        self.size = size
        total = size * size
        if field is not None:
            earth = list(field.earth)[:total]
            building = list(field.building)[:total]
        else:
            earth = []
            building = []
        if len(earth) < total:
            earth.extend([0] * (total - len(earth)))
        if len(building) < total:
            building.extend([0] * (total - len(building)))
        self.earth_layer = earth
        self.building_layer = building
        self.units = units if isinstance(units, list) else list(units or [])
        self.select_layer = SquareLayer(size, -1)
        self.effect_layer = SquareLayer(size, -1)

    def _active_units(self):
        for unit in self.units:
            if getattr(unit, "Dead", 0):
                continue
            if getattr(unit, "HP", 0) <= 0:
                continue
            if getattr(unit, "X", -1) < 0 or getattr(unit, "Y", -1) < 0:
                continue
            yield unit

    def role_at(self, x: int, y: int):
        for unit in self._active_units():
            if unit.X == x and unit.Y == y:
                return unit
        return None

    def is_role(self, x: int, y: int) -> bool:
        return self.role_at(x, y) is not None

    def is_building(self, x: int, y: int) -> bool:
        if is_out_line(x, y, self.size):
            return False
        return self.building_layer[x + self.size * y] > 0

    def is_water(self, x: int, y: int) -> bool:
        if is_out_line(x, y, self.size):
            return False
        num = trunc_div(self.earth_layer[x + self.size * y], 2)
        return ((179 <= num <= 181) or num == 261 or num == 511
                or (662 <= num <= 665) or num == 674)

    def can_walk(self, x: int, y: int) -> bool:
        if is_out_line(x, y, self.size) or self.is_building(x, y) or self.is_water(x, y) or self.is_role(x, y):
            return False
        return True

    def is_near_enemy(self, team: int, x: int, y: int) -> bool:
        for unit in self._active_units():
            if team != unit.Team and cal_distance(unit.X, unit.Y, x, y) <= 1:
                return True
        return False

    def cal_select_layer(self, x: int, y: int, team: int, mode: int, step: int = 0,
                         layer: SquareLayer | None = None) -> SquareLayer:
        target = self.select_layer if layer is None else layer
        if mode == 0:
            target.set_all(-1)
            target.set_data(x, y, step)
            stack = [(x, y)]
            count = 0
            while step >= 0:
                next_stack = []

                def check_next(px: int, py: int):
                    nonlocal count
                    if is_out_line(px, py, self.size):
                        return
                    if target.data(px, py) == -1 and self.can_walk(px, py):
                        target.set_data(px, py, step - 1)
                        next_stack.append((px, py))
                        count += 1

                for px, py in stack:
                    if not self.is_near_enemy(team, px, py) or (px == x and py == y):
                        check_next(px - 1, py)
                        check_next(px + 1, py)
                        check_next(px, py - 1)
                        check_next(px, py + 1)
                    if count >= self.size * self.size:
                        break
                if not next_stack:
                    break
                stack = next_stack
                step -= 1
        elif mode == 1:
            for ix in range(self.size):
                for iy in range(self.size):
                    target.set_data(ix, iy, step - cal_distance(ix, iy, x, y))
        elif mode == 2:
            target.set_all(0)
        elif mode == 3:
            for ix in range(self.size):
                for iy in range(self.size):
                    dx = abs(ix - x)
                    dy = abs(iy - y)
                    if (dx == 0 and dy <= step) or (dy == 0 and dx <= step):
                        target.set_data(ix, iy, 0)
                    else:
                        target.set_data(ix, iy, -1)
            target.set_data(x, y, -1)
        else:
            target.set_all(-1)
            target.set_data(x, y, 0)
        return target

    def cal_select_layer_by_magic(self, x: int, y: int, team: int, magic, level_index: int) -> SquareLayer:
        if magic.AttackAreaType == 0 or magic.AttackAreaType == 3:
            return self.cal_select_layer(x, y, team, 1, magic.SelectDistance[level_index])
        if magic.AttackAreaType == 1:
            return self.cal_select_layer(x, y, team, 3, magic.SelectDistance[level_index])
        return self.cal_select_layer(x, y, team, 4)

    def cal_effect_layer(self, x: int, y: int, select_x: int, select_y: int,
                         magic=None, level_index: int = 0) -> SquareLayer:
        self.effect_layer.set_all(-1)
        if magic is None or magic.AttackAreaType == 0:
            self.effect_layer.set_data(select_x, select_y, 0)
            return self.effect_layer
        if magic.AttackAreaType == 1:
            tw = cal_towards(x, y, select_x, select_y)
            dis = magic.SelectDistance[level_index]
            for ix in range(x - dis, x + dis + 1):
                for iy in range(y - dis, y + dis + 1):
                    if (not is_out_line(ix, iy, self.size)
                            and (x == ix or y == iy)
                            and cal_towards(x, y, ix, iy) == tw):
                        self.effect_layer.set_data(ix, iy, 0)
        elif magic.AttackAreaType == 2:
            dis = magic.SelectDistance[level_index]
            for ix in range(x - dis, x + dis + 1):
                for iy in range(y - dis, y + dis + 1):
                    if not is_out_line(ix, iy, self.size) and (x == ix or y == iy):
                        self.effect_layer.set_data(ix, iy, 0)
        elif magic.AttackAreaType == 3:
            dis = magic.AttackDistance[level_index]
            for ix in range(select_x - dis, select_x + dis + 1):
                for iy in range(select_y - dis, select_y + dis + 1):
                    if not is_out_line(ix, iy, self.size):
                        self.effect_layer.set_data(ix, iy, 0)
        return self.effect_layer

    def have_effect(self, x: int, y: int) -> bool:
        if is_out_line(x, y, self.size):
            return False
        return self.effect_layer.data(x, y) >= 0

    def in_effect(self, r1, r2) -> bool:
        if self.have_effect(r2.X, r2.Y):
            if r1.ActTeam == 0 and r1.Team == r2.Team:
                return True
            if r1.ActTeam != 0 and r1.Team != r2.Team:
                return True
        return False

    def can_select(self, x: int, y: int) -> bool:
        return (not is_out_line(x, y, self.size)) and self.select_layer.data(x, y) >= 0

    def cal_distance_layer(self, x: int, y: int, max_step: int = 64,
                           distance_layer: SquareLayer | None = None) -> SquareLayer:
        layer = distance_layer if distance_layer is not None else SquareLayer(self.size, max_step + 1)
        layer.set_all(max_step + 1)
        layer.set_data(x, y, 0)
        stack = [(x, y)]
        count = 0
        step = 0
        while step <= 64:
            next_stack = []

            def check_next(px: int, py: int):
                nonlocal count
                if is_out_line(px, py, self.size):
                    return
                if layer.data(px, py) == max_step + 1 and self.can_walk(px, py):
                    layer.set_data(px, py, step + 1)
                    next_stack.append((px, py))
                    count += 1

            for px, py in stack:
                layer.set_data(px, py, step)
                check_next(px - 1, py)
                check_next(px + 1, py)
                check_next(px, py - 1)
                check_next(px, py + 1)
                if count >= self.size * self.size:
                    break
            if not next_stack:
                break
            stack = next_stack
            step += 1
        return layer
