"""Audio: pygame.mixer wrapper. MIDI uses SDL_mixer's native backend on Windows."""
from __future__ import annotations

import os

import pygame


class Audio:
    _inst: "Audio | None" = None

    def __init__(self):
        self.game_dir = ""
        self.theme = None
        self.volume = 0.5
        self.volume_wav = 0.5
        self.current_music = ""
        self.current_music_id = -1
        self.cache: dict[str, pygame.mixer.Sound] = {}

    @classmethod
    def get_instance(cls) -> "Audio":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def init(self, theme=None, game_dir: str = ""):
        self.theme = theme
        self.game_dir = game_dir
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
        except Exception:
            return

    def set_volume(self, v: int):
        self.volume = max(0, min(100, v)) / 100.0
        try:
            pygame.mixer.music.set_volume(self.volume)
        except Exception:
            pass

    def set_volume_wav(self, v: int):
        self.volume_wav = max(0, min(100, v)) / 100.0

    def _find(self, sub: str, name: str) -> str:
        base = os.path.join(self.game_dir, sub)
        for ext in ("", ".ogg", ".wav", ".mp3", ".opus", ".mid", ".midi"):
            p = os.path.join(base, name + ext)
            if os.path.exists(p):
                return p
        return ""

    def play_music(self, track_id: int):
        path = ""
        if self.theme is not None:
            path = self.theme.audio_path(f"music/{track_id}")
        if not path:
            path = self._find("music", str(track_id))
        if not path:
            return
        if path == self.current_music:
            self.current_music_id = track_id
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.volume)
            pygame.mixer.music.play(-1)
            self.current_music = path
            self.current_music_id = track_id
        except Exception:
            pass

    def get_current_music(self) -> int:
        return self.current_music_id

    def play_voice(self, name: str):
        path = ""
        if self.theme is not None:
            path = self.theme.audio_path(f"voice/{name}")
        if not path:
            path = self._find("voice", name)
        if not path:
            return
        snd = self.cache.get(path)
        if snd is None:
            try:
                snd = pygame.mixer.Sound(path)
            except Exception:
                return
            self.cache[path] = snd
        snd.set_volume(self.volume_wav)
        try:
            snd.play()
        except Exception:
            pass

    def play_sound(self, name: str):
        path = ""
        if self.theme is not None:
            path = self.theme.audio_path(f"sound/{name}")
        if not path:
            path = self._find("sound", name)
        if not path:
            return
        snd = self.cache.get(path)
        if snd is None:
            try:
                snd = pygame.mixer.Sound(path)
            except Exception:
                return
            self.cache[path] = snd
        snd.set_volume(self.volume_wav)
        try:
            snd.play()
        except Exception:
            pass

    def pause_music(self):
        try:
            pygame.mixer.music.pause()
        except Exception:
            pass

    def resume_music(self):
        try:
            pygame.mixer.music.unpause()
        except Exception:
            pass

    def stop_music(self):
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
        self.current_music = ""
