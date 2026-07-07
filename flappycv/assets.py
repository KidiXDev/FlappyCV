from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pygame

from .config import SPRITES_DIR


@dataclass
class FontPack:
    title: pygame.font.Font
    heading: pygame.font.Font
    body: pygame.font.Font
    small: pygame.font.Font


@dataclass
class SpritePack:
    bird: pygame.Surface
    pipe: pygame.Surface
    ground: pygame.Surface
    character: pygame.Surface
    bullet_frames: tuple[pygame.Surface, ...]


class AssetBank:
    def __init__(self, window_size: tuple[int, int], sprite_dir: Path = SPRITES_DIR):
        self.window_size = window_size
        self.sprite_dir = sprite_dir
        self.fonts = self._build_fonts()
        self.sprites = self._load_sprites()

    def _build_fonts(self) -> FontPack:
        scale = min(self.window_size[0] / 1280.0, self.window_size[1] / 720.0)
        scale = max(0.72, min(1.28, scale))

        def sized(base: int, minimum: int, maximum: int) -> int:
            return max(minimum, min(maximum, int(round(base * scale))))

        title = pygame.font.SysFont("cambria", sized(64, 42, 88), bold=True)
        heading = pygame.font.SysFont("cambria", sized(40, 28, 54), bold=True)
        body = pygame.font.SysFont("verdana", sized(27, 20, 34), bold=False)
        small = pygame.font.SysFont("verdana", sized(19, 15, 24), bold=False)
        return FontPack(title=title, heading=heading, body=body, small=small)

    def _load_sprites(self) -> SpritePack:
        bird = self._load_image(self.sprite_dir / "bird_sprite.png")
        pipe = self._load_image(self.sprite_dir / "pipe_sprite_single.png")
        ground = self._load_image(self.sprite_dir / "ground.png")
        character = self._load_image(self.sprite_dir / "character.png")
        bullet_frames = self._load_bullet_frames(self.sprite_dir / "bullet")

        if bird is None:
            bird = self._build_placeholder_bird()
        if pipe is None:
            pipe = self._build_placeholder_pipe()
        if ground is None:
            ground = self._build_placeholder_ground()
        if character is None:
            character = self._build_placeholder_character()
        if not bullet_frames:
            bullet_frames = (self._build_placeholder_bullet(),)

        target_bird_h = max(26, min(44, int(self.window_size[1] * 0.056)))
        bird_ratio = target_bird_h / max(1, bird.get_height())
        target_bird_w = max(32, int(bird.get_width() * bird_ratio))
        bird = pygame.transform.smoothscale(bird, (target_bird_w, target_bird_h))

        target_pipe_w = max(44, min(72, int(self.window_size[0] * 0.062)))
        pipe_ratio = target_pipe_w / max(1, pipe.get_width())
        target_pipe_h = max(int(self.window_size[1] * 0.58), int(pipe.get_height() * pipe_ratio))
        pipe = pygame.transform.smoothscale(pipe, (target_pipe_w, target_pipe_h))

        target_ground_h = max(40, min(76, int(self.window_size[1] * 0.09)))
        ground_ratio = target_ground_h / max(1, ground.get_height())
        target_ground_w = max(120, int(ground.get_width() * ground_ratio))
        ground = pygame.transform.scale(ground, (target_ground_w, target_ground_h))

        target_character_h = max(72, min(132, int(self.window_size[1] * 0.17)))
        character_ratio = target_character_h / max(1, character.get_height())
        target_character_w = max(56, int(character.get_width() * character_ratio))
        character = pygame.transform.smoothscale(character, (target_character_w, target_character_h))

        target_bullet_h = max(14, min(24, int(self.window_size[1] * 0.03)))
        scaled_bullets: list[pygame.Surface] = []
        for frame in bullet_frames:
            frame_ratio = target_bullet_h / max(1, frame.get_height())
            frame_w = max(10, int(frame.get_width() * frame_ratio))
            scaled = pygame.transform.smoothscale(frame, (frame_w, target_bullet_h))
            scaled_bullets.append(scaled.convert_alpha())

        return SpritePack(
            bird=bird.convert_alpha(),
            pipe=pipe.convert_alpha(),
            ground=ground.convert_alpha(),
            character=character.convert_alpha(),
            bullet_frames=tuple(scaled_bullets),
        )

    @staticmethod
    def _load_image(path: Path) -> pygame.Surface | None:
        if not path.exists():
            return None
        try:
            return pygame.image.load(str(path))
        except pygame.error:
            return None

    def _load_bullet_frames(self, bullet_dir: Path) -> tuple[pygame.Surface, ...]:
        if not bullet_dir.exists() or not bullet_dir.is_dir():
            return ()
        paths = sorted((p for p in bullet_dir.iterdir() if p.is_file()), key=self._bullet_sort_key)
        loaded: list[pygame.Surface] = []
        for path in paths:
            frame = self._load_image(path)
            if frame is not None:
                loaded.append(frame)
        return tuple(loaded)

    @staticmethod
    def _bullet_sort_key(path: Path) -> tuple[int, str]:
        numbers = re.findall(r"\d+", path.stem)
        idx = int(numbers[-1]) if numbers else 10**9
        return idx, path.stem

    @staticmethod
    def _build_placeholder_bird() -> pygame.Surface:
        surface = pygame.Surface((92, 68), pygame.SRCALPHA)
        pygame.draw.ellipse(surface, (255, 223, 77), (8, 14, 68, 42))
        pygame.draw.circle(surface, (255, 255, 255), (56, 30), 10)
        pygame.draw.circle(surface, (18, 18, 18), (58, 30), 4)
        pygame.draw.polygon(surface, (255, 126, 40), [(72, 35), (90, 30), (72, 25)])
        pygame.draw.polygon(surface, (255, 191, 35), [(28, 35), (49, 27), (49, 43)])
        return surface

    def _build_placeholder_pipe(self) -> pygame.Surface:
        width = max(90, self.window_size[0] // 20)
        height = max(460, self.window_size[1] // 2)
        surface = pygame.Surface((width, height), pygame.SRCALPHA)
        body_rect = pygame.Rect(10, 0, width - 20, height)
        pygame.draw.rect(surface, (53, 179, 76), body_rect)
        pygame.draw.rect(surface, (36, 126, 56), body_rect, 6)
        cap_rect = pygame.Rect(0, 0, width, 32)
        pygame.draw.rect(surface, (67, 204, 88), cap_rect, border_radius=6)
        pygame.draw.rect(surface, (36, 126, 56), cap_rect, 4, border_radius=6)
        return surface

    def _build_placeholder_ground(self) -> pygame.Surface:
        tile_w = 196
        tile_h = max(40, min(76, int(self.window_size[1] * 0.09)))
        surface = pygame.Surface((tile_w, tile_h), pygame.SRCALPHA)
        pygame.draw.rect(surface, (188, 152, 82), (0, 0, tile_w, tile_h))
        pygame.draw.rect(surface, (142, 112, 58), (0, tile_h - 12, tile_w, 12))
        for x in range(0, tile_w, 24):
            pygame.draw.line(surface, (129, 96, 46), (x, 0), (x + 18, tile_h - 12), 2)
        pygame.draw.line(surface, (232, 201, 128), (0, 4), (tile_w, 4), 2)
        return surface

    @staticmethod
    def _build_placeholder_character() -> pygame.Surface:
        surface = pygame.Surface((128, 128), pygame.SRCALPHA)
        pygame.draw.circle(surface, (248, 196, 225), (64, 58), 42)
        pygame.draw.circle(surface, (255, 255, 255), (49, 52), 8)
        pygame.draw.circle(surface, (255, 255, 255), (79, 52), 8)
        pygame.draw.circle(surface, (28, 26, 42), (49, 53), 3)
        pygame.draw.circle(surface, (28, 26, 42), (79, 53), 3)
        pygame.draw.rect(surface, (205, 72, 116), pygame.Rect(38, 80, 52, 18), border_radius=8)
        return surface

    @staticmethod
    def _build_placeholder_bullet() -> pygame.Surface:
        surface = pygame.Surface((30, 42), pygame.SRCALPHA)
        pygame.draw.ellipse(surface, (255, 126, 162), (5, 8, 20, 28))
        pygame.draw.polygon(surface, (255, 215, 232), [(15, 2), (9, 14), (21, 14)])
        pygame.draw.ellipse(surface, (255, 255, 255, 140), (12, 12, 7, 12))
        return surface
