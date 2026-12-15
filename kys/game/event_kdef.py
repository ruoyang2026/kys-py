"""Legacy Event.cpp kdef bytecode interpreter (use_script_ == 0).

C++ Event.cpp stores each event as int16 instructions.  Normal functions are
encoded as [opcode, args...]; bool functions add two relative branch offsets:
[opcode, args..., delta_true, delta_false].
"""
from __future__ import annotations

import os
import struct

# instruction -> (host function name, arg count, returns_bool)
OPS = {
    -1: ("forceexit", 0, False),
    1: ("oldtalk", 3, False),
    2: ("additem", 2, False),
    3: ("modifyevent", 13, False),
    4: ("isusingitem", 1, True),
    5: ("askbattle", 0, True),
    # 6 tryBattle has a dedicated encoding
    7: ("forceexit", 0, False),
    8: ("changemainmapmusic", 1, False),
    9: ("askjoin", 0, True),
    10: ("join", 1, False),
    11: ("askrest", 0, True),
    12: ("rest", 0, False),
    13: ("lightscene", 0, False),
    14: ("darkscene", 0, False),
    15: ("dead", 0, False),
    16: ("inteam", 1, True),
    17: ("setsubmaplayerdata", 5, False),
    18: ("haveitembool", 1, True),
    19: ("oldsetsceneposition", 2, False),
    20: ("teamisfull", 0, True),
    21: ("leaveteam", 1, False),
    22: ("zeroallmp", 0, False),
    23: ("setroleusepoison", 2, False),
    24: ("dead", 0, False),
    25: ("submapviewfromto", 4, False),
    26: ("add3eventnum", 5, False),
    27: ("playanimation", 3, False),
    28: ("checkrolemorality", 3, True),
    29: ("checkroleattack", 3, True),
    30: ("walkfromto", 4, False),
    31: ("checkenoughmoney", 1, True),
    32: ("additemwithouthint", 2, False),
    33: ("oldlearnmagic", 3, False),
    34: ("addiq", 2, False),
    35: ("setrolemagic", 4, False),
    36: ("checkrolesexual", 1, True),
    37: ("addmorality", 1, False),
    38: ("changesubmappic", 4, False),
    39: ("opensubmap", 1, False),
    40: ("settowards", 1, False),
    41: ("roleadditem", 3, False),
    42: ("checkfemaleinteam", 0, True),
    43: ("haveitembool", 1, True),
    44: ("play2animation", 6, False),
    45: ("addspeed", 2, False),
    46: ("addmaxmp", 2, False),
    47: ("addattack", 2, False),
    48: ("addmaxhp", 2, False),
    49: ("setmptype", 2, False),
    # 50 checkHave5Item / instruct_50e
    51: ("asksoftstar", 0, False),
    52: ("showmorality", 0, False),
    53: ("showfame", 0, False),
    54: ("openallsubmap", 0, False),
    55: ("checkeventid", 2, True),
    56: ("addfame", 1, False),
    57: ("breakstonegate", 0, False),
    58: ("fightfortop", 0, False),
    59: ("allleave", 0, False),
    60: ("checksubmappic", 3, True),
    61: ("check14booksplaced", 0, True),
    62: ("backhome", 6, False),
    63: ("setsexual", 2, False),
    64: ("shop", 0, False),
    66: ("playmusic", 1, False),
    67: ("playwave", 1, False),
}


def load_kdef(game_dir: str):
    idx_path = os.path.join(game_dir, "resource", "kdef.idx")
    grp_path = os.path.join(game_dir, "resource", "kdef.grp")
    if not (os.path.exists(idx_path) and os.path.exists(grp_path)):
        return []
    raw = open(idx_path, "rb").read()
    offsets = [0] + list(struct.unpack("<" + "i" * (len(raw) // 4), raw[: len(raw) // 4 * 4]))
    grp = open(grp_path, "rb").read()
    events = []
    for i in range(len(offsets) - 1):
        start, end = offsets[i], offsets[i + 1]
        blob = grp[start:end]
        n = len(blob) // 2
        values = list(struct.unpack("<" + "h" * n, blob[: n * 2])) if n else []
        events.append(values)
    return events


def _e_get(x50, bit_flag: int, index: int):
    return x50[index & 0xFFFF] if (bit_flag & 1) else index


def instruct_50e(x50: list, e1: int, e2: int, e3: int, e4: int, e5: int,
                 e6: int):
    """Subset of Event::instruct_50e (register opcodes 0..11)."""
    code = e1
    if code == 0:
        x50[e2 & 0xFFFF] = e3
    elif code == 1:
        index = e3 + _e_get(x50, e4, 0)
        x50[index & 0xFFFF] = _e_get(x50, e5, 0)
        if e2:
            x50[index & 0xFFFF] &= 0xFF
    elif code == 2:
        index = e3 + e4
        x50[e5 & 0xFFFF] = x50[index & 0xFFFF]
        if e2:
            x50[index & 0xFFFF] &= 0xFF
    elif code == 3:
        idx = _e_get(x50, e5, 0)
        lhs = x50[e4 & 0xFFFF]
        if e2 == 0:
            x50[e3 & 0xFFFF] = lhs + idx
        elif e2 == 1:
            x50[e3 & 0xFFFF] = lhs - idx
        elif e2 == 2:
            x50[e3 & 0xFFFF] = lhs * idx
        elif e2 == 3 and idx:
            x50[e3 & 0xFFFF] = int(lhs / idx)
        elif e2 == 4 and idx:
            x50[e3 & 0xFFFF] = lhs % idx
        elif e2 == 5 and idx:
            x50[e3 & 0xFFFF] = (lhs & 0xFFFFFFFF) // idx
    elif code == 4:
        idx = _e_get(x50, e4, 0)
        lhs = x50[e3 & 0xFFFF]
        conds = {
            0: lhs < idx, 1: lhs <= idx, 2: lhs == idx, 3: lhs != idx,
            4: lhs >= idx, 5: lhs > idx,
        }
        if e2 == 6:
            x50[0x7000] = 0
        elif e2 == 7:
            x50[0x7000] = 1
        else:
            x50[0x7000] = 0 if conds.get(e2, True) else 1
    elif code == 5:
        for i in range(len(x50)):
            x50[i] = 0
    elif code == 11:
        x50[e3 & 0xFFFF] = _e_get(x50, e1, 0) + _e_get(x50, e2, 0)


def run_event(host, code, event_id: int = -1) -> bool:
    e = list(code) + [-1] * 20
    i = 0
    x50 = getattr(host, "x50", None)
    if x50 is None:
        x50 = [0] * 0x10000
        host.x50 = x50
    steps = 0
    while 0 <= i < len(e) - 20 and steps < 100000:
        steps += 1
        op = e[i]
        if op == 6:
            battle_id, delta_win, delta_lose, get_exp = e[i + 1], e[i + 2], e[i + 3], e[i + 4]
            ok = bool(host.call_function("trybattle", [battle_id, get_exp]))
            i += delta_win if ok else delta_lose
            i += 5
            continue
        if op == 50:
            if e[i + 1] > 128:
                ids = e[i + 1:i + 6]
                ok = bool(host.call_function("checkhave5item", ids))
                i += e[i + 6] if ok else e[i + 7]
                i += 8
            else:
                instruct_50e(x50, e[i + 1], e[i + 2], e[i + 3], e[i + 4],
                             e[i + 5], e[i + 6])
                i += 8
            continue
        info = OPS.get(op)
        if info is None:
            i += 1
            continue
        name, argc, returns_bool = info
        args = e[i + 1:i + 1 + argc]
        result = host.call_function(name, args)
        if returns_bool:
            i += argc + 1
            delta_true = e[i]
            delta_false = e[i + 1]
            i += delta_true if result else delta_false
            i += 2
        else:
            i += argc + 1
            if getattr(host, "_cifa_force_exit_flag", False) or name == "forceexit":
                break
    return True
