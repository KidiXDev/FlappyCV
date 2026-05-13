from __future__ import annotations

from pathlib import Path

import pygame

from .config import AUDIO_DIR, GameSettings


class AudioManager:
    def __init__(self, audio_dir: Path = AUDIO_DIR):
        self.audio_dir = audio_dir
        self.enabled = True
        self.master_volume = 0.75
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.bgm_path: Path | None = None

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error:
            self.enabled = False
            return

        self._load_assets()

    def _load_assets(self) -> None:
        if not self.enabled:
            return

        sound_map = {
            "coin": self.audio_dir / "coin.mp3",
            "death": self.audio_dir / "death.mp3",
            "game_over": self.audio_dir / "game-over.mp3",
        }
        for key, path in sound_map.items():
            if path.exists():
                try:
                    self.sounds[key] = pygame.mixer.Sound(str(path))
                except pygame.error:
                    continue

        candidate_bgm = self.audio_dir / "bgm.mp3"
        if candidate_bgm.exists():
            self.bgm_path = candidate_bgm

    def apply_settings(self, settings: GameSettings) -> None:
        self.master_volume = max(0.0, min(1.0, settings.master_volume))
        self.muted = bool(settings.muted)
        self._apply_volume()

    def play_bgm(self) -> None:
        if not self.enabled or self.bgm_path is None:
            return
        try:
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.load(str(self.bgm_path))
                pygame.mixer.music.play(-1)
            self._apply_volume()
        except pygame.error:
            pass

    def stop_bgm(self) -> None:
        if self.enabled:
            pygame.mixer.music.stop()

    def play_sfx(self, key: str) -> pygame.mixer.Channel | None:
        if not self.enabled:
            return None
        sound = self.sounds.get(key)
        if sound is None:
            return None
        sound.set_volume(0.0 if self.muted else self.master_volume)
        return sound.play()

    def _apply_volume(self) -> None:
        if not self.enabled:
            return
        effective_volume = 0.0 if self.muted else self.master_volume
        pygame.mixer.music.set_volume(effective_volume)
        for sound in self.sounds.values():
            sound.set_volume(effective_volume)
