"""Ported from src/Save.cpp, src/SaveSlot.h, src/NewSave.cpp (read-only subset)."""
from __future__ import annotations

import json
import os
import sqlite3
import zipfile
from array import array
from dataclasses import dataclass, field

SUBMAP_COORD = 64
SUBMAP_LAYERS = 6
SUBMAP_EVENTS = 200
SUBMAP_EVENT_SIZE = 22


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

ROLE_FIELDS = [
    "ID", "HeadID", "IncLife", "UnUse", "Name", "Nick", "Sexual", "Level",
    "Exp", "HP", "MaxHP", "Hurt", "Poison", "PhysicalPower", "ExpForMakeItem",
    "Equip0", "Equip1",
    "EquipMagic0", "EquipMagic1", "EquipMagic2", "EquipMagic3",
    "EquipMagic2_0", "EquipMagic2_1", "EquipMagic2_2", "EquipMagic2_3",
    "EquipItem", "MPType", "MP", "MaxMP", "Attack", "Speed", "Defence",
    "Medicine", "UsePoison", "Detoxification", "AntiPoison",
    "Fist", "Sword", "Knife", "Unusual", "HiddenWeapon",
    "Knowledge", "Morality", "AttackWithPoison", "AttackTwice", "Fame", "IQ",
    "PracticeItem", "ExpForItem",
] + [f"MagicID{i}" for i in range(10)] + [f"MagicLevel{i}" for i in range(10)] \
  + [f"TakingItem{i}" for i in range(4)] + [f"TakingItemCount{i}" for i in range(4)]

ITEM_FIELDS = ["ID", "Name", "Introduction"]
MAGIC_FIELDS = ["ID", "Name"]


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
        self.submap_layers: list[list[array]] = []
        self.submap_events: list[array] = []
        self.zip_entries: dict[str, bytes] = {}
        self.story: dict = {}
        self.slot = -1
        self.role_list: list[dict] = []
        self.role_by_id: dict[int, dict] = {}
        self.item_index: dict[int, tuple] = {}
        self.item_rows: dict[int, dict] = {}
        self.magic_index: dict[int, str] = {}
        self.shop_list: list[dict] = []

    def slot_archive(self, number: int) -> str:
        return os.path.join(self.dir, f"{number}.zip")

    def slot_database(self, number: int) -> str:
        return os.path.join(self.dir, f"{number}.db")

    def _open_db(self, number: int):
        archive = self.slot_archive(number)
        if os.path.exists(archive):
            with zipfile.ZipFile(archive) as z:
                self.zip_entries = {n: z.read(n) for n in z.namelist()}
            name = next((n for n in self.zip_entries if n.lower().endswith(".db")), None)
            if name is None:
                return False
            data = self.zip_entries[name]
            conn = sqlite3.connect(":memory:")
            conn.deserialize(data)
        else:
            db = self.slot_database(number)
            if not os.path.exists(db) or os.path.getsize(db) == 0:
                return False
            conn = sqlite3.connect(db)
            layers = os.path.join(self.dir, "allsin.grp" if number == 0 else f"s{number}.grp")
            events = os.path.join(self.dir, "alldef.grp" if number == 0 else f"d{number}.grp")
            if os.path.exists(layers):
                self.zip_entries["s1.grp"] = open(layers, "rb").read()
            if os.path.exists(events):
                self.zip_entries["d1.grp"] = open(events, "rb").read()
        self.conn = conn
        self.slot = number
        raw = self.zip_entries.get("story.json")
        if raw:
            try:
                self.story = json.loads(raw.decode("utf-8"))
            except Exception:
                self.story = {}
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
        self._build_indexes()
        self._load_submap_arrays()
        return True

    @staticmethod
    def _map_row(row: dict, fields: list[str]) -> dict:
        values = list(row.values())
        return {name: values[i] for i, name in enumerate(fields) if i < len(values)}

    def _build_indexes(self):
        self.role_list = [self._map_row(r, ROLE_FIELDS) for r in self.roles]
        self.role_by_id = {int(r["ID"]): r for r in self.role_list if "ID" in r}
        self.item_index = {}
        self.item_rows = {}
        for r in self.items:
            vals = list(r.values())
            if len(vals) >= 2:
                name = str(vals[1])
                texts = [v for v in vals[2:] if isinstance(v, str) and len(v) > 1]
                intro = max(texts, key=len) if texts else ""
                self.item_index[int(vals[0])] = (name, intro)
                self.item_rows[int(vals[0])] = dict(r)
        self.magic_index = {}
        for r in self.magics:
            vals = list(r.values())
            if len(vals) >= 2:
                self.magic_index[int(vals[0])] = str(vals[1])
        self.shop_list = []
        for r in self.shops:
            vals = list(r.values())
            if len(vals) >= 15:
                self.shop_list.append({
                    "items": [int(vals[i]) for i in range(5)],
                    "total": [int(vals[5 + i]) for i in range(5)],
                    "price": [int(vals[10 + i]) for i in range(5)],
                })

    def item_name(self, item_id: int) -> str:
        entry = self.item_index.get(item_id)
        return entry[0] if entry else f"物品{item_id}"

    def item_intro(self, item_id: int) -> str:
        entry = self.item_index.get(item_id)
        return entry[1] if entry else ""

    def magic_name(self, magic_id: int) -> str:
        return self.magic_index.get(magic_id, f"武功{magic_id}")

    def item_effect(self, item_id: int) -> dict:
        row = self.item_rows.get(item_id, {})
        return {
            "HP": int(row.get("加生命", 0) or 0),
            "MaxHP": int(row.get("加生命最大值", 0) or 0),
            "MP": int(row.get("加内力", 0) or 0),
            "MaxMP": int(row.get("加内力最大值", 0) or 0),
            "Magic": int(row.get("练出武功", -1) or -1),
            "User": int(row.get("使用人", -1) or -1),
        }

    MONEY_ITEM_ID = 174

    def bag_count(self, item_id: int) -> int:
        return sum(int(cnt) for iid, cnt in self.bag if int(iid) == item_id)

    def add_item(self, item_id: int, count: int) -> int:
        if count <= 0:
            return 0
        for i, (iid, cnt) in enumerate(self.bag):
            if int(iid) == item_id:
                self.bag[i] = (item_id, int(cnt) + count)
                return 0
        for i, (iid, cnt) in enumerate(self.bag):
            if int(iid) < 0:
                self.bag[i] = (item_id, count)
                return 0
        return count

    def remove_item(self, item_id: int, count: int = 1) -> bool:
        left = count
        for i, (iid, cnt) in enumerate(self.bag):
            if int(iid) != item_id:
                continue
            take = min(left, int(cnt))
            rest = int(cnt) - take
            self.bag[i] = (item_id, rest) if rest > 0 else (-1, 0)
            left -= take
            if left <= 0:
                break
        return left <= 0

    def spend_money(self, amount: int) -> bool:
        if amount <= 0:
            return True
        if self.bag_count(self.MONEY_ITEM_ID) < amount:
            return False
        left = amount
        for i, (iid, cnt) in enumerate(self.bag):
            if int(iid) != self.MONEY_ITEM_ID:
                continue
            take = min(left, int(cnt))
            rest = int(cnt) - take
            self.bag[i] = (self.MONEY_ITEM_ID, rest) if rest > 0 else (-1, 0)
            left -= take
            if left <= 0:
                break
        return left <= 0

    def _load_submap_arrays(self):
        layers = self.zip_entries.get("s1.grp")
        events = self.zip_entries.get("d1.grp")
        count = len(self.submaps)
        self.submap_layers = []
        self.submap_events = []
        if not layers or not events or count <= 0:
            return
        layer_bytes = SUBMAP_LAYERS * SUBMAP_COORD * SUBMAP_COORD * 2
        event_bytes = SUBMAP_EVENTS * SUBMAP_EVENT_SIZE
        for i in range(count):
            start = i * layer_bytes
            blob = layers[start:start + layer_bytes]
            arr = array("h")
            arr.frombytes(blob)
            self.submap_layers.append(
                [arr[j * 4096:(j + 1) * 4096] for j in range(SUBMAP_LAYERS)])
            estart = i * event_bytes
            earr = array("h")
            earr.frombytes(events[estart:estart + event_bytes])
            self.submap_events.append(earr)

    def submap_layer(self, index: int, layer: int) -> array | None:
        if 0 <= index < len(self.submap_layers):
            return self.submap_layers[index][layer]
        return None

    def submap_event(self, index: int, event_index: int):
        if not (0 <= index < len(self.submap_events)):
            return None
        if not (0 <= event_index < SUBMAP_EVENTS):
            return None
        arr = self.submap_events[index]
        base = event_index * 11
        return tuple(arr[base:base + 11])

    SUBMAP_FIELDS = [
        "ID", "Name", "ExitMusic", "EntranceMusic", "JumpSubMap", "EntranceCondition",
        "MainEntranceX1", "MainEntranceY1", "MainEntranceX2", "MainEntranceY2",
        "EntranceX", "EntranceY",
        "ExitX1", "ExitX2", "ExitX3", "ExitY1", "ExitY2", "ExitY3",
        "JumpX", "JumpY", "JumpReturnX", "JumpReturnY",
    ]

    def submap_info(self, index: int) -> dict:
        if not (0 <= index < len(self.submaps)):
            return {}
        values = list(self.submaps[index].values())
        info = {}
        for i, name in enumerate(self.SUBMAP_FIELDS):
            info[name] = values[i] if i < len(values) else 0
        return info

    def write(self, slot: int, base: BaseInfo | None = None, bag=None, roles=None,
              shops=None, items=None, magics=None, submaps=None,
              submap_layers=None, submap_events=None, story=None) -> bool:
        conn = self.conn
        if conn is None:
            return False
        try:
            if base is not None:
                values = [base.InShip, base.InSubMap, base.MainMapX, base.MainMapY,
                          base.SubMapX, base.SubMapY, base.FaceTowards, base.ShipX,
                          base.ShipY, base.ShipX1, base.ShipY1, base.Encode] + list(base.Team)
                cur = conn.execute("select * from base limit 1")
                cols = [d[0] for d in cur.description]
                if cols:
                    sets = ",".join(f'"{c}"=?' for c in cols)
                    conn.execute(f"update base set {sets}", values[:len(cols)])
            if bag is not None:
                cur = conn.execute("select * from bag limit 1")
                cols = [d[0] for d in cur.description]
                rowids = [r[0] for r in conn.execute("select rowid from bag order by rowid")]
                if cols and rowids:
                    sets = ",".join(f'"{c}"=?' for c in cols)
                    for rid, entry in zip(rowids, bag):
                        conn.execute(f"update bag set {sets} where rowid=?",
                                     (int(entry[0]), int(entry[1]), rid))
            if roles is not None:
                cur = conn.execute("select * from role limit 1")
                cols = [d[0] for d in cur.description]
                rowids = [r[0] for r in conn.execute("select rowid from role order by rowid")]
                if cols and rowids:
                    for rid, role in zip(rowids, roles):
                        values = [role.get(name, 0) for name in ROLE_FIELDS]
                        known = cols[:len(values)]
                        sets = ",".join(f'"{c}"=?' for c in known)
                        conn.execute(f"update role set {sets} where rowid=?",
                                     tuple(values) + (rid,))
            if shops is not None:
                cur = conn.execute("select * from shop limit 1")
                cols = [d[0] for d in cur.description]
                rowids = [r[0] for r in conn.execute("select rowid from shop order by rowid")]
                if cols and rowids:
                    sets = ",".join(f'"{c}"=?' for c in cols)
                    for rid, shop in zip(rowids, shops):
                        values = list(shop["items"]) + list(shop["total"]) + list(shop["price"])
                        conn.execute(f"update shop set {sets} where rowid=?",
                                     tuple(values[:len(cols)]) + (rid,))
            for table, rows in (("item", items), ("magic", magics), ("submap", submaps)):
                if rows is None:
                    continue
                cur = conn.execute(f"select * from {table} limit 1")
                cols = [d[0] for d in cur.description]
                rowids = [r[0] for r in conn.execute(f"select rowid from {table} order by rowid")]
                if not cols or not rowids:
                    continue
                sets = ",".join(f'"{c}"=?' for c in cols)
                for rid, row in zip(rowids, rows):
                    if isinstance(row, dict):
                        values = [row.get(c, 0) for c in cols]
                    else:
                        values = list(row)[:len(cols)]
                    conn.execute(f"update {table} set {sets} where rowid=?",
                                 tuple(values) + (rid,))
            conn.commit()
            data = conn.serialize()
        except sqlite3.Error:
            return False

        archive = self.slot_archive(slot)
        entries: dict[str, bytes] = {}
        if os.path.exists(archive):
            with zipfile.ZipFile(archive) as z:
                entries = {n: z.read(n) for n in z.namelist()}
        elif os.path.exists(self.slot_archive(0)):
            with zipfile.ZipFile(self.slot_archive(0)) as z:
                entries = {n: z.read(n) for n in z.namelist()}
        dbname = next((n for n in entries if n.lower().endswith(".db")), f"{slot}.db")
        entries[dbname] = data
        if submap_layers is not None:
            entries["s1.grp"] = b"".join(
                layer.tobytes() for sub in submap_layers for layer in sub)
        if submap_events is not None:
            entries["d1.grp"] = b"".join(arr.tobytes() for arr in submap_events)
        if story is not None:
            entries["story.json"] = json.dumps(story, ensure_ascii=False).encode("utf-8")
        os.makedirs(self.dir, exist_ok=True)
        tmp = archive + ".tmp"
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for name, blob in entries.items():
                    z.writestr(name, blob)
            os.replace(tmp, archive)
        except OSError:
            return False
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
