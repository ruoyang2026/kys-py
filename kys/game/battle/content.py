"""Content repository ports and adapters.

Ported from src/NewSave.h (SQL column layout), src/BattleMap.cpp (war.sta /
warfld), src/BattleMap.h (BattleInfo / BattleFieldData2).
"""
from __future__ import annotations

import os
import struct
from typing import Iterable, Mapping, Protocol

from .inventory import Inventory, MemoryInventory, SaveInventory
from .model import (
    BattleConstants,
    BattleFieldDef,
    BattleInfoDef,
    ItemDef,
    MagicDef,
    RoleDef,
)


class ContentRepository(Protocol):
    def role(self, role_id: int) -> RoleDef | None: ...
    def magic(self, magic_id: int) -> MagicDef | None: ...
    def item(self, item_id: int) -> ItemDef | None: ...
    def battle_info(self, battle_id: int) -> BattleInfoDef | None: ...
    def battle_field(self, field_id: int) -> BattleFieldDef | None: ...
    def rules(self) -> BattleConstants: ...
    def all_roles(self) -> list[RoleDef]: ...
    def all_magics(self) -> list[MagicDef]: ...
    def all_items(self) -> list[ItemDef]: ...
    def inventory(self) -> Inventory: ...


def _int(value, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _text(value) -> str:
    if value is None:
        return ""
    return str(value)


def _tuple_ints(values: list, start: int, size: int, default: int = 0) -> tuple[int, ...]:
    return tuple(_int(values[start + i], default) if start + i < len(values) else default
                 for i in range(size))


ROLE_INT_FIELDS = [
    "ID", "HeadID", "IncLife", "UnUse", "Sexual", "Level", "Exp", "HP", "MaxHP",
    "Hurt", "Poison", "PhysicalPower", "ExpForMakeItem", "Equip0", "Equip1",
    "EquipItem", "MPType", "MP", "MaxMP", "Attack", "Speed", "Defence",
    "Medicine", "UsePoison", "Detoxification", "AntiPoison", "Fist", "Sword",
    "Knife", "Unusual", "HiddenWeapon", "Knowledge", "Morality",
    "AttackWithPoison", "AttackTwice", "Fame", "IQ", "PracticeItem", "ExpForItem",
]


def role_from_row(row: Mapping) -> RoleDef:
    values = {name: _int(row.get(name, 0)) for name in ROLE_INT_FIELDS}
    return RoleDef(
        **values,
        Name=_text(row.get("Name")),
        Nick=_text(row.get("Nick")),
        EquipMagic=tuple(_int(row.get(f"EquipMagic{i}", -1), -1) for i in range(4)),
        EquipMagic2=tuple(_int(row.get(f"EquipMagic2_{i}", -1), -1) for i in range(4)),
        MagicID=tuple(_int(row.get(f"MagicID{i}", -1), -1) for i in range(10)),
        MagicLevel=tuple(_int(row.get(f"MagicLevel{i}", 0)) for i in range(10)),
        TakingItem=tuple(_int(row.get(f"TakingItem{i}", -1), -1) for i in range(4)),
        TakingItemCount=tuple(_int(row.get(f"TakingItemCount{i}", 0)) for i in range(4)),
    )


def magic_from_row(row: Mapping) -> MagicDef:
    if "编号" in row and "武功类型" in row and "威力1" in row:
        def g(name, default=0):
            return _int(row.get(name, default), default)

        def arr(prefix):
            return tuple(g(f"{prefix}{i}") for i in range(1, 11))

        return MagicDef(
            ID=g("编号"),
            Name=_text(row.get("名称", "")),
            Unknown=tuple(g(f"未知{i}") for i in range(1, 6)),
            SoundID=g("出招音效"),
            MagicType=g("武功类型"),
            EffectID=g("武功动画"),
            HurtType=g("伤害类型"),
            AttackAreaType=g("攻击范围类型"),
            NeedMP=g("消耗内力"),
            WithPoison=g("敌人中毒"),
            Attack=arr("威力"),
            SelectDistance=arr("移动范围"),
            AttackDistance=arr("杀伤范围"),
            AddMP=arr("加内力"),
            HurtMP=arr("杀伤内力"),
        )
    values = [_int(v) for v in row.values()]
    if len(values) < 64:
        values.extend([0] * (64 - len(values)))
    name = _text(row.get("Name"))
    if not name:
        vals = list(row.values())
        if len(vals) > 1:
            name = _text(vals[1])
    return MagicDef(
        ID=values[0],
        Name=name,
        Unknown=tuple(values[2:7]),
        SoundID=values[7],
        MagicType=values[8],
        EffectID=values[9],
        HurtType=values[10],
        AttackAreaType=values[11],
        NeedMP=values[12],
        WithPoison=values[13],
        Attack=tuple(values[14:24]),
        SelectDistance=tuple(values[24:34]),
        AttackDistance=tuple(values[34:44]),
        AddMP=tuple(values[44:54]),
        HurtMP=tuple(values[54:64]),
    )


ITEM_FIELDS = [
    "MagicID", "HiddenWeaponEffectID", "User", "EquipType", "ShowIntroduction",
    "ItemType", "UnKnown5", "UnKnown6", "UnKnown7",
    "AddHP", "AddMaxHP", "AddPoison", "AddPhysicalPower", "ChangeMPType",
    "AddMP", "AddMaxMP",
    "AddAttack", "AddSpeed", "AddDefence", "AddMedicine", "AddUsePoison",
    "AddDetoxification", "AddAntiPoison",
    "AddFist", "AddSword", "AddKnife", "AddUnusual", "AddHiddenWeapon",
    "AddKnowledge", "AddMorality", "AddAttackTwice", "AddAttackWithPoison",
    "OnlySuitableRole", "NeedMPType", "NeedMP", "NeedAttack", "NeedSpeed",
    "NeedUsePoison", "NeedMedicine", "NeedDetoxification",
    "NeedFist", "NeedSword", "NeedKnife", "NeedUnusual", "NeedHiddenWeapon",
    "NeedIQ", "NeedExp", "NeedExpForMakeItem", "NeedMaterial",
]


def item_from_row(row: Mapping) -> ItemDef:
    if "编号" in row and ("物品类型" in row or "加生命" in row):
        def g(name, default=0):
            return _int(row.get(name, default), default)

        def arr_i(prefix):
            return tuple(g(f"{prefix}{i}", -1) for i in range(1, 6))

        def arr_c(prefix):
            return tuple(g(f"{prefix}{i}") for i in range(1, 6))

        return ItemDef(
            ID=g("编号"),
            Name=_text(row.get("物品名", "")),
            Introduction=_text(row.get("物品说明", "")),
            MagicID=g("练出武功", -1),
            HiddenWeaponEffectID=g("暗器动画编号"),
            User=g("使用人", -1),
            EquipType=g("装备类型"),
            ShowIntroduction=g("显示物品说明"),
            ItemType=g("物品类型"),
            UnKnown5=g("未知5"),
            UnKnown6=g("未知6"),
            UnKnown7=g("未知7"),
            AddHP=g("加生命"),
            AddMaxHP=g("加生命最大值"),
            AddPoison=g("加中毒解毒"),
            AddPhysicalPower=g("加体力"),
            ChangeMPType=g("改变内力性质"),
            AddMP=g("加内力"),
            AddMaxMP=g("加内力最大值"),
            AddAttack=g("加攻击力"),
            AddSpeed=g("加轻功"),
            AddDefence=g("加防御力"),
            AddMedicine=g("加医疗"),
            AddUsePoison=g("加使毒"),
            AddDetoxification=g("加解毒"),
            AddAntiPoison=g("加抗毒"),
            AddFist=g("加拳掌"),
            AddSword=g("加御剑"),
            AddKnife=g("加耍刀"),
            AddUnusual=g("加特殊兵器"),
            AddHiddenWeapon=g("加暗器技巧"),
            AddKnowledge=g("加武学常识"),
            AddMorality=g("加品德"),
            AddAttackTwice=g("加左右互搏"),
            AddAttackWithPoison=g("加攻击带毒"),
            OnlySuitableRole=g("仅修炼人物", -1),
            NeedMPType=g("需内力性质"),
            NeedMP=g("需内力"),
            NeedAttack=g("需攻击力"),
            NeedSpeed=g("需轻功"),
            NeedUsePoison=g("需用毒"),
            NeedMedicine=g("需医疗"),
            NeedDetoxification=g("需解毒"),
            NeedFist=g("需拳掌"),
            NeedSword=g("需御剑"),
            NeedKnife=g("需耍刀"),
            NeedUnusual=g("需特殊兵器"),
            NeedHiddenWeapon=g("需暗器"),
            NeedIQ=g("需资质"),
            NeedExp=g("需经验"),
            NeedExpForMakeItem=g("练出物品需经验"),
            NeedMaterial=g("需材料", -1),
            MakeItem=arr_i("练出物品"),
            MakeItemCount=arr_c("练出物品数量"),
        )
    keys = list(row.keys())
    values = list(row.values())
    intro_idx = keys.index("物品说明") if "物品说明" in keys else (12 if len(values) >= 72 else 2)
    item_id = _int(values[0]) if values else 0
    name = _text(values[1]) if len(values) > 1 else ""
    intro = _text(values[intro_idx]) if intro_idx < len(values) else ""
    scalar = values[intro_idx + 1:]
    mapped = {}
    for i, field_name in enumerate(ITEM_FIELDS):
        mapped[field_name] = _int(scalar[i]) if i < len(scalar) else 0
    base = len(ITEM_FIELDS)
    make_item = tuple(_int(scalar[base + i], -1) if base + i < len(scalar) else -1 for i in range(5))
    make_count_start = base + 5
    make_count = tuple(_int(scalar[make_count_start + i]) if make_count_start + i < len(scalar) else 0
                       for i in range(5))
    return ItemDef(ID=item_id, Name=name, Introduction=intro, MakeItem=make_item,
                   MakeItemCount=make_count, **mapped)


def _decode_name(raw: bytes) -> str:
    data = raw.split(b"\x00", 1)[0]
    try:
        return data.decode("cp950", errors="replace")
    except LookupError:
        return data.decode("big5", errors="replace")


WAR_STA_RECORD = struct.Struct("<h10s3h24h60h")


def read_battle_infos(path: str) -> list[BattleInfoDef]:
    if not os.path.exists(path):
        return []
    raw = open(path, "rb").read()
    infos = []
    for i in range(len(raw) // WAR_STA_RECORD.size):
        vals = WAR_STA_RECORD.unpack_from(raw, i * WAR_STA_RECORD.size)
        arr = vals[5:]
        infos.append(BattleInfoDef(
            ID=vals[0],
            Name=_decode_name(vals[1]),
            BattleFieldID=vals[2],
            Exp=vals[3],
            Music=vals[4],
            TeamMate=tuple(arr[0:6]),
            AutoTeamMate=tuple(arr[6:12]),
            TeamMateX=tuple(arr[12:18]),
            TeamMateY=tuple(arr[18:24]),
            Enemy=tuple(arr[24:44]),
            EnemyX=tuple(arr[44:64]),
            EnemyY=tuple(arr[64:84]),
        ))
    return infos


def read_battle_field(game_dir: str, field_id: int) -> BattleFieldDef | None:
    res = os.path.join(game_dir, "resource")
    idx_path = os.path.join(res, "warfld.idx")
    grp_path = os.path.join(res, "warfld.grp")
    if field_id < 0 or not os.path.exists(idx_path) or not os.path.exists(grp_path):
        return None
    idx_raw = open(idx_path, "rb").read()
    idx = list(struct.unpack("<" + "i" * (len(idx_raw) // 4), idx_raw))
    offsets = [0] + idx
    if field_id >= len(offsets) - 1:
        return None
    start, end = offsets[field_id], offsets[field_id + 1]
    data = open(grp_path, "rb").read()
    if start < 0 or end > len(data) or end < start:
        return None
    count = (end - start) // 2
    vals = list(struct.unpack("<" + "h" * count, data[start:start + count * 2]))
    earth = tuple(vals[:4096]) if len(vals) >= 4096 else tuple(vals + [0] * (4096 - len(vals)))
    building_src = vals[4096:8192]
    building = tuple(building_src) if len(building_src) >= 4096 else \
        tuple(building_src + [0] * (4096 - len(building_src)))
    return BattleFieldDef(ID=field_id, earth=earth, building=building)


class SaveContentRepository:
    def __init__(self, source, slot: int = 0, game_dir: str | None = None):
        from ..save import Save

        if isinstance(source, str):
            self.game_dir = source
            self.save = Save(source)
            if not self.save.load(slot):
                raise ValueError(f"cannot load save slot {slot} from {source}")
        else:
            self.save = source
            self.game_dir = game_dir or os.path.dirname(os.path.abspath(self.save.dir))
        self._roles: dict[int, RoleDef] | None = None
        self._magics: dict[int, MagicDef] | None = None
        self._items: dict[int, ItemDef] | None = None
        self._battle_infos: dict[int, BattleInfoDef] | None = None
        self._constants: BattleConstants | None = None
        self._inventory = SaveInventory(self.save)

    def _ensure_content(self):
        if self._roles is not None:
            return
        roles: dict[int, RoleDef] = {}
        for row in self.save.role_list:
            role = role_from_row(row)
            roles[role.ID] = role
        magics: dict[int, MagicDef] = {}
        for row in self.save.magics:
            magic = magic_from_row(row)
            magics[magic.ID] = magic
        items: dict[int, ItemDef] = {}
        for row in self.save.items:
            item = item_from_row(row)
            items[item.ID] = item
        self._roles = roles
        self._magics = magics
        self._items = items

    def role(self, role_id: int) -> RoleDef | None:
        self._ensure_content()
        return self._roles.get(role_id)

    def magic(self, magic_id: int) -> MagicDef | None:
        if magic_id is None or magic_id <= 0:
            return None
        self._ensure_content()
        return self._magics.get(magic_id)

    def item(self, item_id: int) -> ItemDef | None:
        self._ensure_content()
        return self._items.get(item_id)

    def battle_info(self, battle_id: int) -> BattleInfoDef | None:
        if self._battle_infos is None:
            path = os.path.join(self.game_dir, "resource", "war.sta")
            self._battle_infos = {info.ID: info for info in read_battle_infos(path)}
        return self._battle_infos.get(battle_id)

    def battle_field(self, field_id: int) -> BattleFieldDef | None:
        return read_battle_field(self.game_dir, field_id)

    def rules(self) -> BattleConstants:
        if self._constants is None:
            self._constants = BattleConstants.from_game_dir(self.game_dir)
        return self._constants

    def all_roles(self) -> list[RoleDef]:
        self._ensure_content()
        return list(self._roles.values())

    def all_magics(self) -> list[MagicDef]:
        self._ensure_content()
        return list(self._magics.values())

    def all_items(self) -> list[ItemDef]:
        self._ensure_content()
        return list(self._items.values())

    def inventory(self) -> Inventory:
        return self._inventory

    def refresh(self) -> None:
        self._roles = None
        self._magics = None
        self._items = None


def _index_by_id(values, attr: str):
    if isinstance(values, Mapping):
        return {int(k): v for k, v in values.items()}
    return {int(getattr(v, attr)): v for v in values}


class DictContentRepository:
    def __init__(self, roles: Iterable[RoleDef] | Mapping = (),
                 magics: Iterable[MagicDef] | Mapping = (),
                 items: Iterable[ItemDef] | Mapping = (),
                 battle_infos: Iterable[BattleInfoDef] | Mapping = (),
                 battle_fields: Iterable[BattleFieldDef] | Mapping = (),
                 constants: BattleConstants | None = None,
                 inventory: Inventory | None = None):
        self._roles = _index_by_id(roles, "ID")
        self._magics = _index_by_id(magics, "ID")
        self._items = _index_by_id(items, "ID")
        self._battle_infos = _index_by_id(battle_infos, "ID")
        self._battle_fields = _index_by_id(battle_fields, "ID")
        self._constants = constants or BattleConstants()
        self._inventory = inventory or MemoryInventory()

    def role(self, role_id: int) -> RoleDef | None:
        return self._roles.get(role_id)

    def magic(self, magic_id: int) -> MagicDef | None:
        if magic_id is None or magic_id <= 0:
            return None
        return self._magics.get(magic_id)

    def item(self, item_id: int) -> ItemDef | None:
        return self._items.get(item_id)

    def battle_info(self, battle_id: int) -> BattleInfoDef | None:
        return self._battle_infos.get(battle_id)

    def battle_field(self, field_id: int) -> BattleFieldDef | None:
        return self._battle_fields.get(field_id)

    def rules(self) -> BattleConstants:
        return self._constants

    def all_roles(self) -> list[RoleDef]:
        return list(self._roles.values())

    def all_magics(self) -> list[MagicDef]:
        return list(self._magics.values())

    def all_items(self) -> list[ItemDef]:
        return list(self._items.values())

    def inventory(self) -> Inventory:
        return self._inventory

    def refresh(self) -> None:
        pass
