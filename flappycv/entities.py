from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .config import PIPE_GAP, PIPE_MARGIN


@dataclass
class PipePair:
    top: pygame.Rect
    bottom: pygame.Rect
    x: float
    base_top_y: float
    wave_amp: float = 0.0
    wave_speed: float = 0.0
    wave_phase: float = 0.0
    gap: int = PIPE_GAP
    scored: bool = False


class PipeField:
    def __init__(self, template: pygame.Rect, window_size: tuple[int, int]):
        self.template = template
        self.window_width, self.window_height = window_size
        self.pipes: list[PipePair] = []

    def reset(self) -> None:
        self.pipes.clear()

    def spawn(self, gap: int = PIPE_GAP, wave_amp: float = 0.0, wave_speed: float = 0.0) -> None:
        pipe_height = self.template.height
        min_top = PIPE_MARGIN - pipe_height
        max_top = self.window_height - PIPE_MARGIN - gap - pipe_height
        if max_top < min_top:
            max_top = min_top
        top_y = random.randint(min_top, max_top)
        top = self.template.copy()
        top.x = self.window_width
        top.y = top_y

        bottom = self.template.copy()
        bottom.x = self.window_width
        bottom.y = top_y + pipe_height + gap
        self.pipes.append(
            PipePair(
                top=top,
                bottom=bottom,
                x=float(self.window_width),
                base_top_y=float(top_y),
                wave_amp=max(0.0, wave_amp),
                wave_speed=max(0.0, wave_speed),
                wave_phase=random.uniform(0.0, math.pi * 2.0),
                gap=gap,
            )
        )

    def update(self, speed: float, dt: float, elapsed: float) -> None:
        for pair in self.pipes:
            pair.x -= speed * dt
            draw_x = int(round(pair.x))
            pair.top.x = draw_x
            pair.bottom.x = draw_x
            if pair.wave_amp > 0.0 and pair.wave_speed > 0.0:
                offset = math.sin(elapsed * pair.wave_speed + pair.wave_phase) * pair.wave_amp
                top_y = int(round(pair.base_top_y + offset))
                pair.top.y = top_y
                pair.bottom.y = top_y + pair.top.height + pair.gap
        self.pipes = [pair for pair in self.pipes if pair.top.right > 0]

    def collides(self, rect: pygame.Rect) -> bool:
        for pair in self.pipes:
            if rect.colliderect(pair.top) or rect.colliderect(pair.bottom):
                return True
        return False

    def update_score(self, bird_x: int) -> int:
        gained = 0
        for pair in self.pipes:
            if not pair.scored and pair.top.right < bird_x:
                pair.scored = True
                gained += 1
        return gained
