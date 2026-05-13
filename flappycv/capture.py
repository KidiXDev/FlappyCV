from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2 as cv

from .config import CAPTURE_CAMERA, CAPTURE_VIDEO, DEFAULT_WINDOW_SIZE, GameSettings


@dataclass
class CaptureState:
    mode: str
    camera_index: int
    video_path: str


def discover_camera_indices(max_index: int = 5) -> list[int]:
    indices: list[int] = []
    for index in range(max_index + 1):
        cap = cv.VideoCapture(index)
        if cap.isOpened():
            ok, _ = cap.read()
            if ok:
                indices.append(index)
        cap.release()
    return indices


def discover_video_files(video_dir: Path) -> list[str]:
    if not video_dir.exists():
        return []
    extensions = {".mp4", ".avi", ".mov", ".mkv", ".wmv"}
    files = [
        path.resolve().as_posix()
        for path in sorted(video_dir.iterdir())
        if path.is_file() and path.suffix.lower() in extensions
    ]
    return files


def probe_video_size(video_path: str) -> tuple[int, int] | None:
    cap = cv.VideoCapture(video_path)
    if not cap.isOpened():
        cap.release()
        return None

    width = int(cap.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
    if width <= 0 or height <= 0:
        ok, frame = cap.read()
        if ok and frame is not None:
            height, width = frame.shape[:2]
    cap.release()

    if width <= 0 or height <= 0:
        return None
    return width, height


class CaptureSource:
    def __init__(self) -> None:
        self._capture: cv.VideoCapture | None = None
        self._reader_thread: threading.Thread | None = None
        self._reader_stop = threading.Event()
        self._frame_lock = threading.Lock()
        self._latest_frame: cv.typing.MatLike | None = None
        self._latest_seq = 0
        self.state = CaptureState(
            mode=CAPTURE_CAMERA,
            camera_index=0,
            video_path="",
        )

    def configure(self, settings: GameSettings) -> bool:
        target_state = CaptureState(
            mode=settings.capture_mode,
            camera_index=settings.camera_index,
            video_path=settings.video_path,
        )
        if self._capture is not None and self._capture.isOpened() and self.state == target_state:
            return True

        self.close()
        self.state = target_state

        if self.state.mode == CAPTURE_VIDEO and self.state.video_path:
            self._capture = cv.VideoCapture(self.state.video_path)
            if self._capture.isOpened():
                self._start_reader()
                return True

        self.state.mode = CAPTURE_CAMERA
        self._capture = cv.VideoCapture(self.state.camera_index)
        self._tune_camera_capture()
        if self._capture.isOpened():
            self._start_reader()
            return True

        # Last fallback to index 0.
        self.state.camera_index = 0
        self._capture = cv.VideoCapture(0)
        self._tune_camera_capture()
        if self._capture.isOpened():
            self._start_reader()
            return True
        return False

    def read(self) -> tuple[bool, cv.typing.MatLike | None, int]:
        with self._frame_lock:
            frame = self._latest_frame
            seq = self._latest_seq
        if frame is None:
            return False, None, seq
        return True, frame, seq

    def _reader_loop(self) -> None:
        while not self._reader_stop.is_set():
            cap = self._capture
            if cap is None or not cap.isOpened():
                break

            ok, frame = cap.read()
            if ok and frame is not None:
                with self._frame_lock:
                    self._latest_frame = frame
                    self._latest_seq += 1
                continue

            if self.state.mode == CAPTURE_VIDEO:
                cap.set(cv.CAP_PROP_POS_FRAMES, 0)
                continue

            time.sleep(0.004)

    def frame_size(self) -> tuple[int, int]:
        if self._capture is None or not self._capture.isOpened():
            return DEFAULT_WINDOW_SIZE
        width = int(self._capture.get(cv.CAP_PROP_FRAME_WIDTH))
        height = int(self._capture.get(cv.CAP_PROP_FRAME_HEIGHT))
        if width <= 0 or height <= 0:
            return DEFAULT_WINDOW_SIZE
        return width, height

    def close(self) -> None:
        self._reader_stop.set()
        if self._reader_thread is not None and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1.0)
        self._reader_thread = None

        if self._capture is not None:
            self._capture.release()
            self._capture = None

        with self._frame_lock:
            self._latest_frame = None
            self._latest_seq = 0
        self._reader_stop.clear()

    def _start_reader(self) -> None:
        with self._frame_lock:
            self._latest_frame = None
            self._latest_seq = 0
        self._reader_stop.clear()
        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._reader_thread.start()

    def _tune_camera_capture(self) -> None:
        if self._capture is None:
            return
        # Best-effort tuning. Backends may ignore some properties.
        self._capture.set(cv.CAP_PROP_BUFFERSIZE, 1)
        self._capture.set(cv.CAP_PROP_FPS, 60)
