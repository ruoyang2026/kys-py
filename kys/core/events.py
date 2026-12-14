"""Ported from src/GameEventQueue.* / SDL event mapping subset."""
from __future__ import annotations

from dataclasses import dataclass, field

import pygame

EVENT_FIRST = "first"
EVENT_QUIT = "quit"
EVENT_KEY_DOWN = "keydown"
EVENT_KEY_UP = "keyup"
EVENT_TEXT_INPUT = "textinput"
EVENT_MOUSE_MOTION = "mousemotion"
EVENT_MOUSE_BUTTON_DOWN = "mousedown"
EVENT_MOUSE_BUTTON_UP = "mouseup"
EVENT_WINDOW_RESIZED = "resize"
EVENT_GAMEPAD_BUTTON_DOWN = "gbutton_down"
EVENT_GAMEPAD_BUTTON_UP = "gbutton_up"

BUTTON_LEFT = 1
BUTTON_MIDDLE = 2
BUTTON_RIGHT = 3

K_UNKNOWN = 0
K_LEFT = 1
K_RIGHT = 2
K_UP = 3
K_DOWN = 4
K_SPACE = 5
K_ESCAPE = 6
K_RETURN = 7
K_DELETE = 8
K_BACKSPACE = 9
K_TAB = 10
K_PAGEUP = 11
K_PAGEDOWN = 12

_KEY_MAP = {
    pygame.K_LEFT: K_LEFT,
    pygame.K_RIGHT: K_RIGHT,
    pygame.K_UP: K_UP,
    pygame.K_DOWN: K_DOWN,
    pygame.K_SPACE: K_SPACE,
    pygame.K_ESCAPE: K_ESCAPE,
    pygame.K_RETURN: K_RETURN,
    pygame.K_KP_ENTER: K_RETURN,
    pygame.K_DELETE: K_DELETE,
    pygame.K_BACKSPACE: K_BACKSPACE,
    pygame.K_TAB: K_TAB,
    pygame.K_PAGEUP: K_PAGEUP,
    pygame.K_PAGEDOWN: K_PAGEDOWN,
}


@dataclass
class Event:
    type: str
    key: int = 0
    button: int = 0
    x: int = 0
    y: int = 0
    text: str = ""
    raw: object = None


def map_key(keycode: int) -> int:
    if keycode in _KEY_MAP:
        return _KEY_MAP[keycode]
    if pygame.K_a <= keycode <= pygame.K_z:
        return keycode - pygame.K_a + ord("a")
    if pygame.K_0 <= keycode <= pygame.K_9:
        return keycode - pygame.K_0 + ord("0")
    return K_UNKNOWN


class GameEventQueue:
    _inst: "GameEventQueue | None" = None

    def __init__(self):
        self.queue: list[Event] = []

    @classmethod
    def instance(cls) -> "GameEventQueue":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def pump(self):
        from .engine import Engine

        eng = Engine.get_instance()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.queue.append(Event(EVENT_QUIT, raw=e))
            elif e.type == pygame.KEYDOWN:
                self.queue.append(Event(EVENT_KEY_DOWN, key=map_key(e.key), raw=e))
            elif e.type == pygame.KEYUP:
                self.queue.append(Event(EVENT_KEY_UP, key=map_key(e.key), raw=e))
            elif e.type == pygame.TEXTINPUT:
                self.queue.append(Event(EVENT_TEXT_INPUT, text=e.text, raw=e))
            elif e.type == pygame.MOUSEMOTION:
                if self.queue and self.queue[-1].type == EVENT_MOUSE_MOTION:
                    last = self.queue[-1]
                    last.x, last.y = e.pos[0], e.pos[1]
                    last.raw = e
                else:
                    self.queue.append(Event(EVENT_MOUSE_MOTION, x=e.pos[0], y=e.pos[1], raw=e))
            elif e.type == pygame.MOUSEBUTTONDOWN:
                self.queue.append(Event(EVENT_MOUSE_BUTTON_DOWN, button=e.button, x=e.pos[0], y=e.pos[1], raw=e))
            elif e.type == pygame.MOUSEBUTTONUP:
                self.queue.append(Event(EVENT_MOUSE_BUTTON_UP, button=e.button, x=e.pos[0], y=e.pos[1], raw=e))
            elif e.type == pygame.VIDEORESIZE:
                self.queue.append(Event(EVENT_WINDOW_RESIZED, raw=e))
            elif e.type == pygame.WINDOWRESIZED:
                self.queue.append(Event(EVENT_WINDOW_RESIZED, raw=e))
        if eng.stop:
            self.queue.append(Event(EVENT_QUIT))

    def pop(self):
        if self.queue:
            return self.queue.pop(0)
        return None

    def empty(self) -> bool:
        return not self.queue
