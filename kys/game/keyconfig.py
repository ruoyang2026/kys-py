"""Ported from src/UIKeyConfig.h, src/UIKeyConfig.cpp."""
from __future__ import annotations

from dataclasses import dataclass

DEFAULTS = (97, 119, 100, 115, 106, 105, 107, 109, 112)


@dataclass
class Keys:
    Left: int = 97
    Up: int = 119
    Right: int = 100
    Down: int = 115
    Light: int = 106
    Heavy: int = 105
    Long: int = 107
    Slash: int = 109
    Item: int = 112

    def as_list(self) -> list[int]:
        return [self.Left, self.Up, self.Right, self.Down,
                self.Light, self.Heavy, self.Long, self.Slash, self.Item]


def read_from_string(text: str, keys: Keys | None = None) -> Keys:
    keys = keys or Keys()
    values = []
    current = ""
    for ch in str(text or ""):
        if ch.isdigit() or (ch == "-" and not current):
            current += ch
        else:
            if current:
                values.append(int(current))
                current = ""
    if current:
        values.append(int(current))
    if len(values) >= 8:
        fields = ("Left", "Up", "Right", "Down", "Light", "Heavy", "Long", "Slash", "Item")
        for i, value in enumerate(values[:9]):
            setattr(keys, fields[i], value)
    return keys


def to_string(keys: Keys) -> str:
    return ",".join(str(v) for v in keys.as_list())


def load_keys(game=None) -> Keys:
    if game is None:
        from ..core.config import GameUtil

        game = GameUtil.get_instance()
    return read_from_string(game.get_str("game", "key", ""))


def save_keys(keys: Keys, game=None) -> None:
    if game is None:
        from ..core.config import GameUtil

        game = GameUtil.get_instance()
    game.config.set("game", "key", to_string(keys))
    game.config.save()


# pygame-ce uses SDL keycodes directly (K_LEFT == 1073741904, etc.).
# Keep identity conversion; legacy pygame 1.x constants are not targeted.
SDL_TO_PYGAME = {}
PYGAME_TO_SDL = {}


def to_pygame_code(code: int) -> int:
    return int(code)


def from_pygame_code(code: int) -> int:
    return int(code)


def is_down(pressed, code: int) -> bool:
    key = to_pygame_code(code)
    return 0 <= key < len(pressed) and bool(pressed[key])


def to_event_key(code: int) -> int:
    from ..core import events

    code = to_pygame_code(int(code))
    special = {
        1073741904: events.K_LEFT, 1073741900: events.K_UP,
        1073741903: events.K_RIGHT, 1073741901: events.K_DOWN,
        273: events.K_LEFT, 274: events.K_UP, 275: events.K_RIGHT,
        276: events.K_DOWN, 13: events.K_RETURN, 32: events.K_SPACE,
        27: events.K_ESCAPE,
    }
    if code in special:
        return special[code]
    if 65 <= code <= 90:
        code += 32
    return code


def key_to_display(value: int) -> str:
    try:
        ch = chr(int(value))
        if ch.isprintable():
            return ch.upper()
    except (ValueError, OverflowError):
        pass
    return str(value)
