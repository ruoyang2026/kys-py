"""Separated NPC data, rendering and interaction layers.

Legacy adapter reads/writes SubMapEvent event slots and EventIndex layer 3.
"""
from __future__ import annotations

from dataclasses import dataclass

SUBMAP_COORD = 64
SUBMAP_EVENT_COUNT = 200
SUBMAP_EVENT_SIZE = 11

# SubMapEvent field indices (src/Types.h)
F_CANNOT_WALK = 0
F_INDEX = 1
F_EVENT1 = 2
F_EVENT2 = 3
F_EVENT3 = 4
F_CURRENT_PIC = 5
F_END_PIC = 6
F_BEGIN_PIC = 7
F_PIC_DELAY = 8
F_X = 9
F_Y = 10


@dataclass
class NpcDef:
    id: int = -1
    map_id: int = -1
    x: int = -1
    y: int = -1
    skin: int | str | tuple = 0
    begin_pic: int = 0
    end_pic: int = 0
    pic_delay: int = 0
    cannot_walk: int = 0
    role_id: int = -1
    event1: int = 0
    event2: int = 0
    event3: int = 0
    index: int = 0


@dataclass
class NpcInstance:
    slot: int
    map_id: int
    x: int
    y: int
    current_pic: int
    begin_pic: int
    end_pic: int
    pic_delay: int
    cannot_walk: int
    event1: int
    event2: int
    event3: int
    index: int = 0
    role_id: int = -1
    skin: int | str | tuple | None = None

    def __post_init__(self):
        if self.skin is None:
            self.skin = self.current_pic


def facing_cell(x: int, y: int, towards) -> tuple[int, int]:
    if towards is None or int(towards) == 4:
        return x, y
    tw = int(towards)
    if tw == 2:
        return x - 1, y
    if tw == 1:
        return x + 1, y
    if tw == 0:
        return x, y - 1
    if tw == 3:
        return x, y + 1
    return x, y


class NpcStore:
    def __init__(self, save=None, submap_index: int = -1,
                 map_id: int = -1, layers=None, events=None):
        if save is not None:
            index = int(submap_index)
            self.info = save.submap_info(index)
            self.map_id = int(self.info.get("ID", -1))
            self.layers = save.submap_layers[index]
            self.events = save.submap_events[index]
        else:
            self.info = {}
            self.map_id = int(map_id)
            self.layers = layers
            self.events = events
        self.revision = 0

    @classmethod
    def from_arrays(cls, map_id: int, layers, events) -> "NpcStore":
        return cls(map_id=map_id, layers=layers, events=events)

    def _layer(self):
        return self.layers[3] if self.layers is not None and len(self.layers) > 3 else None

    def _in_map(self, x: int, y: int) -> bool:
        return 0 <= x < SUBMAP_COORD and 0 <= y < SUBMAP_COORD

    def event_slot_at(self, x: int, y: int) -> int | None:
        layer = self._layer()
        if layer is None or not self._in_map(x, y):
            return None
        slot = int(layer[x + y * SUBMAP_COORD])
        if 0 <= slot < SUBMAP_EVENT_COUNT:
            return slot
        return None

    def _slot_cells(self, slot: int):
        layer = self._layer()
        if layer is None:
            return []
        cells = []
        for y in range(SUBMAP_COORD):
            base = y * SUBMAP_COORD
            for x in range(SUBMAP_COORD):
                if int(layer[base + x]) == slot:
                    cells.append((x, y))
        return cells

    def _allocate_slot(self) -> int:
        used = set()
        layer = self._layer()
        if layer is not None:
            for i in range(min(len(layer), SUBMAP_COORD * SUBMAP_COORD)):
                slot = int(layer[i])
                if 0 <= slot < SUBMAP_EVENT_COUNT:
                    used.add(slot)
        for slot in range(SUBMAP_EVENT_COUNT):
            if slot not in used:
                return slot
        raise ValueError("no free NPC event slot")

    def _read_fields(self, slot: int) -> list[int]:
        base = slot * SUBMAP_EVENT_SIZE
        if self.events is None or base + SUBMAP_EVENT_SIZE > len(self.events):
            return [0] * SUBMAP_EVENT_SIZE
        return [int(self.events[base + i]) for i in range(SUBMAP_EVENT_SIZE)]

    def _write_field(self, slot: int, field: int, value: int) -> None:
        base = slot * SUBMAP_EVENT_SIZE
        if self.events is not None and base + field < len(self.events):
            self.events[base + field] = int(value)
            self.revision += 1

    def _write_fields(self, slot: int, fields: list[int]) -> None:
        base = slot * SUBMAP_EVENT_SIZE
        if self.events is None:
            return
        for i in range(min(SUBMAP_EVENT_SIZE, len(fields))):
            if base + i < len(self.events):
                self.events[base + i] = int(fields[i])
        self.revision += 1

    def _set_layer_cell(self, x: int, y: int, slot: int) -> None:
        layer = self._layer()
        if layer is not None and self._in_map(x, y):
            layer[x + y * SUBMAP_COORD] = int(slot)
            self.revision += 1

    def _clear_slot_cells(self, slot: int) -> None:
        layer = self._layer()
        if layer is None:
            return
        for i in range(min(len(layer), SUBMAP_COORD * SUBMAP_COORD)):
            if int(layer[i]) == slot:
                layer[i] = -1
                self.revision += 1

    def instance(self, slot: int, cell: tuple[int, int] | None = None) -> NpcInstance:
        fields = self._read_fields(slot)
        if cell is None:
            x = fields[F_X] if 0 <= fields[F_X] < SUBMAP_COORD else -1
            y = fields[F_Y] if 0 <= fields[F_Y] < SUBMAP_COORD else -1
        else:
            x, y = cell
        return NpcInstance(
            slot=int(slot), map_id=self.map_id, x=x, y=y,
            current_pic=fields[F_CURRENT_PIC],
            begin_pic=fields[F_BEGIN_PIC], end_pic=fields[F_END_PIC],
            pic_delay=fields[F_PIC_DELAY],
            cannot_walk=fields[F_CANNOT_WALK],
            event1=fields[F_EVENT1], event2=fields[F_EVENT2],
            event3=fields[F_EVENT3], index=fields[F_INDEX],
            role_id=-1, skin=fields[F_CURRENT_PIC],
        )

    def npc_at_cell(self, x: int, y: int) -> NpcInstance | None:
        slot = self.event_slot_at(x, y)
        if slot is None:
            return None
        return self.instance(slot, (x, y))

    def list_npcs(self, include_hidden: bool = True) -> list[NpcInstance]:
        result = []
        seen = set()
        layer = self._layer()
        if layer is None:
            return result
        for y in range(SUBMAP_COORD):
            base = y * SUBMAP_COORD
            for x in range(SUBMAP_COORD):
                slot = int(layer[base + x])
                if not (0 <= slot < SUBMAP_EVENT_COUNT) or slot in seen:
                    continue
                seen.add(slot)
                inst = self.instance(slot, (x, y))
                if include_hidden or inst.current_pic > 0:
                    result.append(inst)
        return result

    def define(self, npc: NpcDef) -> NpcInstance:
        if not self._in_map(npc.x, npc.y):
            raise ValueError("NPC position out of submap bounds")
        if not isinstance(npc.skin, int):
            raise TypeError("legacy NpcStore expects integer CurrentPic skin")
        slot = int(npc.id)
        if slot < 0:
            slot = self._allocate_slot()
        elif not (0 <= slot < SUBMAP_EVENT_COUNT):
            raise ValueError("NPC slot out of range")
        self._clear_slot_cells(slot)
        current = int(npc.skin)
        fields = [
            int(npc.cannot_walk), int(npc.index),
            int(npc.event1), int(npc.event2), int(npc.event3),
            current, int(npc.end_pic), int(npc.begin_pic),
            int(npc.pic_delay), int(npc.x), int(npc.y),
        ]
        self._write_fields(slot, fields)
        self._set_layer_cell(npc.x, npc.y, slot)
        return self.instance(slot)

    def move(self, slot: int, x: int, y: int) -> NpcInstance:
        if not self._in_map(x, y):
            raise ValueError("NPC position out of submap bounds")
        self._clear_slot_cells(slot)
        self._write_field(slot, F_X, x)
        self._write_field(slot, F_Y, y)
        self._set_layer_cell(x, y, slot)
        return self.instance(slot, (x, y))

    def set_pic(self, slot: int, pic: int, begin: int | None = None,
                end: int | None = None, delay: int | None = None) -> None:
        self._write_field(slot, F_CURRENT_PIC, int(pic))
        if begin is None and end is None:
            self._write_field(slot, F_BEGIN_PIC, int(pic))
            self._write_field(slot, F_END_PIC, int(pic))
        else:
            if begin is not None:
                self._write_field(slot, F_BEGIN_PIC, int(begin))
            if end is not None:
                self._write_field(slot, F_END_PIC, int(end))
        if delay is not None:
            self._write_field(slot, F_PIC_DELAY, int(delay))

    def set_anim(self, slot: int, begin: int, end: int, delay: int = 0) -> None:
        self._write_field(slot, F_BEGIN_PIC, int(begin))
        self._write_field(slot, F_END_PIC, int(end))
        self._write_field(slot, F_PIC_DELAY, int(delay))
        self._write_field(slot, F_CURRENT_PIC, int(begin))

    def set_block(self, slot: int, cannot_walk: int) -> None:
        self._write_field(slot, F_CANNOT_WALK, int(cannot_walk))

    def set_events(self, slot: int, event1: int = 0, event2: int = 0,
                   event3: int = 0) -> None:
        self._write_field(slot, F_EVENT1, int(event1))
        self._write_field(slot, F_EVENT2, int(event2))
        self._write_field(slot, F_EVENT3, int(event3))

    def is_blocked_at(self, x: int, y: int) -> bool:
        inst = self.npc_at_cell(x, y)
        return bool(inst is not None and inst.cannot_walk != 0)

    def init_animations(self) -> None:
        for slot in range(SUBMAP_EVENT_COUNT):
            fields = self._read_fields(slot)
            begin = fields[F_BEGIN_PIC]
            end = fields[F_END_PIC]
            if begin < end:
                current = begin + (fields[F_PIC_DELAY] * 2) % (end - begin)
                self._write_field(slot, F_CURRENT_PIC, current)

    def update_animations(self) -> None:
        for slot in range(SUBMAP_EVENT_COUNT):
            fields = self._read_fields(slot)
            begin = fields[F_BEGIN_PIC]
            end = fields[F_END_PIC]
            if begin < end:
                current = fields[F_CURRENT_PIC] + 1
                if current > end:
                    current = begin
                self._write_field(slot, F_CURRENT_PIC, current)


class NpcRenderer:
    def __init__(self, store: NpcStore, skin_resolver=None):
        self.store = store
        self.skin_resolver = skin_resolver

    def visible_at(self, x: int, y: int) -> NpcInstance | None:
        inst = self.store.npc_at_cell(x, y)
        if inst is None:
            return None
        skin = inst.skin
        if isinstance(skin, int):
            if skin <= 0:
                return None
        elif not skin:
            return None
        return inst

    def visible_npcs(self) -> list[NpcInstance]:
        result = []
        for inst in self.store.list_npcs():
            skin = inst.skin
            if isinstance(skin, int) and skin <= 0:
                continue
            if not isinstance(skin, int) and not skin:
                continue
            result.append(inst)
        return result

    def texture_for(self, inst: NpcInstance):
        skin = inst.skin
        if isinstance(skin, int):
            return "smap", skin // 2
        if isinstance(skin, tuple) and len(skin) == 2:
            return str(skin[0]), int(skin[1])
        if isinstance(skin, str):
            if self.skin_resolver is not None:
                return self.skin_resolver(skin)
            if ":" in skin:
                group, num = skin.rsplit(":", 1)
                try:
                    return group, int(num)
                except ValueError:
                    return None
            if skin.isdigit():
                return "smap", int(skin)
            return None
        return None


class NpcInteraction:
    def __init__(self, store: NpcStore, dispatch=None):
        self.store = store
        self.dispatch = dispatch

    def set_dispatch(self, dispatch) -> None:
        self.dispatch = dispatch

    def _emit(self, kind: str, inst: NpcInstance, event_id: int,
              item_id: int = -1) -> bool:
        if self.dispatch is None:
            return True
        return bool(self.dispatch(kind, event_id, inst, item_id))

    def check_enter(self, man_x: int, man_y: int, towards) -> bool:
        tx, ty = facing_cell(man_x, man_y, towards)
        slot = self.store.event_slot_at(tx, ty)
        if slot is None:
            return False
        inst = self.store.instance(slot, (tx, ty))
        if inst.event1 > 0:
            return self._emit("interact", inst, inst.event1)
        return False

    def check_item(self, man_x: int, man_y: int, towards, item_id: int) -> bool:
        tx, ty = facing_cell(man_x, man_y, towards)
        slot = self.store.event_slot_at(tx, ty)
        if slot is None:
            return False
        inst = self.store.instance(slot, (tx, ty))
        if inst.event2 > 0:
            return self._emit("use_item", inst, inst.event2, item_id)
        return False

    def check_pass(self, x: int, y: int) -> bool:
        slot = self.store.event_slot_at(x, y)
        if slot is None:
            return False
        inst = self.store.instance(slot, (x, y))
        if inst.event3 > 0:
            return self._emit("pass", inst, inst.event3)
        return False
