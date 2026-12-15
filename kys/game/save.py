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

BASE_COLUMNS = [
    "乘船", "子场景内", "主地图X", "主地图Y", "子场景X", "子场景Y",
    "面朝方向", "船X", "船Y", "船X1", "船Y1", "内部编码",
    "队友1", "队友2", "队友3", "队友4", "队友5", "队友6",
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

ROLE_COLUMNS = [
    "编号", "头像", "生命成长", "无用", "名字", "外号", "性别", "等级",
    "经验", "生命", "生命最大值", "内伤", "中毒", "体力", "物品修炼点数",
    "武器", "防具",
    "装备武功1", "装备武功2", "装备武功3", "装备武功4",
    "二组装备武功1", "二组装备武功2", "二组装备武功3", "二组装备武功4",
    "装备物品", "内力性质", "内力", "内力最大值", "攻击力", "轻功",
    "防御力", "医疗", "用毒", "解毒", "抗毒",
    "拳掌", "御剑", "耍刀", "特殊", "暗器",
    "武学常识", "品德", "攻击带毒", "左右互搏", "声望", "资质",
    "修炼物品", "修炼点数",
] + [f"所会武功{i}" for i in range(1, 11)] + [f"武功等级{i}" for i in range(1, 11)] \
  + [f"携带物品{i}" for i in range(1, 5)] + [f"携带物品数量{i}" for i in range(1, 5)]

ITEM_FIELDS = ["ID", "Name", "Introduction"]
MAGIC_FIELDS = ["ID", "Name"]


SUBMAP_COLUMNS = [
    "编号", "名称", "出门音乐", "进门音乐", "跳转场景", "进入条件",
    "外景入口X1", "外景入口Y1", "外景入口X2", "外景入口Y2",
    "入口X", "入口Y", "出口X1", "出口X2", "出口X3", "出口Y1", "出口Y2", "出口Y3",
    "跳转X", "跳转Y", "跳转返还X", "跳转返还Y",
]


class Save:
    def __init__(self, game_dir: str):
        self.game_dir = game_dir
        self.dir = os.path.join(game_dir, "save")
        self.zip_save = True
        try:
            ini = os.path.join(game_dir, "config", "kysmod.ini")
            if os.path.exists(ini):
                section = ""
                with open(ini, encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("[") and line.endswith("]"):
                            section = line[1:-1].strip().lower()
                        elif section == "game" and "=" in line:
                            key, value = line.split("=", 1)
                            if key.strip().lower() == "zip_save":
                                self.zip_save = int(value.strip() or "1") != 0
        except Exception:
            self.zip_save = True
        self._loaded_zipped = True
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
            self._loaded_zipped = True
        else:
            db = self.slot_database(number)
            if not os.path.exists(db) or os.path.getsize(db) == 0:
                return False
            conn = sqlite3.connect(":memory:")
            conn.deserialize(open(db, "rb").read())
            self._loaded_zipped = False
            layers = os.path.join(self.dir, "allsin.grp" if number == 0 else f"s{number}.grp")
            events = os.path.join(self.dir, "alldef.grp" if number == 0 else f"d{number}.grp")
            if os.path.exists(layers):
                self.zip_entries["s1.grp"] = open(layers, "rb").read()
            if os.path.exists(events):
                self.zip_entries["d1.grp"] = open(events, "rb").read()
        self.conn = conn
        self.slot = number
        raw = self.zip_entries.get("story.json")
        if raw is None and not self._loaded_zipped:
            sidecar = os.path.join(self.dir, f"{number}.story.json")
            if os.path.exists(sidecar):
                raw = open(sidecar, "rb").read()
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
        cur = conn.execute("select * from base limit 1")
        base_cols = [d[0] for d in cur.description]
        base_row = dict(zip(base_cols, row))
        base = BaseInfo()
        for i, name in enumerate(BASE_FIELDS):
            raw = base_row.get(BASE_COLUMNS[i], row[i] if i < len(row) else 0)
            if name.startswith("Team"):
                base.Team[int(name[4:])] = int(raw or 0)
            else:
                setattr(base, name, int(raw or 0))
        self.base = base
        self.bag = [tuple(r) for r in conn.execute("select * from bag")]
        self.roles = self._rows("role")
        self.items = self._rows("item")
        self.magics = self._rows("magic")
        self.submaps = self._rows("submap")
        self.shops = self._rows("shop")
        self._build_indexes()
        self._load_submap_arrays()
        try:
            from ..core.trace import record

            record("save.load", slot=int(number),
                   base={"InSubMap": self.base.InSubMap,
                         "MainMapX": self.base.MainMapX,
                         "MainMapY": self.base.MainMapY,
                         "SubMapX": self.base.SubMapX,
                         "SubMapY": self.base.SubMapY,
                         "FaceTowards": self.base.FaceTowards,
                         "Team": list(self.base.Team)},
                   roles=len(self.role_list), items=len(self.items),
                   magics=len(self.magics), submaps=len(self.submaps),
                   shops=len(self.shop_list), bag=list(self.bag))
        except Exception:
            pass
        if not self._loaded_zipped and self.zip_save:
            try:
                self.write(number, base=self.base, bag=self.bag,
                           roles=self.role_list, shops=self.shop_list,
                           items=self.items, magics=self.magics,
                           submaps=self.submaps,
                           submap_layers=self.submap_layers,
                           submap_events=self.submap_events,
                           story=self.story)
            except Exception:
                pass
        return True

    @staticmethod
    def _map_row(row: dict, fields: list[str], columns: list[str] | None = None) -> dict:
        values = list(row.values())
        if columns:
            return {
                name: row.get(columns[i], values[i] if i < len(values) else 0)
                for i, name in enumerate(fields)
            }
        return {name: values[i] for i, name in enumerate(fields) if i < len(values)}

    def _build_indexes(self):
        self.role_list = [self._map_row(r, ROLE_FIELDS, ROLE_COLUMNS) for r in self.roles]
        self.role_by_id = {int(r["ID"]): r for r in self.role_list if "ID" in r}
        self.item_index = {}
        self.item_rows = {}
        for r in self.items:
            vals = list(r.values())
            if len(vals) >= 2:
                iid = int(r.get("编号", vals[0]))
                name = str(r.get("物品名", vals[1]))
                if "物品说明" in r:
                    intro = str(r.get("物品说明", "") or "")
                else:
                    texts = [v for v in vals[2:] if isinstance(v, str) and len(v) > 1]
                    intro = max(texts, key=len) if texts else ""
                self.item_index[iid] = (name, intro)
                self.item_rows[iid] = r
        self.magic_index = {}
        for r in self.magics:
            vals = list(r.values())
            if len(vals) >= 2:
                mid = int(r.get("编号", vals[0]))
                self.magic_index[mid] = str(r.get("名称", vals[1]))
        self.shop_list = []
        for r in self.shops:
            vals = list(r.values())
            if len(vals) >= 15 or all(f"物品编号{i}" in r for i in range(1, 6)):
                def sv(name, fallback):
                    raw = r.get(name, fallback)
                    try:
                        return int(raw or 0)
                    except (TypeError, ValueError):
                        return 0

                self.shop_list.append({
                    "items": [sv(f"物品编号{i}", vals[i - 1] if i - 1 < len(vals) else 0)
                              for i in range(1, 6)],
                    "total": [sv(f"物品总量{i}", vals[5 + i - 1] if 4 + i < len(vals) else 0)
                              for i in range(1, 6)],
                    "price": [sv(f"物品价格{i}", vals[10 + i - 1] if 9 + i < len(vals) else 0)
                              for i in range(1, 6)],
                })

    def item_name(self, item_id: int) -> str:
        entry = self.item_index.get(item_id)
        return entry[0] if entry else f"物品{item_id}"

    def item_intro(self, item_id: int) -> str:
        entry = self.item_index.get(item_id)
        return entry[1] if entry else ""

    def magic_name(self, magic_id: int) -> str:
        return self.magic_index.get(magic_id, f"武功{magic_id}")

    def item_def(self, item_id: int):
        row = self.item_rows.get(int(item_id))
        if row is None:
            return None
        from .battle.content import item_from_row

        return item_from_row(row)

    def magic_def(self, magic_id: int):
        magic_id = int(magic_id)
        for row in self.magics:
            vals = list(row.values())
            if vals and int(vals[0]) == magic_id:
                from .battle.content import magic_from_row

                return magic_from_row(row)
        return None

    def role_state(self, role_id: int):
        row = self.role_by_id.get(int(role_id))
        if row is None:
            return None
        from .types import RoleState

        return RoleState.from_row(row)

    def write_role_state(self, role) -> None:
        row = self.role_by_id.get(int(role.ID))
        if row is not None:
            role.to_row(row)

    def item_user(self, item_id: int) -> int:
        row = self.item_rows.get(int(item_id), {})
        raw = row.get("使用人", -1)
        if raw is None or raw == "":
            return -1
        try:
            return int(raw)
        except (TypeError, ValueError):
            return -1

    def set_item_user(self, item_id: int, user_id: int) -> None:
        row = self.item_rows.get(int(item_id))
        if row is not None and "使用人" in row:
            row["使用人"] = int(user_id)

    MONEY_ITEM_ID = 174

    def money_item_id(self) -> int:
        try:
            from .rules import Rules

            return int(Rules.get().money_item_id)
        except Exception:
            return int(self.MONEY_ITEM_ID)

    def special_item(self, key: str, default: int) -> int:
        try:
            from ..core.config import GameUtil

            return GameUtil.get_instance().get_int("constant", key, default)
        except Exception:
            return default

    def bag_count(self, item_id: int) -> int:
        return sum(int(cnt) for iid, cnt in self.bag if int(iid) == item_id)

    def arrange_bag(self) -> None:
        counts: dict[int, int] = {}
        for iid, cnt in self.bag:
            iid = int(iid)
            cnt = int(cnt)
            if iid >= 0 and cnt > 0:
                counts[iid] = counts.get(iid, 0) + cnt
        bag_len = len(self.bag)
        slots = [(-1, 0)] * bag_len
        for i, iid in enumerate(sorted(counts)):
            if i >= bag_len:
                break
            slots[i] = (iid, counts[iid])
        self.bag = slots

    def add_item(self, item_id: int, count: int) -> int:
        if item_id < 0 or count == 0:
            return 0
        if count < 0:
            self.remove_item(item_id, -count)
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
        if count <= 0:
            return True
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
        self.arrange_bag()
        return left <= 0

    def spend_money(self, amount: int) -> bool:
        if amount <= 0:
            return True
        money_id = self.money_item_id()
        if self.bag_count(money_id) < amount:
            return False
        return self.remove_item(money_id, amount)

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
        row = self.submaps[index]
        values = list(row.values())
        info = {}
        for i, name in enumerate(self.SUBMAP_FIELDS):
            if SUBMAP_COLUMNS[i] in row:
                info[name] = row.get(SUBMAP_COLUMNS[i], 0)
            else:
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
                vmap = dict(zip(BASE_COLUMNS, values))
                cur = conn.execute("select * from base limit 1")
                cols = [d[0] for d in cur.description]
                upd_cols = [c for c in cols if c in vmap]
                if upd_cols:
                    sets = ",".join(f'"{c}"=?' for c in upd_cols)
                    conn.execute(f"update base set {sets}", tuple(vmap[c] for c in upd_cols))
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
                        vmap = dict(zip(ROLE_COLUMNS, values))
                        for c in cols:
                            if c in role:
                                vmap[c] = role[c]
                        upd_cols = [c for c in cols if c in vmap]
                        if not upd_cols:
                            continue
                        sets = ",".join(f'"{c}"=?' for c in upd_cols)
                        conn.execute(f"update role set {sets} where rowid=?",
                                     tuple(vmap[c] for c in upd_cols) + (rid,))
            if shops is not None:
                cur = conn.execute("select * from shop limit 1")
                cols = [d[0] for d in cur.description]
                rowids = [r[0] for r in conn.execute("select rowid from shop order by rowid")]
                if cols and rowids:
                    sets = ",".join(f'"{c}"=?' for c in cols)
                    for rid, shop in zip(rowids, shops):
                        vmap = {}
                        for i in range(5):
                            vmap[f"物品编号{i + 1}"] = int(shop["items"][i])
                            vmap[f"物品总量{i + 1}"] = int(shop["total"][i])
                            vmap[f"物品价格{i + 1}"] = int(shop["price"][i])
                        values = [vmap.get(c, 0) for c in cols]
                        conn.execute(f"update shop set {sets} where rowid=?",
                                     tuple(values) + (rid,))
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

        os.makedirs(self.dir, exist_ok=True)
        if not self.zip_save:
            try:
                db_path = self.slot_database(slot)
                tmp_db = db_path + ".tmp"
                with open(tmp_db, "wb") as f:
                    f.write(data)
                os.replace(tmp_db, db_path)
                if submap_layers is not None:
                    layer_path = os.path.join(
                        self.dir, "allsin.grp" if slot == 0 else f"s{slot}.grp")
                    blob = b"".join(layer.tobytes() for sub in submap_layers for layer in sub)
                    tmp_l = layer_path + ".tmp"
                    with open(tmp_l, "wb") as f:
                        f.write(blob)
                    os.replace(tmp_l, layer_path)
                if submap_events is not None:
                    event_path = os.path.join(
                        self.dir, "alldef.grp" if slot == 0 else f"d{slot}.grp")
                    blob = b"".join(arr.tobytes() for arr in submap_events)
                    tmp_e = event_path + ".tmp"
                    with open(tmp_e, "wb") as f:
                        f.write(blob)
                    os.replace(tmp_e, event_path)
                if story is not None:
                    sidecar = os.path.join(self.dir, f"{slot}.story.json")
                    with open(sidecar, "w", encoding="utf-8") as f:
                        json.dump(story, f, ensure_ascii=False)
                self._loaded_zipped = False
                try:
                    from ..core.trace import record

                    record("save.write", slot=int(slot), zipped=False,
                           bag=list(self.bag), base={"InSubMap": self.base.InSubMap,
                                                     "MainMapX": self.base.MainMapX,
                                                     "MainMapY": self.base.MainMapY})
                except Exception:
                    pass
                return True
            except OSError:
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
        self._loaded_zipped = True
        try:
            from ..core.trace import record

            record("save.write", slot=int(slot), zipped=True,
                   bag=list(self.bag), base={"InSubMap": self.base.InSubMap,
                                             "MainMapX": self.base.MainMapX,
                                             "MainMapY": self.base.MainMapY})
        except Exception:
            pass
        return True

    def save_all(self, slot: int, story=None) -> bool:
        self.arrange_bag()
        if story is None:
            story = self.story
        return self.write(
            slot, base=self.base, bag=self.bag, roles=self.role_list,
            shops=self.shop_list, items=self.items, magics=self.magics,
            submaps=self.submaps, submap_layers=self.submap_layers,
            submap_events=self.submap_events, story=story,
        )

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
