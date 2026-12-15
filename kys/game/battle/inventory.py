"""Battle-facing inventory port.

Ported from src/Save.cpp bag operations and src/Types.cpp item usage fields.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ItemStack:
    item_id: int
    count: int


class Inventory(Protocol):
    def entries(self) -> list[ItemStack]: ...
    def count(self, item_id: int) -> int: ...
    def add(self, item_id: int, count: int) -> int: ...
    def remove(self, item_id: int, count: int = 1) -> bool: ...


class MemoryInventory:
    def __init__(self, stacks: list[tuple[int, int]] | None = None, slots: int = 1000):
        self._bag: list[list[int]] = [[-1, 0] for _ in range(max(1, slots))]
        if stacks:
            for i, (item_id, count) in enumerate(stacks):
                if i >= len(self._bag):
                    self._bag.append([-1, 0])
                self._bag[i] = [int(item_id), int(count)]

    def entries(self) -> list[ItemStack]:
        return [ItemStack(int(item_id), int(count))
                for item_id, count in self._bag if int(item_id) >= 0 and int(count) > 0]

    def count(self, item_id: int) -> int:
        return sum(int(count) for iid, count in self._bag
                   if int(iid) == item_id and int(count) > 0)

    def add(self, item_id: int, count: int) -> int:
        if count <= 0:
            return 0
        for entry in self._bag:
            if entry[0] == item_id and entry[1] > 0:
                entry[1] += count
                return 0
        for entry in self._bag:
            if entry[0] < 0:
                entry[0] = item_id
                entry[1] = count
                return 0
        return count

    def remove(self, item_id: int, count: int = 1) -> bool:
        left = count
        for entry in self._bag:
            if entry[0] != item_id or entry[1] <= 0:
                continue
            take = min(left, entry[1])
            entry[1] -= take
            if entry[1] <= 0:
                entry[0] = -1
                entry[1] = 0
            left -= take
            if left <= 0:
                break
        return left <= 0


class SaveInventory:
    def __init__(self, save):
        self._save = save

    def entries(self) -> list[ItemStack]:
        return [ItemStack(int(item_id), int(count))
                for item_id, count in self._save.bag
                if int(item_id) >= 0 and int(count) > 0]

    def count(self, item_id: int) -> int:
        return int(self._save.bag_count(item_id))

    def add(self, item_id: int, count: int) -> int:
        return int(self._save.add_item(item_id, count))

    def remove(self, item_id: int, count: int = 1) -> bool:
        return bool(self._save.remove_item(item_id, count))
