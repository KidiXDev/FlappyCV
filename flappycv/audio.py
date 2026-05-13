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
        self.bgm_tracks: dict[str, Path] = {}
        self.current_bgm_key: str | None = None
        self._pending_bgm_key: str | None = None
        self._pending_bgm_start_ms = 0
        self._pending_bgm_fade_in_ms = 0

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
            self.bgm_tracks["default"] = candidate_bgm

        boss_bgm = self.audio_dir / "boss-battle.mp3"
        if boss_bgm.exists():
            self.bgm_tracks["boss"] = boss_bgm

    def apply_settings(self, settings: GameSettings) -> None:
        self.master_volume = max(0.0, min(1.0, settings.master_volume))
        self.muted = bool(settings.muted)
        self._apply_volume()

    def play_bgm(self, key: str = "default", *, fade_ms: int = 0, force_restart: bool = False) -> None:
        if not self.enabled:
            return
        track_key = key if key in self.bgm_tracks else "default"
        track_path = self.bgm_tracks.get(track_key)
        if track_path is None:
            return
        fade_ms = max(0, int(fade_ms))
        try:
            if (
                not force_restart
                and self.current_bgm_key == track_key
                and self._pending_bgm_key is None
                and pygame.mixer.music.get_busy()
            ):
                self._apply_volume()
                return

            if pygame.mixer.music.get_busy() and fade_ms > 0:
                pygame.mixer.music.fadeout(fade_ms)
                self._pending_bgm_key = track_key
                self._pending_bgm_start_ms = pygame.time.get_ticks() + fade_ms
                self._pending_bgm_fade_in_ms = min(650, max(120, fade_ms // 2))
                self.current_bgm_key = None
                return

            self._start_bgm_track(track_key, fade_ms=fade_ms)
            self._apply_volume()
        except pygame.error:
            pass

    def stop_bgm(self, *, fade_ms: int = 0) -> None:
        if not self.enabled:
            return
        self._pending_bgm_key = None
        self._pending_bgm_start_ms = 0
        self._pending_bgm_fade_in_ms = 0
        self.current_bgm_key = None
        fade_ms = max(0, int(fade_ms))
        if fade_ms > 0 and pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(fade_ms)
            return
        pygame.mixer.music.stop()

    def play_sfx(self, key: str) -> pygame.mixer.Channel | None:
        if not self.enabled:
            return None
        sound = self.sounds.get(key)
        if sound is None:
            return None
        sound.set_volume(0.0 if self.muted else self.master_volume)
        return sound.play()

    def update(self) -> None:
        if not self.enabled or self._pending_bgm_key is None:
            return
        if pygame.time.get_ticks() < self._pending_bgm_start_ms:
            return
        target = self._pending_bgm_key
        fade_in = self._pending_bgm_fade_in_ms
        self._pending_bgm_key = None
        self._pending_bgm_start_ms = 0
        self._pending_bgm_fade_in_ms = 0
        self._start_bgm_track(target, fade_ms=fade_in)
        self._apply_volume()

    def _start_bgm_track(self, key: str, *, fade_ms: int) -> None:
        path = self.bgm_tracks.get(key)
        if path is None:
            return
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.play(-1, fade_ms=max(0, int(fade_ms)))
        self.current_bgm_key = key

    def _apply_volume(self) -> None:
        if not self.enabled:
            return
        effective_volume = 0.0 if self.muted else self.master_volume
        pygame.mixer.music.set_volume(effective_volume)
        for sound in self.sounds.values():
            sound.set_volume(effective_volume)
