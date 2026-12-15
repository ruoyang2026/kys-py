"""Quick acceptance battle setup: deterministic random teams from real content."""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass

from .content import ContentRepository
from .grid import BattleGrid, is_out_line
from .inventory import Inventory, MemoryInventory
from .model import BattleFieldDef
from .state import BattleUnit

ALLY_CELLS = [(30, 31), (29, 32), (31, 32), (29, 30), (30, 33), (28, 31), (28, 33), (27, 30)]
ENEMY_CELLS = [(34, 31), (35, 32), (33, 32), (35, 30), (34, 33), (36, 31), (36, 33), (37, 30)]

SCENARIOS = {
    "duel": (1, 1),
    "1v1": (1, 1),
    "group": (3, 3),
    "3v3": (3, 3),
    "large": (6, 6),
    "6v6": (6, 6),
}


@dataclass
class BattleSetup:
    units: list[BattleUnit]
    field: BattleFieldDef | None
    inventory: Inventory
    seed: int
    ally_count: int
    enemy_count: int
    battle_id: int = 0
    battle_exp: int = 0
    auto_allies: bool = False


def _place_cell(grid: BattleGrid, preferred: tuple[int, int],
                occupied: set[tuple[int, int]]) -> tuple[int, int]:
    queue = deque([preferred])
    seen: set[tuple[int, int]] = set()
    while queue:
        p = queue.popleft()
        if p in seen:
            continue
        seen.add(p)
        if is_out_line(p[0], p[1], grid.size):
            continue
        if p not in occupied and grid.can_walk(p[0], p[1]):
            return p
        for q in ((p[0] - 1, p[1]), (p[0] + 1, p[1]),
                  (p[0], p[1] - 1), (p[0], p[1] + 1)):
            if q not in seen:
                queue.append(q)
    return preferred


def random_battle_setup(content: ContentRepository, seed: int,
                        ally_count: int = 3, enemy_count: int = 3,
                        field_id: int | None = 5,
                        inventory: Inventory | None = None,
                        scenario: str | None = None,
                        field: BattleFieldDef | None = None,
                        role_pool=None) -> BattleSetup:
    if scenario and scenario in SCENARIOS:
        ally_count, enemy_count = SCENARIOS[scenario]
    ally_count = max(1, int(ally_count))
    enemy_count = max(1, int(enemy_count))
    rng = random.Random(int(seed))
    if field is None and field_id is not None:
        field = content.battle_field(field_id)
    grid = BattleGrid(field, [])

    roles = list(role_pool) if role_pool is not None else content.all_roles()
    valid_roles = [
        r for r in roles
        if r.MaxHP > 0 and any(content.magic(mid) is not None
                               for mid in r.MagicID if mid > 0)
    ]
    pool = valid_roles or [r for r in roles if r.MaxHP > 0]
    if not pool:
        raise ValueError("no usable roles in content repository")
    total = ally_count + enemy_count
    if len(pool) >= total:
        selected = rng.sample(pool, total)
    else:
        selected = [rng.choice(pool) for _ in range(total)]

    items = sorted(content.all_items(), key=lambda item: item.ID)
    drugs = [it for it in items if it.ItemType == 3
             and (it.AddHP > 0 or it.AddMP > 0 or it.AddPhysicalPower > 0)]
    weapons = [it for it in items if it.ItemType == 4]
    drug = drugs[0] if drugs else None
    weapon = weapons[0] if weapons else None

    if inventory is None:
        inventory = MemoryInventory()
    if drug is not None:
        inventory.add(drug.ID, 3)
    if weapon is not None:
        inventory.add(weapon.ID, 3)

    enemy_taking = [-1, -1, -1, -1]
    enemy_counts = [0, 0, 0, 0]
    slot = 0
    if drug is not None and slot < 4:
        enemy_taking[slot] = drug.ID
        enemy_counts[slot] = 2
        slot += 1
    if weapon is not None and slot < 4:
        enemy_taking[slot] = weapon.ID
        enemy_counts[slot] = 2
        slot += 1

    constants = content.rules()
    occupied: set[tuple[int, int]] = set()
    units: list[BattleUnit] = []
    for index in range(total):
        role = selected[index]
        ally = index < ally_count
        team = 0 if ally else 1
        local_index = index if ally else index - ally_count
        preferred = (ALLY_CELLS if ally else ENEMY_CELLS)[local_index % 8]
        if local_index >= 8:
            if ally:
                preferred = (28 - local_index % 4, 28 + local_index // 4)
            else:
                preferred = (36 + local_index % 4, 28 + local_index // 4)
        cell = _place_cell(grid, preferred, occupied)
        occupied.add(cell)
        unit = BattleUnit.from_role(role, team=team, x=cell[0], y=cell[1])
        unit.HP = unit.MaxHP
        unit.MP = unit.MaxMP
        unit.PhysicalPower = constants.PhysicalPower
        unit.Poison = 0
        unit.Hurt = 0
        unit.Medicine = max(unit.Medicine, 30)
        unit.UsePoison = max(unit.UsePoison, 30)
        unit.Detoxification = max(unit.Detoxification, 30)
        unit.HiddenWeapon = max(unit.HiddenWeapon, 30)
        if ally:
            unit.TakingItem = [-1, -1, -1, -1]
            unit.TakingItemCount = [0, 0, 0, 0]
        else:
            unit.TakingItem = list(enemy_taking)
            unit.TakingItemCount = list(enemy_counts)
        units.append(unit)

    return BattleSetup(units=units, field=field, inventory=inventory,
                       seed=int(seed), ally_count=ally_count,
                       enemy_count=enemy_count)


def _place_formal(grid: BattleGrid, preferred: tuple[int, int],
                  fallback: tuple[int, int],
                  occupied: set[tuple[int, int]]) -> tuple[int, int]:
    x, y = preferred
    if 0 <= x < grid.size and 0 <= y < grid.size:
        if (x, y) not in occupied and grid.can_walk(x, y):
            return (x, y)
        return _place_cell(grid, (x, y), occupied)
    return _place_cell(grid, fallback, occupied)


def formal_battle_setup(content: ContentRepository, battle_info,
                        save=None, inventory: Inventory | None = None,
                        ally_ids=None) -> BattleSetup:
    if battle_info is None:
        raise ValueError("battle info is required")
    field = content.battle_field(int(battle_info.BattleFieldID))
    grid = BattleGrid(field, [])
    auto_allies = False

    if ally_ids is not None:
        ids = [int(i) for i in ally_ids if int(i) >= 0]
    elif int(battle_info.AutoTeamMate[0]) >= 0:
        ids = [int(i) for i in battle_info.AutoTeamMate if int(i) >= 0]
        auto_allies = True
    elif save is not None and any(int(i) >= 0 for i in getattr(save.base, "Team", [])):
        ids = [int(i) for i in getattr(save.base, "Team", []) if int(i) >= 0]
    else:
        ids = [int(i) for i in battle_info.TeamMate if int(i) >= 0]

    ally_roles = []
    seen = set()
    for rid in ids:
        if rid in seen:
            continue
        role = content.role(rid)
        if role is None:
            continue
        ally_roles.append(role)
        seen.add(rid)
        if len(ally_roles) >= 6:
            break
    if not ally_roles:
        for rid in battle_info.TeamMate:
            rid = int(rid)
            if rid < 0 or rid in seen:
                continue
            role = content.role(rid)
            if role is not None:
                ally_roles.append(role)
                seen.add(rid)
                if len(ally_roles) >= 6:
                    break
    if not ally_roles:
        all_roles = [r for r in content.all_roles() if r.MaxHP > 0]
        if all_roles:
            ally_roles.append(all_roles[0])

    enemy_roles = []
    for i in range(20):
        rid = int(battle_info.Enemy[i])
        if rid < 0:
            continue
        role = content.role(rid)
        if role is not None:
            enemy_roles.append((i, role))
    if not enemy_roles:
        raise ValueError("battle has no valid enemies")

    occupied: set[tuple[int, int]] = set()
    units: list[BattleUnit] = []
    for i, role in enemy_roles:
        preferred = (int(battle_info.EnemyX[i]), int(battle_info.EnemyY[i]))
        cell = _place_formal(grid, preferred, ENEMY_CELLS[len(units) % 8], occupied)
        occupied.add(cell)
        units.append(BattleUnit.from_role(role, team=1, x=cell[0], y=cell[1]))
    for idx, role in enumerate(ally_roles):
        if idx < 6:
            preferred = (int(battle_info.TeamMateX[idx]), int(battle_info.TeamMateY[idx]))
        else:
            preferred = (-1, -1)
        cell = _place_formal(grid, preferred, ALLY_CELLS[idx % 8], occupied)
        occupied.add(cell)
        units.append(BattleUnit.from_role(role, team=0, x=cell[0], y=cell[1]))

    if inventory is None:
        inventory = content.inventory()
    return BattleSetup(
        units=units, field=field, inventory=inventory,
        seed=int(battle_info.ID), ally_count=len(ally_roles),
        enemy_count=len(enemy_roles), battle_id=int(battle_info.ID),
        battle_exp=int(battle_info.Exp), auto_allies=auto_allies,
    )


def formal_battle_setup_by_id(content: ContentRepository, battle_id: int,
                              save=None, inventory: Inventory | None = None,
                              ally_ids=None) -> BattleSetup:
    info = content.battle_info(int(battle_id))
    if info is None:
        raise ValueError(f"unknown battle id {battle_id}")
    return formal_battle_setup(content, info, save=save, inventory=inventory,
                               ally_ids=ally_ids)
