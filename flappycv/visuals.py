from __future__ import annotations

import math

import pygame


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
    draw_gradient(surface, (12, 42, 86), (38, 118, 168))
    width, height = surface.get_size()

    layer = pygame.Surface((width, height), pygame.SRCALPHA)
    layer.fill((0, 0, 0, 0))

    # Subtle distant orbs with low alpha; avoid large foreground blobs.
    orb_specs = (
        (0.18, 0.22, 54, (186, 236, 255, 14), 10.0),
        (0.55, 0.30, 44, (255, 241, 198, 12), 13.5),
        (0.82, 0.18, 62, (152, 220, 255, 10), 8.6),
        (0.34, 0.64, 48, (188, 238, 255, 11), 11.2),
        (0.74, 0.70, 56, (148, 214, 255, 10), 9.4),
    )
    for px, py, radius, color, speed in orb_specs:
        x = int(px * width + math.sin(tick_seconds * speed) * 20.0)
        y = int(py * height + math.cos(tick_seconds * (speed * 0.72)) * 12.0)
        pygame.draw.circle(layer, color, (x, y), radius)

    surface.blit(layer, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, alpha: int = 170) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (7, 21, 42, alpha), panel.get_rect(), border_radius=16)
    pygame.draw.rect(panel, (129, 201, 255, 120), panel.get_rect(), 2, border_radius=16)
    surface.blit(panel, rect.topleft)


def bgr_to_pygame_surface(frame) -> pygame.Surface:
    frame = frame[:, :, ::-1]  # BGR -> RGB
    frame = frame.swapaxes(0, 1)
    return pygame.surfarray.make_surface(frame)
