"""Ported from src/BattleScene.cpp, src/Types.cpp, src/Save.cpp @ dac70cb.

Pure battle formulas with injected content repository and RNG.
"""
from __future__ import annotations

import math

from .. import types as shared_types
from .content import ContentRepository
from .grid import BattleGrid, cal_distance, trunc_div
from .model import BattleConstants, ItemDef, MagicDef, clamp_int
from .rng import RandomSource
from .state import BattleUnit

INT_MAX = 2147483647


def cal_action_step(ability: int) -> int:
    return trunc_div(ability, 15) + 1


class BattleRules:
    def __init__(self, content: ContentRepository, rng: RandomSource,
                 constants: BattleConstants | None = None,
                 level_up_list: list[int] | None = None):
        self.content = content
        self.rng = rng
        self.constants = constants or content.rules()
        self._level_up_list = list(level_up_list) if level_up_list is not None else None

    def _level_up_values(self) -> list[int]:
        if self._level_up_list is None:
            from ..rules import Rules

            self._level_up_list = list(Rules.get().level_up_list)
        need = self.constants.Level
        if len(self._level_up_list) < need:
            self._level_up_list.extend([60000] * (need - len(self._level_up_list)))
        return self._level_up_list

    def _shared_values(self) -> dict:
        return {
            name: getattr(self.constants, name)
            for name in (
                "Level", "Exp", "HP", "MP", "PhysicalPower", "Poison",
                "Attack", "Defence", "Speed", "Medicine", "UsePoison",
                "Detoxification", "AntiPoison", "Fist", "Sword", "Knife",
                "Unusual", "HiddenWeapon", "Knowledge", "Morality",
                "AttackWithPoison", "Fame", "IQ",
            )
        }

    def get_level_up_exp(self, unit) -> int:
        return shared_types.get_level_up_exp(
            unit, self._shared_values(), self._level_up_values())

    def can_level_up(self, unit) -> bool:
        return shared_types.can_level_up(
            unit, self._shared_values(), self._level_up_values())

    def level_up(self, unit) -> None:
        shared_types.level_up(
            unit, self.rng, self._shared_values(), self._level_up_values())

    def can_finished_item(self, unit) -> bool:
        item = self.content.item(unit.PracticeItem) if unit.PracticeItem >= 0 else None
        return shared_types.can_finished_item(unit, item)

    def _item(self, item_id: int):
        if item_id is None or item_id < 0:
            return None
        return self.content.item(int(item_id))

    def _item_stat(self, item_id: int, attr: str) -> int:
        item = self._item(item_id)
        return int(getattr(item, attr)) if item is not None else 0

    def cal_move_step(self, unit: BattleUnit, moved: bool | int | None = None) -> int:
        is_moved = bool(unit.Moved if moved is None else moved)
        if is_moved:
            return 0
        speed = int(unit.Speed)
        if unit.Equip0 >= 0:
            speed += self._item_stat(unit.Equip0, "AddSpeed")
        if unit.Equip1 >= 0:
            speed += self._item_stat(unit.Equip1, "AddSpeed")
        return trunc_div(speed, 15) + 1

    @staticmethod
    def cal_action_step(ability: int) -> int:
        return cal_action_step(ability)

    @staticmethod
    def cal_role_distance(r1, r2) -> int:
        return cal_distance(r1.X, r1.Y, r2.X, r2.Y)

    def cal_magic_hurt(self, r1, r2, magic: MagicDef, dis: int = -1) -> int:
        level_index = r1.get_magic_level_index(magic.ID)
        level_index = magic.cal_max_level_index_by_mp(r1.MP, level_index)
        if magic.HurtType == 0:
            if r1.MP <= 10:
                return 1 + self.rng.rand_int(10)
            attack = r1.Attack + trunc_div(magic.Attack[level_index], 3)
            defence = r2.Defence

            if r1.Equip0 >= 0:
                attack += self._item_stat(r1.Equip0, "AddAttack")
            if r1.Equip1 >= 0:
                attack += self._item_stat(r1.Equip1, "AddAttack")
            if r2.Equip0 >= 0:
                defence += self._item_stat(r2.Equip0, "AddDefence")
            if r2.Equip1 >= 0:
                defence += self._item_stat(r2.Equip1, "AddDefence")

            v = attack - defence
            if dis == -1:
                dis = self.cal_role_distance(r1, r2)
            if dis > 1:
                v = int(v / math.exp((dis - 1) / 10.0))
            v += self.rng.rand_int(10)
            v -= self.rng.rand_int(10)
            if v < 10:
                v = 1 + self.rng.rand_int(10)
            return v
        if magic.HurtType == 1:
            v = magic.HurtMP[level_index]
            v += self.rng.rand_int(10)
            v -= self.rng.rand_int(10)
            if v < 10:
                v = 1 + self.rng.rand_int(10)
            return v
        return 0

    def cal_magic_hurt_all_enemies(self, r, magic: MagicDef, grid: BattleGrid,
                                   units=None, simulation: bool = False) -> int:
        unit_list = grid.units if units is None else units
        total = 0
        for r2 in unit_list:
            if r2.Team != r.Team and grid.have_effect(r2.X, r2.Y):
                hurt = self.cal_magic_hurt(r, r2, magic)
                if not simulation:
                    r2.Show.BattleHurt = hurt
                    if magic.HurtType == 0:
                        temp = clamp_int(hurt, -(r2.MaxHP - r2.HP), r2.HP)
                        r.ExpGot += temp
                        if r2.HP == temp:
                            r.ExpGot += trunc_div(temp, 2)
                        r2.Show.ProgressChange = trunc_div(-hurt, 5)
                    elif magic.HurtType == 1:
                        prev_mp = r2.MP
                        r2.MP = clamp_int(r2.MP - hurt, 0, r2.MaxMP)
                        r.MP = clamp_int(r.MP + hurt, 0, r.MaxMP)
                        hurt1 = prev_mp - r2.MP
                        r.ExpGot += trunc_div(hurt1, 2)
                else:
                    if r.AttackTwice:
                        hurt *= 2
                    if magic.HurtType == 0:
                        if hurt >= r2.HP:
                            hurt = int(1.25 * r2.HP)
                    elif magic.HurtType == 1:
                        hurt = trunc_div(hurt, 5)
                total += hurt
        return total

    def cal_hidden_weapon_hurt(self, r1, r2, item: ItemDef, dis: int = -1) -> int:
        v = r1.HiddenWeapon - item.AddHP
        v += self.rng.rand_int(10)
        v -= self.rng.rand_int(10)
        if dis == -1:
            dis = self.cal_role_distance(r1, r2)
        v = int(v / math.exp(trunc_div(dis - 1, 10)))
        if v < 1:
            v = 1
        return v

    def medicine(self, actor, target) -> int:
        if target is None:
            return 0
        temp = target.HP
        target.HP = clamp_int(target.HP + actor.Medicine, 0, target.MaxHP)
        return target.HP - temp

    def detoxification(self, actor, target) -> int:
        if target is None:
            return 0
        temp = target.Poison
        target.Poison -= trunc_div(actor.Detoxification, 3)
        target.Poison = clamp_int(target.Poison, 0, self.constants.Poison)
        return target.Poison - temp

    def use_poison(self, actor, target) -> int:
        if target is None:
            return 0
        temp = target.Poison
        target.Poison += trunc_div(actor.UsePoison, 3)
        target.Poison = clamp_int(target.Poison, 0, self.constants.Poison)
        return target.Poison - temp

    def rest(self, unit) -> None:
        unit.PhysicalPower = clamp_int(unit.PhysicalPower + 5, 0, self.constants.PhysicalPower)
        unit.HP = int(_clamp(unit.HP + 0.05 * unit.MaxHP, 0, unit.MaxHP))
        unit.MP = int(_clamp(unit.MP + 0.05 * unit.MaxMP, 0, unit.MaxMP))

    def can_use_item(self, unit, item: ItemDef) -> bool:
        if item is None:
            return False
        if item.ItemType == 0:
            return False
        if item.ItemType in (1, 2):
            if item.MagicID > 0:
                level = unit.get_magic_level_index(item.MagicID)
                if 0 <= level < 9:
                    return True
                if level < 0 and unit.get_learned_magic_count() == 10:
                    return False
                if level == 9:
                    return False
            if item.ItemType == 2:
                if unit.MPType in (0, 1) and item.NeedMPType in (0, 1):
                    if unit.MPType != item.NeedMPType:
                        return False
                if item.OnlySuitableRole >= 0:
                    return item.OnlySuitableRole == unit.ID

            def test(value: int, need: int) -> bool:
                if need > 0 and value < need:
                    return False
                if need < 0 and value > -need:
                    return False
                return True

            return (test(unit.Attack, item.NeedAttack)
                    and test(unit.Speed, item.NeedSpeed)
                    and test(unit.Medicine, item.NeedMedicine)
                    and test(unit.UsePoison, item.NeedUsePoison)
                    and test(unit.Detoxification, item.NeedDetoxification)
                    and test(unit.Fist, item.NeedFist)
                    and test(unit.Sword, item.NeedSword)
                    and test(unit.Knife, item.NeedKnife)
                    and test(unit.Unusual, item.NeedUnusual)
                    and test(unit.HiddenWeapon, item.NeedHiddenWeapon)
                    and test(unit.MaxMP, item.NeedMP)
                    and test(unit.IQ, item.NeedIQ))
        if item.ItemType == 3:
            return True
        if item.ItemType == 4:
            return True
        return False

    def get_finished_exp_for_item(self, unit, item: ItemDef) -> int:
        if item is None or item.ItemType != 2 or item.NeedExp < 0:
            return INT_MAX
        multiple = 7 - trunc_div(unit.IQ, 15)
        if multiple <= 0:
            multiple = 1
        if item.MagicID > 0:
            magic_level_index = unit.get_magic_level_index(item.MagicID)
            if magic_level_index == 9:
                return INT_MAX
            if magic_level_index > 0:
                multiple *= magic_level_index
        return item.NeedExp * multiple

    def learn_magic(self, unit, magic_id: int) -> int:
        if magic_id is None or magic_id <= 0:
            return -1
        index = -1
        for i in range(10):
            if unit.MagicID[i] == magic_id:
                if trunc_div(unit.MagicLevel[i], 100) < 9:
                    unit.MagicLevel[i] += 100
                    return 0
                return -2
            if unit.MagicID[i] <= 0 and index == -1:
                index = i
        if index < 0:
            return -3
        unit.MagicID[index] = magic_id
        unit.MagicLevel[index] = 0
        return 0

    def limit(self, unit) -> None:
        unit.Level = clamp_int(unit.Level, 0, self.constants.Level)
        unit.Exp = clamp_int(unit.Exp, 0, self.constants.Exp)
        unit.ExpForItem = clamp_int(unit.ExpForItem, 0, self.constants.Exp)
        unit.ExpForMakeItem = clamp_int(unit.ExpForMakeItem, 0, self.constants.Exp)
        unit.Poison = clamp_int(unit.Poison, 0, self.constants.Poison)
        unit.MaxHP = clamp_int(unit.MaxHP, 0, self.constants.HP)
        unit.MaxMP = clamp_int(unit.MaxMP, 0, self.constants.MP)
        unit.HP = clamp_int(unit.HP, 0, unit.MaxHP)
        unit.MP = clamp_int(unit.MP, 0, unit.MaxMP)
        unit.PhysicalPower = clamp_int(unit.PhysicalPower, 0, self.constants.PhysicalPower)
        unit.Attack = clamp_int(unit.Attack, 0, self.constants.Attack)
        unit.Defence = clamp_int(unit.Defence, 0, self.constants.Defence)
        unit.Speed = clamp_int(unit.Speed, 0, self.constants.Speed)
        unit.Medicine = clamp_int(unit.Medicine, 0, self.constants.Medicine)
        unit.UsePoison = clamp_int(unit.UsePoison, 0, self.constants.UsePoison)
        unit.Detoxification = clamp_int(unit.Detoxification, 0, self.constants.Detoxification)
        unit.AntiPoison = clamp_int(unit.AntiPoison, 0, self.constants.AntiPoison)
        unit.Fist = clamp_int(unit.Fist, 0, self.constants.Fist)
        unit.Sword = clamp_int(unit.Sword, 0, self.constants.Sword)
        unit.Knife = clamp_int(unit.Knife, 0, self.constants.Knife)
        unit.Unusual = clamp_int(unit.Unusual, 0, self.constants.Unusual)
        unit.HiddenWeapon = clamp_int(unit.HiddenWeapon, 0, self.constants.HiddenWeapon)
        unit.Knowledge = clamp_int(unit.Knowledge, 0, self.constants.Knowledge)
        unit.Morality = clamp_int(unit.Morality, 0, self.constants.Morality)
        unit.AttackWithPoison = clamp_int(unit.AttackWithPoison, 0, self.constants.AttackWithPoison)
        unit.Fame = clamp_int(unit.Fame, 0, self.constants.Fame)
        unit.IQ = clamp_int(unit.IQ, 0, self.constants.IQ)
        for i in range(10):
            unit.MagicLevel[i] = clamp_int(unit.MagicLevel[i], 0, 999)

    def use_item(self, unit, item: ItemDef) -> None:
        if item is None:
            return
        unit.PhysicalPower += item.AddPhysicalPower
        unit.HP += item.AddHP
        unit.MaxHP += item.AddMaxHP
        unit.MP += item.AddMP
        unit.MaxMP += item.AddMaxMP
        unit.Poison += item.AddPoison
        unit.Medicine += item.AddMedicine
        unit.Detoxification += item.AddDetoxification
        unit.UsePoison += item.AddUsePoison
        unit.Attack += item.AddAttack
        unit.Defence += item.AddDefence
        unit.Speed += item.AddSpeed
        unit.Fist += item.AddFist
        unit.Sword += item.AddSword
        unit.Knife += item.AddKnife
        unit.Unusual += item.AddUnusual
        unit.HiddenWeapon += item.AddHiddenWeapon
        unit.Knowledge += item.AddKnowledge
        unit.Morality += item.AddMorality
        unit.AntiPoison += item.AddAntiPoison
        unit.AttackWithPoison += item.AddAttackWithPoison
        if item.ChangeMPType == 2:
            unit.MPType = 2
        if item.AddAttackTwice:
            unit.AttackTwice = 1
        need_item_exp = self.get_finished_exp_for_item(unit, item)
        if unit.ExpForItem >= need_item_exp:
            self.learn_magic(unit, item.MagicID)
            unit.ExpForItem -= need_item_exp
        self.limit(unit)

    def can_use_item(self, unit, item: ItemDef) -> bool:
        return shared_types.can_use_item(unit, item)

    def get_finished_exp_for_item(self, unit, item: ItemDef) -> int:
        return shared_types.get_finished_exp_for_item(unit, item)

    def learn_magic(self, unit, magic_id: int) -> int:
        return shared_types.learn_magic(unit, magic_id)

    def limit(self, unit) -> None:
        shared_types.limit(unit, self._shared_values())

    def use_item(self, unit, item: ItemDef) -> None:
        shared_types.use_item(unit, item, self._shared_values())


def _clamp(current, min_value, max_value):
    if current < min_value:
        current = min_value
    if current > max_value:
        current = max_value
    return current
