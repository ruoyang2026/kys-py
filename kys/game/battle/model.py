"""Ported from src/Types.h, src/Types.cpp, src/BattleMap.h @ dac70cb.

Static content definitions and constants. Runtime battle state is kept separate
so content repositories can be replaced without mutating definitions.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

from ..rules import DEFAULTS

ROLE_MAGIC_COUNT = 10
MAX_MAGIC_LEVEL = 999
MAX_MAGIC_LEVEL_INDEX = 9
ROLE_TAKING_ITEM_COUNT = 4


def clamp_int(current: int, min_value: int, max_value: int) -> int:
    if current < min_value:
        current = min_value
    if current > max_value:
        current = max_value
    return current


@dataclass(frozen=True)
class RoleDef:
    ID: int = 0
    HeadID: int = 0
    IncLife: int = 0
    UnUse: int = 0
    Name: str = ""
    Nick: str = ""
    Sexual: int = 0
    Level: int = 1
    Exp: int = 0
    HP: int = 0
    MaxHP: int = 0
    Hurt: int = 0
    Poison: int = 0
    PhysicalPower: int = 0
    ExpForMakeItem: int = 0
    Equip0: int = -1
    Equip1: int = -1
    EquipMagic: tuple[int, ...] = (-1, -1, -1, -1)
    EquipMagic2: tuple[int, ...] = (-1, -1, -1, -1)
    EquipItem: int = -1
    Frame: tuple[int, ...] = (0, 0, 0, 0, 0, 0)
    MPType: int = 0
    MP: int = 0
    MaxMP: int = 0
    Attack: int = 0
    Speed: int = 0
    Defence: int = 0
    Medicine: int = 0
    UsePoison: int = 0
    Detoxification: int = 0
    AntiPoison: int = 0
    Fist: int = 0
    Sword: int = 0
    Knife: int = 0
    Unusual: int = 0
    HiddenWeapon: int = 0
    Knowledge: int = 0
    Morality: int = 0
    AttackWithPoison: int = 0
    AttackTwice: int = 0
    Fame: int = 0
    IQ: int = 0
    PracticeItem: int = -1
    ExpForItem: int = 0
    MagicID: tuple[int, ...] = (-1,) * ROLE_MAGIC_COUNT
    MagicLevel: tuple[int, ...] = (0,) * ROLE_MAGIC_COUNT
    TakingItem: tuple[int, ...] = (-1,) * ROLE_TAKING_ITEM_COUNT
    TakingItemCount: tuple[int, ...] = (0,) * ROLE_TAKING_ITEM_COUNT

    def get_learned_magic_count(self) -> int:
        return sum(1 for magic_id in self.MagicID if magic_id > 0)

    def get_role_magic_level_index(self, slot: int) -> int:
        level = int(int(self.MagicLevel[slot]) / 100)
        return clamp_int(level, 0, MAX_MAGIC_LEVEL_INDEX)

    def get_magic_level_index(self, magic_id: int) -> int:
        for i in range(ROLE_MAGIC_COUNT):
            if self.MagicID[i] == magic_id:
                return self.get_role_magic_level_index(i)
        return -1

    def get_magic_of_role_index(self, magic_id: int) -> int:
        for i in range(ROLE_MAGIC_COUNT):
            if self.MagicID[i] == magic_id:
                return i
        return -1

    def get_learned_magic_slots(self) -> list[int]:
        return [i for i in range(ROLE_MAGIC_COUNT) if self.MagicID[i] > 0]


@dataclass(frozen=True)
class MagicDef:
    ID: int = 0
    Name: str = ""
    Unknown: tuple[int, ...] = (0, 0, 0, 0, 0)
    SoundID: int = 0
    MagicType: int = 1
    EffectID: int = 0
    HurtType: int = 0
    AttackAreaType: int = 0
    NeedMP: int = 0
    WithPoison: int = 0
    Attack: tuple[int, ...] = (0,) * 10
    SelectDistance: tuple[int, ...] = (0,) * 10
    AttackDistance: tuple[int, ...] = (0,) * 10
    AddMP: tuple[int, ...] = (0,) * 10
    HurtMP: tuple[int, ...] = (0,) * 10

    def cal_need_mp(self, level_index: int) -> int:
        return self.NeedMP * ((level_index + 2) // 2)

    def cal_max_level_index_by_mp(self, mp: int, max_level: int) -> int:
        max_level = clamp_int(max_level, 0, MAX_MAGIC_LEVEL_INDEX)
        if self.NeedMP <= 0:
            return max_level
        level = clamp_int(int(mp / (self.NeedMP * 2)) * 2 - 1, 0, max_level)
        return level


@dataclass(frozen=True)
class ItemDef:
    ID: int = 0
    Name: str = ""
    Introduction: str = ""
    MagicID: int = -1
    HiddenWeaponEffectID: int = 0
    User: int = -1
    EquipType: int = 0
    ShowIntroduction: int = 0
    ItemType: int = 0
    UnKnown5: int = 0
    UnKnown6: int = 0
    UnKnown7: int = 0
    AddHP: int = 0
    AddMaxHP: int = 0
    AddPoison: int = 0
    AddPhysicalPower: int = 0
    ChangeMPType: int = 0
    AddMP: int = 0
    AddMaxMP: int = 0
    AddAttack: int = 0
    AddSpeed: int = 0
    AddDefence: int = 0
    AddMedicine: int = 0
    AddUsePoison: int = 0
    AddDetoxification: int = 0
    AddAntiPoison: int = 0
    AddFist: int = 0
    AddSword: int = 0
    AddKnife: int = 0
    AddUnusual: int = 0
    AddHiddenWeapon: int = 0
    AddKnowledge: int = 0
    AddMorality: int = 0
    AddAttackTwice: int = 0
    AddAttackWithPoison: int = 0
    OnlySuitableRole: int = -1
    NeedMPType: int = 0
    NeedMP: int = 0
    NeedAttack: int = 0
    NeedSpeed: int = 0
    NeedUsePoison: int = 0
    NeedMedicine: int = 0
    NeedDetoxification: int = 0
    NeedFist: int = 0
    NeedSword: int = 0
    NeedKnife: int = 0
    NeedUnusual: int = 0
    NeedHiddenWeapon: int = 0
    NeedIQ: int = 0
    NeedExp: int = 0
    NeedExpForMakeItem: int = 0
    NeedMaterial: int = -1
    MakeItem: tuple[int, ...] = (-1, -1, -1, -1, -1)
    MakeItemCount: tuple[int, ...] = (0, 0, 0, 0, 0)


@dataclass(frozen=True)
class BattleInfoDef:
    ID: int = 0
    Name: str = ""
    BattleFieldID: int = 0
    Exp: int = 0
    Music: int = 0
    TeamMate: tuple[int, ...] = (0,) * 6
    AutoTeamMate: tuple[int, ...] = (-1,) * 6
    TeamMateX: tuple[int, ...] = (0,) * 6
    TeamMateY: tuple[int, ...] = (0,) * 6
    Enemy: tuple[int, ...] = (0,) * 20
    EnemyX: tuple[int, ...] = (0,) * 20
    EnemyY: tuple[int, ...] = (0,) * 20


@dataclass(frozen=True)
class BattleFieldDef:
    ID: int = 0
    earth: tuple[int, ...] = (0,) * 4096
    building: tuple[int, ...] = (0,) * 4096


@dataclass(frozen=True)
class BattleConstants:
    Level: int = DEFAULTS["Level"]
    HP: int = DEFAULTS["HP"]
    MP: int = DEFAULTS["MP"]
    PhysicalPower: int = DEFAULTS["PhysicalPower"]
    Poison: int = DEFAULTS["Poison"]
    Attack: int = DEFAULTS["Attack"]
    Defence: int = DEFAULTS["Defence"]
    Speed: int = DEFAULTS["Speed"]
    Medicine: int = DEFAULTS["Medicine"]
    UsePoison: int = DEFAULTS["UsePoison"]
    Detoxification: int = DEFAULTS["Detoxification"]
    AntiPoison: int = DEFAULTS["AntiPoison"]
    Fist: int = DEFAULTS["Fist"]
    Sword: int = DEFAULTS["Sword"]
    Knife: int = DEFAULTS["Knife"]
    Unusual: int = DEFAULTS["Unusual"]
    HiddenWeapon: int = DEFAULTS["HiddenWeapon"]
    Knowledge: int = DEFAULTS["Knowledge"]
    Morality: int = DEFAULTS["Morality"]
    AttackWithPoison: int = DEFAULTS["AttackWithPoison"]
    Fame: int = DEFAULTS["Fame"]
    IQ: int = DEFAULTS["IQ"]
    Exp: int = DEFAULTS["Exp"]

    @classmethod
    def from_mapping(cls, values: Mapping[str, int]) -> "BattleConstants":
        data = {name: int(values.get(name, default)) for name, default in DEFAULTS.items()}
        return cls(**data)

    @classmethod
    def from_game_dir(cls, game_dir: str) -> "BattleConstants":
        from ...core.config import Config

        config = Config(os.path.join(game_dir, "config", "kysmod.ini"))
        values = {
            name: config.get_int("constant", name, default)
            for name, default in DEFAULTS.items()
        }
        return cls.from_mapping(values)

    @property
    def max_physical_power(self) -> int:
        return self.PhysicalPower

    @property
    def max_poison(self) -> int:
        return self.Poison
