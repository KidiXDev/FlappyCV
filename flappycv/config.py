from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

CAPTURE_CAMERA = "camera"
CAPTURE_VIDEO = "video"
DIFFICULTY_EASY = "easy"
DIFFICULTY_NORMAL = "normal"
DIFFICULTY_HARD = "hard"
DIFFICULTY_LUNATIC = "lunatic"
DIFFICULTY_LEVELS = (
    DIFFICULTY_EASY,
    DIFFICULTY_NORMAL,
    DIFFICULTY_HARD,
    DIFFICULTY_LUNATIC,
)

FPS = 60
DEFAULT_WINDOW_SIZE = (1280, 720)
MIN_WINDOW_SIZE = (960, 600)
MAX_WINDOW_SIZE = (1600, 900)
PIPE_GAP = 240
PIPE_MARGIN = 120
BASE_PIPE_SPEED = 320.0
PIPE_SPEED_PER_STAGE = 22.0
BASE_PIPE_SPAWN_SECONDS = 1.6
MIN_PIPE_SPAWN_SECONDS = 0.72
PIPE_SPAWN_REDUCTION_PER_STAGE = 0.08
STAGE_ADVANCE_SECONDS = 10.0

import sys

if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    PROJECT_ROOT = Path(sys._MEIPASS)
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent

ASSETS_DIR = PROJECT_ROOT / "assets"
SPRITES_DIR = ASSETS_DIR / "sprites"
AUDIO_DIR = ASSETS_DIR / "audio"
VIDEOS_DIR = ASSETS_DIR / "videos"
DATA_DIR = PROJECT_ROOT / "flappycv" / "data"
SETTINGS_FILE = DATA_DIR / "settings.dat"
HIGH_SCORE_FILE = DATA_DIR / "highscore.dat"


@dataclass
class GameSettings:
    master_volume: float = 0.75
    muted: bool = False
    capture_mode: str = CAPTURE_CAMERA
    camera_index: int = 0
    video_path: str = ""
    show_landmarks: bool = False
    show_fps_counter: bool = False
    difficulty: str = DIFFICULTY_NORMAL
    disable_boss_battle: bool = False
    debug_mode: bool = False
