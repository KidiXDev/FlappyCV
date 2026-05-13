from __future__ import annotations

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
    draw_gradient(surface, (14, 48, 94), (44, 131, 175))
    width, height = surface.get_size()

    bubble_colors = [(255, 255, 255, 24), (255, 247, 211, 20), (164, 235, 255, 18)]
    for index, color in enumerate(bubble_colors):
        layer = pygame.Surface((width, height), pygame.SRCALPHA)
        x = int((tick_seconds * (14 + index * 8) * (index + 1)) % (width + 240)) - 120
        y = int(height * (0.22 + index * 0.28))
        pygame.draw.circle(layer, color, (x, y), 92 + 28 * index)
        pygame.draw.circle(layer, color, (x + width // 2, y + 30), 96 + 24 * index)
        surface.blit(layer, (0, 0))


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, alpha: int = 170) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (7, 21, 42, alpha), panel.get_rect(), border_radius=16)
    pygame.draw.rect(panel, (129, 201, 255, 120), panel.get_rect(), 2, border_radius=16)
    surface.blit(panel, rect.topleft)


def bgr_to_pygame_surface(frame) -> pygame.Surface:
    frame = frame[:, :, ::-1]  # BGR -> RGB
    frame = frame.swapaxes(0, 1)
    return pygame.surfarray.make_surface(frame)

