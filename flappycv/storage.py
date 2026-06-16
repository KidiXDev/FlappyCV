from __future__ import annotations

import struct
from pathlib import Path

from .config import (
    CAPTURE_CAMERA,
    CAPTURE_VIDEO,
    DIFFICULTY_EASY,
    DIFFICULTY_HARD,
    DIFFICULTY_LUNATIC,
    DIFFICULTY_NORMAL,
    GameSettings,
    HIGH_SCORE_FILE,
    SETTINGS_FILE,
)

SETTINGS_MAGIC = b"FBST"
SETTINGS_VERSION = 5
SETTINGS_FORMAT_V1 = "<4sBfBBBhH"
SETTINGS_FORMAT_V2 = "<4sBfBBBBhH"
SETTINGS_FORMAT_V3 = "<4sBfBBBBBhH"
SETTINGS_FORMAT_V4 = "<4sBfBBBBBBhH"
SETTINGS_FORMAT_V5 = "<4sBfBBBBBBBhH"

HIGH_SCORE_MAGIC = b"FBHS"
HIGH_SCORE_VERSION = 1
HIGH_SCORE_FORMAT = "<4sBI"

DIFFICULTY_TO_CODE = {
    DIFFICULTY_EASY: 0,
    DIFFICULTY_NORMAL: 1,
    DIFFICULTY_HARD: 2,
    DIFFICULTY_LUNATIC: 3,
}
CODE_TO_DIFFICULTY = {
    0: DIFFICULTY_EASY,
    1: DIFFICULTY_NORMAL,
    2: DIFFICULTY_HARD,
    3: DIFFICULTY_LUNATIC,
}


class SettingsStore:
    def __init__(self, path: Path = SETTINGS_FILE):
        self.path = path

    def load(self) -> GameSettings:
        if not self.path.exists():
            return GameSettings()

        try:
            raw = self.path.read_bytes()
            if len(raw) < struct.calcsize("<4sB"):
                return GameSettings()

            magic, version = struct.unpack("<4sB", raw[:5])
            if magic != SETTINGS_MAGIC:
                return GameSettings()

            if version == 1:
                header_size = struct.calcsize(SETTINGS_FORMAT_V1)
                if len(raw) < header_size:
                    return GameSettings()
                unpacked = struct.unpack(SETTINGS_FORMAT_V1, raw[:header_size])
                _, _, volume, muted, mode, show_landmarks, camera_index, path_len = unpacked
                show_fps_counter = False
                difficulty = DIFFICULTY_NORMAL
                disable_boss_battle = False
                debug_mode = False
            elif version == SETTINGS_VERSION:
                header_size = struct.calcsize(SETTINGS_FORMAT_V5)
                if len(raw) < header_size:
                    return GameSettings()
                unpacked = struct.unpack(SETTINGS_FORMAT_V5, raw[:header_size])
                (
                    _,
                    _,
                    volume,
                    muted,
                    mode,
                    show_landmarks,
                    show_fps_counter,
                    debug_mode,
                    difficulty_code,
                    disable_boss_battle,
                    camera_index,
                    path_len,
                ) = unpacked
                difficulty = CODE_TO_DIFFICULTY.get(int(difficulty_code), DIFFICULTY_NORMAL)
            elif version == 4:
                header_size = struct.calcsize(SETTINGS_FORMAT_V4)
                if len(raw) < header_size:
                    return GameSettings()
                unpacked = struct.unpack(SETTINGS_FORMAT_V4, raw[:header_size])
                (
                    _,
                    _,
                    volume,
                    muted,
                    mode,
                    show_landmarks,
                    show_fps_counter,
                    debug_mode,
                    difficulty_code,
                    camera_index,
                    path_len,
                ) = unpacked
                difficulty = CODE_TO_DIFFICULTY.get(int(difficulty_code), DIFFICULTY_NORMAL)
                disable_boss_battle = False
            elif version == 3:
                header_size = struct.calcsize(SETTINGS_FORMAT_V3)
                if len(raw) < header_size:
                    return GameSettings()
                unpacked = struct.unpack(SETTINGS_FORMAT_V3, raw[:header_size])
                (
                    _,
                    _,
                    volume,
                    muted,
                    mode,
                    show_landmarks,
                    show_fps_counter,
                    difficulty_code,
                    camera_index,
                    path_len,
                ) = unpacked
                difficulty = CODE_TO_DIFFICULTY.get(int(difficulty_code), DIFFICULTY_NORMAL)
                disable_boss_battle = False
                debug_mode = False
            elif version == 2:
                header_size = struct.calcsize(SETTINGS_FORMAT_V2)
                if len(raw) < header_size:
                    return GameSettings()
                unpacked = struct.unpack(SETTINGS_FORMAT_V2, raw[:header_size])
                _, _, volume, muted, mode, show_landmarks, show_fps_counter, camera_index, path_len = unpacked
                difficulty = DIFFICULTY_NORMAL
                disable_boss_battle = False
                debug_mode = False
            else:
                return GameSettings()

            path_start = header_size
            path_end = path_start + path_len
            if path_len < 0 or path_end > len(raw):
                return GameSettings()

            video_path = raw[path_start:path_end].decode("utf-8", errors="ignore")
            capture_mode = CAPTURE_CAMERA if mode == 0 else CAPTURE_VIDEO
            return GameSettings(
                master_volume=max(0.0, min(1.0, float(volume))),
                muted=bool(muted),
                capture_mode=capture_mode,
                camera_index=int(camera_index),
                video_path=video_path,
                show_landmarks=bool(show_landmarks),
                show_fps_counter=bool(show_fps_counter),
                difficulty=difficulty,
                disable_boss_battle=bool(disable_boss_battle),
                debug_mode=bool(debug_mode),
            )
        except Exception:
            return GameSettings()

    def save(self, settings: GameSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        mode = 0 if settings.capture_mode == CAPTURE_CAMERA else 1
        video_path_bytes = settings.video_path.encode("utf-8", errors="ignore")
        difficulty_code = DIFFICULTY_TO_CODE.get(settings.difficulty, DIFFICULTY_TO_CODE[DIFFICULTY_NORMAL])
        payload = struct.pack(
            SETTINGS_FORMAT_V5,
            SETTINGS_MAGIC,
            SETTINGS_VERSION,
            max(0.0, min(1.0, settings.master_volume)),
            int(bool(settings.muted)),
            mode,
            int(bool(settings.show_landmarks)),
            int(bool(settings.show_fps_counter)),
            int(bool(settings.debug_mode)),
            int(difficulty_code),
            int(bool(settings.disable_boss_battle)),
            int(settings.camera_index),
            len(video_path_bytes),
        )
        self.path.write_bytes(payload + video_path_bytes)


class HighScoreStore:
    def __init__(self, path: Path = HIGH_SCORE_FILE):
        self.path = path

    def load(self) -> int:
        if not self.path.exists():
            return 0

        try:
            raw = self.path.read_bytes()
            expected_size = struct.calcsize(HIGH_SCORE_FORMAT)
            if len(raw) < expected_size:
                return 0
            magic, version, value = struct.unpack(HIGH_SCORE_FORMAT, raw[:expected_size])
            if magic != HIGH_SCORE_MAGIC or version != HIGH_SCORE_VERSION:
                return 0
            return int(value)
        except Exception:
            return 0

    def save(self, score: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        score = max(0, int(score))
        payload = struct.pack(HIGH_SCORE_FORMAT, HIGH_SCORE_MAGIC, HIGH_SCORE_VERSION, score)
        self.path.write_bytes(payload)
