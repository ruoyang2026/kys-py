"""Ported from mlcc Random.h (scARsty/mlcc @ e75a79e) RandomDouble.

All rule code consumes a RandomSource instead of global random state.
"""
from __future__ import annotations

import random
from typing import Iterable, Protocol


class RandomSource(Protocol):
    def set_seed(self, seed: int | None = None) -> None: ...
    def rand(self) -> float: ...
    def rand_int(self, n: int) -> int: ...
    def rand_int_range(self, n1: int, n2: int) -> int: ...


class StdRandom:
    """Python implementation of Random<double> using MT19937 (random.Random)."""

    def __init__(self, seed: int | None = None):
        self._rng = random.Random()
        self.set_seed(seed)

    def set_seed(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)

    def rand(self) -> float:
        return self._rng.random()

    def rand_int(self, n: int) -> int:
        return int(self.rand() * n)

    def rand_int_range(self, n1: int, n2: int) -> int:
        return n1 + int(self.rand() * (n2 - n1))

    def get_generator(self) -> random.Random:
        return self._rng


class ScriptedRandom:
    """Deterministic RandomSource backed by a finite float sequence."""

    def __init__(self, values: Iterable[float]):
        self._initial = [float(v) for v in values]
        self._values = list(self._initial)
        self._index = 0

    def set_seed(self, seed: int | None = None) -> None:
        self._values = list(self._initial)
        self._index = 0

    def rand(self) -> float:
        if not self._values:
            raise RuntimeError("ScriptedRandom sequence exhausted")
        value = self._values.pop(0)
        self._index += 1
        return value

    def rand_int(self, n: int) -> int:
        return int(self.rand() * n)

    def rand_int_range(self, n1: int, n2: int) -> int:
        return n1 + int(self.rand() * (n2 - n1))
