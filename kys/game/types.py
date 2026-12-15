"""Ported from src/Types.h and src/Types.cpp.

Shared role/item kernel used by UI, scripts and battle.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import MutableMapping

INT_MAX = 2_147_483_647
MAX_MAGIC_LEVEL = 999
MAX_MAGIC_LEVEL_INDEX = 9
ROLE_MAGIC_COUNT = 10
ROLE_TAKING_ITEM_COUNT = 4


def _int(value, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def clamp(current, lo, hi):
    if current < lo:
        current = lo
    if current > hi:
        current = hi
    return current


def clamp_int(current: int, lo: int, hi: int) -> int:
    return int(clamp(current, lo, hi))


class _DefaultRandom:
    def __init__(self):
        self._rng = random.Random()

    def rand_int(self, n: int) -> int:
        return int(self._rng.random() * n)


@dataclass
class RoleState:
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
    EquipMagic: list[int] = field(default_factory=lambda: [-1] * 4)
    EquipMagic2: list[int] = field(default_factory=lambda: [-1] * 4)
    EquipItem: int = -1
    Frame: list[int] = field(default_factory=lambda: [0] * 6)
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
    MagicID: list[int] = field(default_factory=lambda: [-1] * ROLE_MAGIC_COUNT)
    MagicLevel: list[int] = field(default_factory=lambda: [0] * ROLE_MAGIC_COUNT)
    TakingItem: list[int] = field(default_factory=lambda: [-1] * ROLE_TAKING_ITEM_COUNT)
    TakingItemCount: list[int] = field(default_factory=lambda: [0] * ROLE_TAKING_ITEM_COUNT)

    @classmethod
    def from_row(cls, row: MutableMapping) -> "RoleState":
        return cls(
            ID=_int(row.get("ID", 0)),
            HeadID=_int(row.get("HeadID", 0)),
            IncLife=_int(row.get("IncLife", 0)),
            UnUse=_int(row.get("UnUse", 0)),
            Name=str(row.get("Name", "") or ""),
            Nick=str(row.get("Nick", "") or ""),
            Sexual=_int(row.get("Sexual", 0)),
            Level=_int(row.get("Level", 1), 1),
            Exp=_int(row.get("Exp", 0)),
            HP=_int(row.get("HP", 0)),
            MaxHP=_int(row.get("MaxHP", 0)),
            Hurt=_int(row.get("Hurt", 0)),
            Poison=_int(row.get("Poison", 0)),
            PhysicalPower=_int(row.get("PhysicalPower", 0)),
            ExpForMakeItem=_int(row.get("ExpForMakeItem", 0)),
            Equip0=_int(row.get("Equip0", -1), -1),
            Equip1=_int(row.get("Equip1", -1), -1),
            EquipMagic=[_int(row.get(f"EquipMagic{i}", -1), -1) for i in range(4)],
            EquipMagic2=[_int(row.get(f"EquipMagic2_{i}", -1), -1) for i in range(4)],
            EquipItem=_int(row.get("EquipItem", -1), -1),
            MPType=_int(row.get("MPType", 0)),
            MP=_int(row.get("MP", 0)),
            MaxMP=_int(row.get("MaxMP", 0)),
            Attack=_int(row.get("Attack", 0)),
            Speed=_int(row.get("Speed", 0)),
            Defence=_int(row.get("Defence", 0)),
            Medicine=_int(row.get("Medicine", 0)),
            UsePoison=_int(row.get("UsePoison", 0)),
            Detoxification=_int(row.get("Detoxification", 0)),
            AntiPoison=_int(row.get("AntiPoison", 0)),
            Fist=_int(row.get("Fist", 0)),
            Sword=_int(row.get("Sword", 0)),
            Knife=_int(row.get("Knife", 0)),
            Unusual=_int(row.get("Unusual", 0)),
            HiddenWeapon=_int(row.get("HiddenWeapon", 0)),
            Knowledge=_int(row.get("Knowledge", 0)),
            Morality=_int(row.get("Morality", 0)),
            AttackWithPoison=_int(row.get("AttackWithPoison", 0)),
            AttackTwice=_int(row.get("AttackTwice", 0)),
            Fame=_int(row.get("Fame", 0)),
            IQ=_int(row.get("IQ", 0)),
            PracticeItem=_int(row.get("PracticeItem", -1), -1),
            ExpForItem=_int(row.get("ExpForItem", 0)),
            MagicID=[_int(row.get(f"MagicID{i}", -1), -1) for i in range(10)],
            MagicLevel=[_int(row.get(f"MagicLevel{i}", 0)) for i in range(10)],
            TakingItem=[_int(row.get(f"TakingItem{i}", -1), -1) for i in range(4)],
            TakingItemCount=[_int(row.get(f"TakingItemCount{i}", 0)) for i in range(4)],
        )

    def to_row(self, row: MutableMapping) -> None:
        for name in (
            "HeadID", "IncLife", "UnUse", "Sexual", "Level", "Exp", "HP",
            "MaxHP", "Hurt", "Poison", "PhysicalPower", "ExpForMakeItem",
            "Equip0", "Equip1", "EquipItem", "MPType", "MP", "MaxMP",
            "Attack", "Speed", "Defence", "Medicine", "UsePoison",
            "Detoxification", "AntiPoison", "Fist", "Sword", "Knife",
            "Unusual", "HiddenWeapon", "Knowledge", "Morality",
            "AttackWithPoison", "AttackTwice", "Fame", "IQ", "PracticeItem",
            "ExpForItem",
        ):
            row[name] = int(getattr(self, name))
        row["Name"] = self.Name
        row["Nick"] = self.Nick
        for i in range(4):
            row[f"EquipMagic{i}"] = int(self.EquipMagic[i])
            row[f"EquipMagic2_{i}"] = int(self.EquipMagic2[i])
        for i in range(10):
            row[f"MagicID{i}"] = int(self.MagicID[i])
            row[f"MagicLevel{i}"] = int(self.MagicLevel[i])
        for i in range(4):
            row[f"TakingItem{i}"] = int(self.TakingItem[i])
            row[f"TakingItemCount{i}"] = int(self.TakingItemCount[i])

    def get_role_magic_level_index(self, i: int) -> int:
        l = int(int(self.MagicLevel[i]) / 100)
        if l < 0:
            l = 0
        if l > MAX_MAGIC_LEVEL_INDEX:
            l = MAX_MAGIC_LEVEL_INDEX
        return l

    def get_learned_magic_count(self) -> int:
        return sum(1 for mid in self.MagicID if mid > 0)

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


class ItemState:
    def __init__(self, source, user: int | None = None):
        object.__setattr__(self, "_source", source)
        object.__setattr__(self, "User", int(getattr(source, "User", -1))
                           if user is None else int(user))

    def __getattr__(self, name):
        return getattr(self._source, name)

    def __setattr__(self, name, value):
        if name == "User":
            object.__setattr__(self, "User", int(value))
        elif name.startswith("_"):
            object.__setattr__(self, name, value)
        else:
            raise AttributeError(f"ItemState field is read-only: {name}")


def max_values() -> dict:
    from .rules import Rules

    return Rules.get().max_values


def limit(role, values: dict | None = None) -> None:
    if values is None:
        values = max_values()
    role.Level = clamp_int(role.Level, 0, values["Level"])
    role.Exp = clamp_int(role.Exp, 0, values["Exp"])
    role.ExpForItem = clamp_int(role.ExpForItem, 0, values["Exp"])
    role.ExpForMakeItem = clamp_int(role.ExpForMakeItem, 0, values["Exp"])
    role.Poison = clamp_int(role.Poison, 0, values["Poison"])
    role.MaxHP = clamp_int(role.MaxHP, 0, values["HP"])
    role.MaxMP = clamp_int(role.MaxMP, 0, values["MP"])
    role.HP = clamp_int(role.HP, 0, role.MaxHP)
    role.MP = clamp_int(role.MP, 0, role.MaxMP)
    role.PhysicalPower = clamp_int(role.PhysicalPower, 0, values["PhysicalPower"])
    role.Attack = clamp_int(role.Attack, 0, values["Attack"])
    role.Defence = clamp_int(role.Defence, 0, values["Defence"])
    role.Speed = clamp_int(role.Speed, 0, values["Speed"])
    role.Medicine = clamp_int(role.Medicine, 0, values["Medicine"])
    role.UsePoison = clamp_int(role.UsePoison, 0, values["UsePoison"])
    role.Detoxification = clamp_int(role.Detoxification, 0, values["Detoxification"])
    role.AntiPoison = clamp_int(role.AntiPoison, 0, values["AntiPoison"])
    role.Fist = clamp_int(role.Fist, 0, values["Fist"])
    role.Sword = clamp_int(role.Sword, 0, values["Sword"])
    role.Knife = clamp_int(role.Knife, 0, values["Knife"])
    role.Unusual = clamp_int(role.Unusual, 0, values["Unusual"])
    role.HiddenWeapon = clamp_int(role.HiddenWeapon, 0, values["HiddenWeapon"])
    role.Knowledge = clamp_int(role.Knowledge, 0, values["Knowledge"])
    role.Morality = clamp_int(role.Morality, 0, values["Morality"])
    role.AttackWithPoison = clamp_int(role.AttackWithPoison, 0, values["AttackWithPoison"])
    role.Fame = clamp_int(role.Fame, 0, values["Fame"])
    role.IQ = clamp_int(role.IQ, 0, values["IQ"])
    for i in range(ROLE_MAGIC_COUNT):
        role.MagicLevel[i] = clamp_int(role.MagicLevel[i], 0, MAX_MAGIC_LEVEL)


def can_use_item(role, item) -> bool:
    if item is None:
        return False
    if item.ItemType == 0:
        return False
    if item.ItemType in (1, 2):
        if item.MagicID > 0:
            level = role.get_magic_level_index(item.MagicID)
            if 0 <= level < MAX_MAGIC_LEVEL_INDEX:
                return True
            if level < 0 and role.get_learned_magic_count() == ROLE_MAGIC_COUNT:
                return False
            if level == MAX_MAGIC_LEVEL_INDEX:
                return False
        if item.ItemType == 2:
            if role.MPType in (0, 1) and item.NeedMPType in (0, 1):
                if role.MPType != item.NeedMPType:
                    return False
            if item.OnlySuitableRole >= 0:
                return item.OnlySuitableRole == role.ID

        def test(v: int, need: int) -> bool:
            if need > 0 and v < need:
                return False
            if need < 0 and v > -need:
                return False
            return True

        return (test(role.Attack, item.NeedAttack)
                and test(role.Speed, item.NeedSpeed)
                and test(role.Medicine, item.NeedMedicine)
                and test(role.UsePoison, item.NeedUsePoison)
                and test(role.Detoxification, item.NeedDetoxification)
                and test(role.Fist, item.NeedFist)
                and test(role.Sword, item.NeedSword)
                and test(role.Knife, item.NeedKnife)
                and test(role.Unusual, item.NeedUnusual)
                and test(role.HiddenWeapon, item.NeedHiddenWeapon)
                and test(role.MaxMP, item.NeedMP)
                and test(role.IQ, item.NeedIQ))
    if item.ItemType == 3:
        return True
    if item.ItemType == 4:
        return True
    return False


def learn_magic(role, magic_id: int) -> int:
    if magic_id is None or magic_id <= 0:
        return -1
    index = -1
    for i in range(ROLE_MAGIC_COUNT):
        if role.MagicID[i] == magic_id:
            if int(role.MagicLevel[i] / 100) < MAX_MAGIC_LEVEL_INDEX:
                role.MagicLevel[i] += 100
                return 0
            return -2
        if role.MagicID[i] <= 0 and index == -1:
            index = i
    if index < 0:
        return -3
    role.MagicID[index] = magic_id
    role.MagicLevel[index] = 0
    return 0


def get_finished_exp_for_item(role, item) -> int:
    if item is None or item.ItemType != 2 or item.NeedExp < 0:
        return INT_MAX
    multiple = 7 - int(role.IQ / 15)
    if multiple <= 0:
        multiple = 1
    if item.MagicID > 0:
        magic_level_index = role.get_magic_level_index(item.MagicID)
        if magic_level_index == MAX_MAGIC_LEVEL_INDEX:
            return INT_MAX
        if magic_level_index > 0:
            multiple *= magic_level_index
    return item.NeedExp * multiple


def can_finished_item(role, item) -> bool:
    return role.ExpForItem >= get_finished_exp_for_item(role, item)


def use_item(role, item, values: dict | None = None) -> None:
    if item is None:
        return
    try:
        from ..core.trace import record, snapshot_role

        record("types.use_item", role_before=snapshot_role(role), item_id=int(item.ID))
    except Exception:
        pass
    role.PhysicalPower += item.AddPhysicalPower
    role.HP += item.AddHP
    role.MaxHP += item.AddMaxHP
    role.MP += item.AddMP
    role.MaxMP += item.AddMaxMP
    role.Poison += item.AddPoison
    role.Medicine += item.AddMedicine
    role.Detoxification += item.AddDetoxification
    role.UsePoison += item.AddUsePoison
    role.Attack += item.AddAttack
    role.Defence += item.AddDefence
    role.Speed += item.AddSpeed
    role.Fist += item.AddFist
    role.Sword += item.AddSword
    role.Knife += item.AddKnife
    role.Unusual += item.AddUnusual
    role.HiddenWeapon += item.AddHiddenWeapon
    role.Knowledge += item.AddKnowledge
    role.Morality += item.AddMorality
    role.AntiPoison += item.AddAntiPoison
    role.AttackWithPoison += item.AddAttackWithPoison
    if item.ChangeMPType == 2:
        role.MPType = 2
    if item.AddAttackTwice:
        role.AttackTwice = 1
    need_item_exp = get_finished_exp_for_item(role, item)
    if role.ExpForItem >= need_item_exp:
        learn_magic(role, item.MagicID)
        role.ExpForItem -= need_item_exp
    limit(role, values)
    try:
        from ..core.trace import record, snapshot_role

        record("types.use_item.result", role_after=snapshot_role(role))
    except Exception:
        pass


def equip(role, item, get_role=None, get_item=None) -> None:
    if item is None:
        return
    try:
        from ..core.trace import record, snapshot_role

        record("types.equip", role_before=snapshot_role(role), item_id=int(item.ID))
    except Exception:
        pass
    r0 = get_role(item.User) if get_role is not None and item.User >= 0 else None
    book = get_item(role.PracticeItem) if get_item is not None and role.PracticeItem >= 0 else None
    equip0 = get_item(role.Equip0) if get_item is not None and role.Equip0 >= 0 else None
    equip1 = get_item(role.Equip1) if get_item is not None and role.Equip1 >= 0 else None
    if r0 is role or (r0 is not None and int(r0.ID) == int(role.ID)):
        return
    item.User = role.ID
    if item.ItemType == 2:
        if book is not None:
            book.User = -1
        role.PracticeItem = item.ID
        if r0 is not None:
            r0.PracticeItem = -1
    if item.ItemType == 1:
        if item.EquipType == 0:
            if equip0 is not None:
                equip0.User = -1
            role.Equip0 = item.ID
            if r0 is not None:
                r0.Equip0 = -1
        if item.EquipType == 1:
            if equip1 is not None:
                equip1.User = -1
            role.Equip1 = item.ID
            if r0 is not None:
                r0.Equip1 = -1
    try:
        from ..core.trace import record, snapshot_role

        record("types.equip.result", role_after=snapshot_role(role),
               practice_item=int(role.PracticeItem),
               equip0=int(role.Equip0), equip1=int(role.Equip1))
    except Exception:
        pass


def medicine(actor, target, values: dict | None = None) -> int:
    if target is None:
        return 0
    before = target.HP
    target.HP = clamp_int(target.HP + actor.Medicine, 0, target.MaxHP)
    return target.HP - before


def detoxification(actor, target, values: dict | None = None) -> int:
    if target is None:
        return 0
    if values is None:
        values = max_values()
    before = target.Poison
    target.Poison = clamp_int(target.Poison - int(int(actor.Detoxification) / 3),
                              0, values["Poison"])
    return target.Poison - before


def use_poison(actor, target, values: dict | None = None) -> int:
    if target is None:
        return 0
    if values is None:
        values = max_values()
    before = target.Poison
    target.Poison = clamp_int(target.Poison + int(int(actor.UsePoison) / 3),
                              0, values["Poison"])
    return target.Poison - before


def _level_up_values(values: dict | None = None, level_up_list=None) -> list[int]:
    if values is None:
        values = max_values()
    if level_up_list is None:
        from .rules import Rules

        level_up_list = Rules.get().level_up_list
    data = list(level_up_list)
    need = int(values.get("Level", 30))
    if len(data) < need:
        data.extend([60000] * (need - len(data)))
    return data


def get_level_up_exp(role, values: dict | None = None, level_up_list=None) -> int:
    if values is None:
        values = max_values()
    if role.Level <= 0 or role.Level >= values["Level"]:
        return INT_MAX
    return _level_up_values(values, level_up_list)[role.Level - 1]


def can_level_up(role, values: dict | None = None, level_up_list=None) -> bool:
    if values is None:
        values = max_values()
    if 1 <= role.Level <= values["Level"]:
        return role.Exp >= get_level_up_exp(role, values, level_up_list)
    return False


def level_up(role, rng=None, values: dict | None = None, level_up_list=None) -> None:
    if values is None:
        values = max_values()
    try:
        from ..core.trace import record, snapshot_role

        record("types.level_up", role_before=snapshot_role(role),
               level_up_list=list(level_up_list) if level_up_list else None)
    except Exception:
        pass
    rng = rng or _DefaultRandom()
    data = _level_up_values(values, level_up_list)
    role.Exp -= data[role.Level - 1]
    role.Level += 1
    role.PhysicalPower = values["PhysicalPower"]
    role.MaxHP += role.IncLife * 3 + rng.rand_int(6)
    role.HP = role.MaxHP
    role.MaxMP += 20 + rng.rand_int(6)
    role.MP = role.MaxMP
    role.Hurt = 0
    role.Poison = 0
    role.Attack += rng.rand_int(7)
    role.Speed += rng.rand_int(7)
    role.Defence += rng.rand_int(7)
    for attr, limit_value, max_inc in (
        ("Medicine", 0, 3), ("Detoxification", 0, 3), ("UsePoison", 0, 3),
        ("Fist", 10, 3), ("Sword", 10, 3), ("Knife", 10, 3),
        ("Unusual", 10, 3), ("HiddenWeapon", 10, 3),
    ):
        value = getattr(role, attr)
        if value > limit_value:
            setattr(role, attr, value + 1 + rng.rand_int(max_inc))
    limit(role, values)
    try:
        from ..core.trace import record, snapshot_role

        record("types.level_up.result", role_after=snapshot_role(role))
    except Exception:
        pass
