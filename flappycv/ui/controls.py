from __future__ import annotations

from typing import Callable

import pygame


class Button:
    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        font: pygame.font.Font,
        callback: Callable[[], None],
    ) -> None:
        self.rect = rect
        self.label = label
        self.font = font
        self.callback = callback
        self.hovered = False
        self.pressed = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.pressed and self.rect.collidepoint(event.pos):
                self.callback()
            self.pressed = False

    def draw(self, surface: pygame.Surface) -> None:
        fill = (30, 87, 141)
        if self.hovered:
            fill = (48, 119, 186)
        if self.pressed:
            fill = (23, 66, 109)
        pygame.draw.rect(surface, fill, self.rect, border_radius=10)
        pygame.draw.rect(surface, (183, 234, 255), self.rect, 2, border_radius=10)
        text = self.font.render(self.label, True, (245, 252, 255))
        text_rect = text.get_rect(center=self.rect.center)
        surface.blit(text, text_rect)


class Slider:
    def __init__(
        self,
        rect: pygame.Rect,
        value: float,
        callback: Callable[[float], None],
    ) -> None:
        self.rect = rect
        self.value = max(0.0, min(1.0, value))
        self.callback = callback
        self.dragging = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.dragging = True
                self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self._set_from_x(event.pos[0])
            self.dragging = False

    def _set_from_x(self, x: int) -> None:
        rel = (x - self.rect.left) / max(1, self.rect.width)
        self.value = max(0.0, min(1.0, rel))
        self.callback(self.value)

    def draw(self, surface: pygame.Surface) -> None:
        track_rect = pygame.Rect(self.rect.left, self.rect.centery - 4, self.rect.width, 8)
        pygame.draw.rect(surface, (34, 52, 77), track_rect, border_radius=4)
        filled = pygame.Rect(track_rect.left, track_rect.top, int(track_rect.width * self.value), track_rect.height)
        pygame.draw.rect(surface, (100, 199, 255), filled, border_radius=4)
        handle_x = self.rect.left + int(self.rect.width * self.value)
        pygame.draw.circle(surface, (228, 250, 255), (handle_x, self.rect.centery), 10)
        pygame.draw.circle(surface, (24, 67, 116), (handle_x, self.rect.centery), 10, 2)


class Toggle:
    def __init__(
        self,
        rect: pygame.Rect,
        value: bool,
        callback: Callable[[bool], None],
    ) -> None:
        self.rect = rect
        self.value = value
        self.callback = callback

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.rect.collidepoint(event.pos):
            self.value = not self.value
            self.callback(self.value)

    def draw(self, surface: pygame.Surface) -> None:
        fill = (90, 181, 107) if self.value else (124, 126, 141)
        pygame.draw.rect(surface, fill, self.rect, border_radius=self.rect.height // 2)
        knob_radius = self.rect.height // 2 - 3
        knob_x = self.rect.right - knob_radius - 3 if self.value else self.rect.left + knob_radius + 3
        pygame.draw.circle(surface, (244, 247, 255), (knob_x, self.rect.centery), knob_radius)


class Selector:
    def __init__(
        self,
        rect: pygame.Rect,
        items: list[str],
        selected_index: int,
        callback: Callable[[int], None],
    ) -> None:
        self.rect = rect
        self.items = items if items else ["N/A"]
        self.selected_index = max(0, min(selected_index, len(self.items) - 1))
        self.callback = callback
        self.left_rect = pygame.Rect(rect.left, rect.top, rect.height, rect.height)
        self.right_rect = pygame.Rect(rect.right - rect.height, rect.top, rect.height, rect.height)
        self.center_rect = pygame.Rect(
            self.left_rect.right + 6,
            rect.top,
            rect.width - self.left_rect.width - self.right_rect.width - 12,
            rect.height,
        )

    @property
    def selected_item(self) -> str:
        return self.items[self.selected_index]

    def set_items(self, items: list[str], selected_index: int = 0) -> None:
        self.items = items if items else ["N/A"]
        self.selected_index = max(0, min(selected_index, len(self.items) - 1))
        self.callback(self.selected_index)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.MOUSEBUTTONUP or event.button != 1:
            return
        if self.left_rect.collidepoint(event.pos):
            self.selected_index = (self.selected_index - 1) % len(self.items)
            self.callback(self.selected_index)
        elif self.right_rect.collidepoint(event.pos):
            self.selected_index = (self.selected_index + 1) % len(self.items)
            self.callback(self.selected_index)

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        for rect, symbol in ((self.left_rect, "<"), (self.right_rect, ">")):
            pygame.draw.rect(surface, (38, 85, 131), rect, border_radius=8)
            pygame.draw.rect(surface, (183, 234, 255), rect, 2, border_radius=8)
            text = font.render(symbol, True, (245, 252, 255))
            surface.blit(text, text.get_rect(center=rect.center))

        pygame.draw.rect(surface, (18, 36, 63), self.center_rect, border_radius=8)
        pygame.draw.rect(surface, (104, 180, 232), self.center_rect, 2, border_radius=8)
        clipped = self.items[self.selected_index]
        text = font.render(clipped, True, (233, 246, 255))
        surface.blit(text, text.get_rect(center=self.center_rect.center))

