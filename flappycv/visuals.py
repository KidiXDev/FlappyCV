from __future__ import annotations

import math

import pygame


def lerp_color(c1: tuple, c2: tuple, t: float) -> tuple:
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def draw_gradient(surface: pygame.Surface, top_color: tuple[int, int, int], bottom_color: tuple[int, int, int]) -> None:
    width, height = surface.get_size()
    for y in range(height):
        t = y / max(1, height - 1)
        color = (
            int(top_color[0] + (bottom_color[0] - top_color[0]) * t),
            int(top_color[1] + (bottom_color[1] - top_color[1]) * t),
            int(top_color[2] + (bottom_color[2] - top_color[2]) * t),
        )
        pygame.draw.line(surface, color, (0, y), (width, y))


def draw_menu_backdrop(surface: pygame.Surface, tick_seconds: float) -> None:
    # Rich deep blue gradient
    draw_gradient(surface, (10, 25, 50), (25, 75, 120))
    width, height = surface.get_size()

    layer = pygame.Surface((width, height), pygame.SRCALPHA)
    
    # Animated floating particles/orbs
    orb_specs = (
        (0.2, 0.3, 80, (100, 200, 255, 15), 0.5),
        (0.7, 0.2, 100, (150, 230, 255, 10), 0.4),
        (0.5, 0.8, 60, (200, 240, 255, 12), 0.6),
        (0.8, 0.7, 120, (80, 180, 255, 8), 0.3),
        (0.1, 0.9, 50, (255, 255, 255, 5), 0.7),
    )
    for px, py, radius, color, speed in orb_specs:
        x = int(px * width + math.sin(tick_seconds * speed) * 50)
        y = int(py * height + math.cos(tick_seconds * (speed * 0.8)) * 30)
        pygame.draw.circle(layer, color, (x, y), radius)

    surface.blit(layer, (0, 0))


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, alpha: int = 190) -> None:
    # Panel background (clean glass look)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (10, 30, 55, alpha), panel.get_rect(), border_radius=16)
    
    # Simple thin border instead of heavy glow
    pygame.draw.rect(panel, (80, 140, 200, 150), panel.get_rect(), 1, border_radius=16)
    
    surface.blit(panel, rect.topleft)


def bgr_to_pygame_surface(frame) -> pygame.Surface:
    frame = frame[:, :, ::-1]  # BGR -> RGB
    frame = frame.swapaxes(0, 1)
    return pygame.surfarray.make_surface(frame)
