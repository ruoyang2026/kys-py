"""Ported from src/BattleMenu.cpp BattleActionMenu AI and helpers @ dac70cb."""
from __future__ import annotations

from copy import copy
from dataclasses import dataclass, replace

from .commands import ActionKind, CommandService
from .grid import BattleGrid, SquareLayer, cal_distance, trunc_div
from .model import ItemDef, MagicDef
from .rng import RandomSource
from .rules import BattleRules
from .state import BattleUnit


@dataclass
class AIAction:
    Action: ActionKind = ActionKind.REST
    point: float = 0.0
    MoveX: int = 0
    MoveY: int = 0
    ActionX: int = 0
    ActionY: int = 0
    magic: MagicDef | None = None
    item: ItemDef | None = None


class AIPlanner:
    def __init__(self, commands: CommandService, rules: BattleRules,
                 grid: BattleGrid, rng: RandomSource):
        self.commands = commands
        self.rules = rules
        self.grid = grid
        self.rng = rng
        self.constants = rules.constants
        self.distance_layer = SquareLayer(64, 65)

    def set_ai_action_to_role(self, aa: AIAction, role: BattleUnit) -> None:
        role.AI_Action = int(aa.Action)
        role.AI_MoveX = aa.MoveX
        role.AI_MoveY = aa.MoveY
        role.AI_ActionX = aa.ActionX
        role.AI_ActionY = aa.ActionY
        role.AI_Magic = aa.magic.ID if aa.magic is not None else -1
        role.AI_Item = aa.item.ID if aa.item is not None else -1

    def auto_select(self, role: BattleUnit) -> ActionKind:
        friends = [r for r in self.grid.units if r.Team == role.Team]
        enemies = [r for r in self.grid.units if r.Team != role.Team]
        actions: list[AIAction] = []

        if role.AI_Action == -1:
            role_temp = copy(role)
            approach_action = AIAction()
            has_approach_action = False
            role.AI_Action = int(ActionKind.REST)
            role.AI_MoveX = role.X
            role.AI_MoveY = role.Y
            role.AI_ActionX = role.X
            role.AI_ActionY = role.Y
            role.AI_Magic = -1
            role.AI_Item = -1
            visible = set(self.commands.available_actions(role))

            if friends and enemies:
                self.grid.cal_select_layer(role.X, role.Y, role.Team, 0,
                                           self.rules.cal_move_step(role))

                action_text = ActionKind.DRUG
                if (action_text in visible and
                        (role.HP < 0.2 * role.MaxHP or role.MP < 0.2 * role.MaxMP
                         or role.PhysicalPower < 0.2 * self.constants.max_physical_power)):
                    for item in self.commands.available_items(role, 3):
                        aa = AIAction(Action=action_text)
                        point = 0.0
                        if item.AddHP > 0:
                            point += (min(item.AddHP, role.MaxHP - role.HP)
                                      - trunc_div(item.AddHP, 10))
                        if item.AddMP > 0:
                            point += (trunc_div(min(item.AddMP, role.MaxMP - role.MP), 2)
                                      - trunc_div(item.AddMP, 10))
                        elif item.AddPhysicalPower > 0:
                            point += (min(item.AddPhysicalPower,
                                          self.constants.max_physical_power - role.PhysicalPower)
                                      - trunc_div(item.AddPhysicalPower, 10))
                        if point > 0:
                            aa.item = item
                            aa.point = point * 1.5
                            aa.MoveX, aa.MoveY = self.get_farthest_to_all(
                                role, enemies, aa.MoveX, aa.MoveY)
                            actions.append(aa)

                if role.Morality > 50:
                    action_text = ActionKind.DETOXIFICATION
                    if action_text in visible:
                        for friend in friends:
                            if friend.Poison > 50:
                                aa = AIAction(Action=action_text)
                                self.cal_ai_action_nearest(friend, aa)
                                action_dis = self.rules.cal_action_step(role.Detoxification)
                                if action_dis >= self.cal_need_action_distance(aa):
                                    aa.point = friend.Poison
                                    actions.append(aa)
                    action_text = ActionKind.MEDICINE
                    if action_text in visible:
                        for friend in friends:
                            if friend.HP < 0.2 * friend.MaxHP:
                                aa = AIAction(Action=action_text)
                                self.cal_ai_action_nearest(friend, aa)
                                action_dis = self.rules.cal_action_step(role.Medicine)
                                if action_dis >= self.cal_need_action_distance(aa):
                                    aa.point = friend.Medicine
                                    actions.append(aa)
                else:
                    action_text = ActionKind.USE_POISON
                    if action_text in visible:
                        target = self.get_nearest_role(role, enemies)
                        aa = AIAction(Action=action_text)
                        if target is not None:
                            self.cal_ai_action_nearest(target, aa)
                            action_dis = self.rules.cal_action_step(role.UsePoison)
                            if action_dis >= self.cal_need_action_distance(aa):
                                aa.point = trunc_div(
                                    min(self.constants.max_poison - target.Poison,
                                        role.UsePoison), 2)
                                if target.HP < 10:
                                    aa.point = 1
                                actions.append(aa)

                action_text = ActionKind.HIDDEN_WEAPON
                if action_text in visible:
                    target = self.get_nearest_role(role, enemies)
                    if target is not None:
                        aa = AIAction(Action=action_text)
                        self.cal_ai_action_nearest(target, aa, role_temp)
                        action_dis = self.rules.cal_action_step(role.HiddenWeapon)
                        if action_dis >= self.cal_need_action_distance(aa):
                            for item in self.commands.available_items(role, 4):
                                aa_item = replace(aa)
                                aa_item.point = self.rules.cal_hidden_weapon_hurt(
                                    role_temp, target, item)
                                if aa_item.point > target.HP:
                                    aa_item.point = target.HP * 1.25
                                aa_item.point *= 0.5
                                aa_item.item = item
                                actions.append(aa_item)

                action_text = ActionKind.MAGIC
                if action_text in visible:
                    aa = AIAction(Action=action_text)
                    target = self.get_nearest_role(role, enemies)
                    if target is not None:
                        self.cal_ai_action_nearest(target, aa, role_temp)
                        for slot in range(10):
                            magic = self.commands.content.magic(role.MagicID[slot])
                            if magic is None:
                                continue
                            max_hurt = -1
                            level_index = role.get_role_magic_level_index(slot)
                            aa.ActionX = target.X
                            aa.ActionY = target.Y
                            self.grid.cal_select_layer_by_magic(
                                aa.MoveX, aa.MoveY, role.Team, magic, level_index)
                            for ix in range(64):
                                for iy in range(64):
                                    if self.grid.can_select(ix, iy):
                                        self.grid.cal_effect_layer(
                                            aa.MoveX, aa.MoveY, ix, iy, magic, level_index)
                                        total_hurt = self.rules.cal_magic_hurt_all_enemies(
                                            role_temp, magic, self.grid, simulation=True)
                                        if total_hurt > max_hurt:
                                            max_hurt = total_hurt
                                            aa.magic = magic
                                            aa.ActionX = ix
                                            aa.ActionY = iy
                            if max_hurt <= 0:
                                continue
                            aa.point = max_hurt
                            actions.append(replace(aa))

                if not role.Moved:
                    approach_action = AIAction(Action=ActionKind.REST)
                    approach_action.MoveX = role.X
                    approach_action.MoveY = role.Y
                    approach_action.ActionX = role.X
                    approach_action.ActionY = role.Y
                    approach_point = 0.0
                    for target in enemies:
                        aa = AIAction(MoveX=role.X, MoveY=role.Y,
                                      ActionX=target.X, ActionY=target.Y)
                        ok, move_x, move_y = self.get_approach_position(
                            role, target, aa.MoveX, aa.MoveY)
                        aa.MoveX, aa.MoveY = move_x, move_y
                        if not ok:
                            continue
                        if aa.MoveX != role.X or aa.MoveY != role.Y:
                            old_dis = cal_distance(role.X, role.Y, target.X, target.Y)
                            new_dis = cal_distance(aa.MoveX, aa.MoveY, target.X, target.Y)
                            point = 0.1 + old_dis / (new_dis + 1.0)
                            if point > approach_point:
                                approach_point = point
                                approach_action = replace(aa)
                                approach_action.Action = ActionKind.REST
                                approach_action.point = point
                                has_approach_action = True

            max_point = -1.0
            has_positive_action = False
            for aa in actions:
                r = self.rng.rand() * 10
                if aa.point > 0:
                    has_positive_action = True
                p = aa.point + r
                if p > max_point:
                    max_point = p
                    self.set_ai_action_to_role(aa, role)
            if not has_positive_action and has_approach_action:
                self.set_ai_action_to_role(approach_action, role)
            elif (has_approach_action and role.AI_Action == int(ActionKind.REST)
                  and role.AI_MoveX == role.X and role.AI_MoveY == role.Y):
                self.set_ai_action_to_role(approach_action, role)

        if (not role.Moved
                and (role.AI_MoveX != role.X or role.AI_MoveY != role.Y)):
            return ActionKind.MOVE
        return ActionKind(role.AI_Action)

    def get_farthest_to_all(self, role: BattleUnit, roles: list[BattleUnit],
                            x: int, y: int) -> tuple[int, int]:
        max_dis = 0.0
        for ix in range(64):
            for iy in range(64):
                if self.grid.can_select(ix, iy):
                    cur_dis = self.rng.rand()
                    for r2 in roles:
                        cur_dis += cal_distance(ix, iy, r2.X, r2.Y)
                    if cur_dis > max_dis:
                        max_dis = cur_dis
                        x = ix
                        y = iy
        return x, y

    def get_nearest_position(self, x0: int, y0: int, x: int, y: int) -> tuple[int, int]:
        self.grid.cal_distance_layer(x0, y0, 64, self.distance_layer)
        min_dis = float(64 * 64)
        for ix in range(64):
            for iy in range(64):
                if self.grid.can_select(ix, iy):
                    cur_dis = self.distance_layer.data(ix, iy) + self.rng.rand()
                    if cur_dis < min_dis:
                        min_dis = cur_dis
                        x = ix
                        y = iy
        return x, y

    def get_approach_position(self, role: BattleUnit, target: BattleUnit,
                              x: int, y: int) -> tuple[bool, int, int]:
        if role is None or target is None:
            return False, x, y
        self.grid.cal_select_layer(role.X, role.Y, role.Team, 0,
                                   self.rules.cal_move_step(role))
        x = role.X
        y = role.Y
        old_dis = cal_distance(role.X, role.Y, target.X, target.Y)
        best_dis = old_dis
        for ix in range(64):
            for iy in range(64):
                if self.grid.can_select(ix, iy):
                    cur_dis = cal_distance(ix, iy, target.X, target.Y)
                    if cur_dis < best_dis:
                        best_dis = cur_dis
                        x = ix
                        y = iy
        return best_dis < old_dis, x, y

    def get_nearest_role(self, role: BattleUnit,
                         roles: list[BattleUnit]) -> BattleUnit | None:
        min_dis = 4096
        r2 = None
        for r in roles:
            cur_dis = cal_distance(role.X, role.Y, r.X, r.Y)
            if cur_dis < min_dis:
                r2 = r
                min_dis = cur_dis
        return r2

    def cal_ai_action_nearest(self, r2: BattleUnit, aa: AIAction,
                              role_temp: BattleUnit | None = None) -> None:
        aa.MoveX, aa.MoveY = self.get_nearest_position(
            r2.X, r2.Y, aa.MoveX, aa.MoveY)
        aa.ActionX = r2.X
        aa.ActionY = r2.Y
        if role_temp is not None:
            role_temp.X = aa.MoveX
            role_temp.Y = aa.MoveY

    @staticmethod
    def cal_need_action_distance(aa: AIAction) -> int:
        return cal_distance(aa.MoveX, aa.MoveY, aa.ActionX, aa.ActionY)
