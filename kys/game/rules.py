"""Ported from src/Types.cpp: role max values, level-up list, special item ids."""
from __future__ import annotations

import os
import re

DEFAULTS = {
    "Level": 30, "HP": 999, "MP": 999, "PhysicalPower": 100, "Poison": 100,
    "Attack": 100, "Defence": 100, "Speed": 100, "Medicine": 100,
    "UsePoison": 100, "Detoxification": 100, "AntiPoison": 100,
    "Fist": 100, "Sword": 100, "Knife": 100, "Unusual": 100,
    "HiddenWeapon": 100, "Knowledge": 100, "Morality": 100,
    "AttackWithPoison": 100, "Fame": 999, "IQ": 100, "Exp": 99999,
}


class Rules:
    _inst: "Rules | None" = None

    def __init__(self):
        self.max_values = dict(DEFAULTS)
        self.level_up_list: list[int] = []
        self.money_item_id = 174
        self.compass_item_id = 182

    @classmethod
    def get(cls) -> "Rules":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    @classmethod
    def load(cls, game) -> "Rules":
        rules = cls.get()
        for name, default in DEFAULTS.items():
            rules.max_values[name] = game.get_int("constant", name, default)
        path = os.path.join(game.PATH(), "list", "levelup.txt")
        if os.path.exists(path):
            text = open(path, encoding="utf-8", errors="replace").read()
            rules.level_up_list = [int(v) for v in re.findall(r"\d+", text)]
        need = rules.max_values["Level"]
        if len(rules.level_up_list) < need:
            rules.level_up_list.extend([60000] * (need - len(rules.level_up_list)))
        rules.money_item_id = game.get_int("constant", "MoneyItemID", 174)
        rules.compass_item_id = game.get_int("constant", "CompassItemID", 182)
        return rules
