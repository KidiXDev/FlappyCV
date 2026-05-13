from __future__ import annotations

import random
from dataclasses import dataclass

import pygame

from .config import PIPE_GAP, PIPE_MARGIN


@dataclass
class PipePair:
    top: pygame.Rect
    bottom: pygame.Rect
    x: float
    scored: bool = False


class PipeField:
    def __init__(self, template: pygame.Rect, window_size: tuple[int, int]):
        self.template = template
        self.window_width, self.window_height = window_size
        self.pipes: list[PipePair] = []

    def reset(self) -> None:
        self.pipes.clear()

    def spawn(self) -> None:
        pipe_height = self.template.height
        min_top = PIPE_MARGIN - pipe_height
        max_top = self.window_height - PIPE_MARGIN - PIPE_GAP - pipe_height
        if max_top < min_top:
            max_top = min_top
        top = self.template.copy()
        top.x = self.window_width
        top.y = random.randint(min_top, max_top)

        bottom = self.template.copy()
        bottom.x = self.window_width
        bottom.y = top.y + pipe_height + PIPE_GAP
        self.pipes.append(PipePair(top=top, bottom=bottom, x=float(self.window_width)))

    def update(self, speed: float, dt: float) -> None:
        for pair in self.pipes:
            pair.x -= speed * dt
            draw_x = int(round(pair.x))
            pair.top.x = draw_x
            pair.bottom.x = draw_x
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
