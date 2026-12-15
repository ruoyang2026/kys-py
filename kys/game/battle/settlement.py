"""Battle settlement ported from BattleScene::calExpGot @ dac70cb."""
from __future__ import annotations

from dataclasses import dataclass, field

from .engine import BattleSession
from .grid import trunc_div


@dataclass
class UnitSettlement:
    unit: object
    exp_gained: int = 0
    exp_before: int = 0
    exp_after: int = 0
    exp_for_item_before: int = 0
    exp_for_item_after: int = 0
    level_before: int = 0
    level_after: int = 0
    levels_gained: int = 0
    practiced_item: int = -1
    practice_times: int = 0
    made_items: list[tuple[int, int]] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)


@dataclass
class BattleSettlement:
    result: int
    exp_pool: int
    exp_granted: bool = False
    recipients: list = field(default_factory=list)
    units: list[UnitSettlement] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)


SYNC_SCALAR_FIELDS = [
    "HeadID", "IncLife", "Sexual", "Level", "Exp", "HP", "MaxHP", "Hurt",
    "Poison", "PhysicalPower", "ExpForMakeItem", "Equip0", "Equip1",
    "EquipItem", "MPType", "MP", "MaxMP", "Attack", "Speed", "Defence",
    "Medicine", "UsePoison", "Detoxification", "AntiPoison", "Fist", "Sword",
    "Knife", "Unusual", "HiddenWeapon", "Knowledge", "Morality",
    "AttackWithPoison", "AttackTwice", "Fame", "IQ", "PracticeItem",
    "ExpForItem",
]
SYNC_ARRAY_FIELDS = [
    ("EquipMagic", 4, "EquipMagic{}"),
    ("EquipMagic2", 4, "EquipMagic2_{}"),
    ("MagicID", 10, "MagicID{}"),
    ("MagicLevel", 10, "MagicLevel{}"),
    ("TakingItem", 4, "TakingItem{}"),
    ("TakingItemCount", 4, "TakingItemCount{}"),
]


def apply_unit_to_role_row(unit, row: dict) -> None:
    for name in SYNC_SCALAR_FIELDS:
        if hasattr(unit, name) and name in row:
            row[name] = int(getattr(unit, name))
    for attr, count, key_format in SYNC_ARRAY_FIELDS:
        values = getattr(unit, attr, None)
        if values is None:
            continue
        for i in range(count):
            key = key_format.format(i)
            if key in row:
                row[key] = int(values[i])


def sync_units_to_save(save, units) -> None:
    if save is None:
        return
    roles = getattr(save, "role_by_id", {})
    for unit in units:
        row = roles.get(int(unit.ID))
        if row is not None:
            apply_unit_to_role_row(unit, row)


def settle_battle(session: BattleSession, battle_exp: int = 0,
                  fail_exp: bool = False) -> BattleSettlement:
    content = session.content
    rules = session.rules
    inventory = session.inventory
    result = session.result
    if result < 0:
        return BattleSettlement(result=result, exp_pool=int(battle_exp))
    if result != 0 and not fail_exp:
        return BattleSettlement(result=result, exp_pool=int(battle_exp))
    if result == 0:
        recipients = [u for u in session.order if u.Team == 0]
        title = "勝利獲得經驗"
    else:
        recipients = list(session.friends)
        title = "失敗也有經驗"
    if not recipients:
        return BattleSettlement(result=result, exp_pool=int(battle_exp),
                                exp_granted=False)
    share = trunc_div(int(battle_exp), len(recipients))
    for unit in recipients:
        unit.ExpGot += share

    settlement = BattleSettlement(result=result, exp_pool=int(battle_exp),
                                  exp_granted=True, recipients=list(recipients))
    settlement.messages.append(f"{title} {int(battle_exp)}")
    for unit in recipients:
        before_exp = unit.Exp
        before_exp_item = unit.ExpForItem
        before_level = unit.Level
        item = content.item(unit.PracticeItem) if unit.PracticeItem >= 0 else None

        if unit.Level >= rules.constants.Level:
            unit.ExpForItem += unit.ExpGot
        elif item is not None:
            half = trunc_div(unit.ExpGot, 2)
            unit.Exp += half
            unit.ExpForItem += half
        else:
            unit.Exp += unit.ExpGot
        unit.ExpForMakeItem += unit.ExpGot
        if unit.Exp < before_exp:
            unit.Exp = rules.constants.Exp
        if unit.ExpForItem < before_exp_item:
            unit.ExpForItem = rules.constants.Exp

        entry = UnitSettlement(
            unit=unit, exp_gained=int(unit.ExpGot),
            exp_before=before_exp, exp_after=unit.Exp,
            exp_for_item_before=before_exp_item, exp_for_item_after=unit.ExpForItem,
            level_before=before_level, level_after=unit.Level,
        )
        levels = 0
        while rules.can_level_up(unit):
            rules.level_up(unit)
            levels += 1
        entry.level_after = unit.Level
        entry.levels_gained = levels
        if levels:
            entry.messages.append(f"{unit.Name} 升級到 Lv{unit.Level}")
            settlement.messages.append(f"{unit.Name} 升級到 Lv{unit.Level}")

        if item is not None:
            entry.practiced_item = item.ID
            practiced = 0
            while rules.can_finished_item(unit):
                rules.use_item(unit, item)
                practiced += 1
            entry.practice_times = practiced
            if practiced:
                entry.messages.append(f"{unit.Name} 修煉{item.Name}成功 x{practiced}")
                settlement.messages.append(f"{unit.Name} 修煉{item.Name}成功 x{practiced}")
            if (item.MakeItem[0] >= 0
                    and unit.ExpForMakeItem >= item.NeedExpForMakeItem
                    and inventory.count(item.NeedMaterial) > 0):
                options = [(item.MakeItem[i], item.MakeItemCount[i])
                           for i in range(5) if item.MakeItem[i] >= 0]
                if options:
                    index = session.rng.rand_int(len(options))
                    made_id, made_count = options[index]
                    inventory.add(made_id, made_count)
                    inventory.remove(item.NeedMaterial, 1)
                    unit.ExpForMakeItem = 0
                    entry.made_items.append((made_id, made_count))
                    made_def = content.item(made_id)
                    made_name = made_def.Name if made_def is not None else str(made_id)
                    entry.messages.append(
                        f"{unit.Name} 修煉{item.Name}製藥成功 {made_name} x{made_count}")
                    settlement.messages.append(
                        f"{unit.Name} 修煉{item.Name}製藥成功 {made_name} x{made_count}")
        entry.exp_after = unit.Exp
        entry.exp_for_item_after = unit.ExpForItem
        settlement.units.append(entry)
    return settlement
