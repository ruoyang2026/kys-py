"""Ported from src/Save.cpp, src/SaveSlot.h, src/NewSave.cpp (read-only subset)."""
from __future__ import annotations

import os
import sqlite3
import zipfile
from dataclasses import dataclass, field


@dataclass
class BaseInfo:
    InShip: int = 0
    InSubMap: int = -1
    MainMapX: int = 240
    MainMapY: int = 240
    SubMapX: int = 0
    SubMapY: int = 0
    FaceTowards: int = 1
    ShipX: int = 0
    ShipY: int = 0
    ShipX1: int = 0
    ShipY1: int = 0
    Encode: int = 0
    Team: list[int] = field(default_factory=lambda: [-1] * 6)


BASE_FIELDS = [
    "InShip", "InSubMap", "MainMapX", "MainMapY", "SubMapX", "SubMapY",
    "FaceTowards", "ShipX", "ShipY", "ShipX1", "ShipY1", "Encode",
    "Team0", "Team1", "Team2", "Team3", "Team4", "Team5",
]


class Save:
    def __init__(self, game_dir: str):
        self.dir = os.path.join(game_dir, "save")
        self.conn: sqlite3.Connection | None = None
        self.base = BaseInfo()
        self.roles: list[dict] = []
        self.items: list[dict] = []
        self.magics: list[dict] = []
        self.submaps: list[dict] = []
        self.shops: list[dict] = []
        self.bag: list[tuple[int, int]] = []

    def slot_archive(self, number: int) -> str:
        return os.path.join(self.dir, f"{number}.zip")

    def slot_database(self, number: int) -> str:
        return os.path.join(self.dir, f"{number}.db")

    def _open_db(self, number: int):
        archive = self.slot_archive(number)
        if os.path.exists(archive):
            with zipfile.ZipFile(archive) as z:
                name = next((n for n in z.namelist() if n.lower().endswith(".db")), None)
                if name is None:
                    return False
                data = z.read(name)
            conn = sqlite3.connect(":memory:")
            conn.deserialize(data)
        else:
            db = self.slot_database(number)
            if not os.path.exists(db) or os.path.getsize(db) == 0:
                return False
            conn = sqlite3.connect(db)
        self.conn = conn
        return True

    def load(self, number: int) -> bool:
        if not self._open_db(number):
            return False
        conn = self.conn
        try:
            row = conn.execute("select * from base limit 1").fetchone()
        except sqlite3.Error:
            return False
        if row is None:
            return False
        values = list(row) + [0] * 18
        base = BaseInfo()
        for i, name in enumerate(BASE_FIELDS):
            if name.startswith("Team"):
                base.Team[int(name[4:])] = int(values[i])
            else:
                setattr(base, name, int(values[i]))
        self.base = base
        self.bag = [tuple(r) for r in conn.execute("select * from bag")]
        self.roles = self._rows("role")
        self.items = self._rows("item")
        self.magics = self._rows("magic")
        self.submaps = self._rows("submap")
        self.shops = self._rows("shop")
        return True

    def _rows(self, table: str) -> list[dict]:
        if self.conn is None:
            return []
        try:
            cur = self.conn.execute(f"select * from {table}")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur]
        except sqlite3.Error:
            return []

    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None
