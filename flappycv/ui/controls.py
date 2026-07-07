import pygame
from typing import Callable, Any
from ..visuals import lerp_color

class Button:
    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        font: pygame.font.Font,
        callback: Callable[[], None],
    ) -> None:
        self.base_rect = pygame.Rect(rect)
        self.rect = pygame.Rect(rect)
        self.label = label
        self.font = font
        self.callback = callback
        self.hover_time = 0.0
        self.hovered = False
        self.pressed = False
        self.scale = 1.0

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

    def update(self, dt: float) -> None:
        target_scale = 1.05 if self.hovered else 1.0
        if self.pressed: target_scale = 0.95
        self.scale += (target_scale - self.scale) * dt * 15
        
        target_hover = 1.0 if self.hovered else 0.0
        self.hover_time += (target_hover - self.hover_time) * dt * 10
        
        new_w = int(self.base_rect.width * self.scale)
        new_h = int(self.base_rect.height * self.scale)
        self.rect = pygame.Rect(0, 0, new_w, new_h)
        self.rect.center = self.base_rect.center

    def draw(self, surface: pygame.Surface) -> None:
        # Dynamic colors
        base_color = (30, 80, 150)
        hover_color = (50, 130, 210)
        curr_color = lerp_color(base_color, hover_color, self.hover_time)
        
        if self.pressed:
            curr_color = (20, 50, 100)

        pygame.draw.rect(surface, curr_color, self.rect, border_radius=10)
        
        # Simple border
        border_color = (100, 160, 220) if self.hovered else (60, 100, 150)
        pygame.draw.rect(surface, border_color, self.rect, 1, border_radius=10)
        
        # Text
        text_color = (255, 255, 255)
        text = self.font.render(self.label, True, text_color)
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
        self.hovered = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
            if self.dragging:
                self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.dragging = True
                self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False

    def _set_from_x(self, x: int) -> None:
        rel = (x - self.rect.left) / max(1, self.rect.width)
        self.value = max(0.0, min(1.0, rel))
        self.callback(self.value)

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        # Track
        track_h = 6
        track_rect = pygame.Rect(self.rect.left, self.rect.centery - track_h // 2, self.rect.width, track_h)
        pygame.draw.rect(surface, (20, 40, 70), track_rect, border_radius=3)
        
        # Filled part
        filled_w = int(track_rect.width * self.value)
        if filled_w > 0:
            filled_rect = pygame.Rect(track_rect.left, track_rect.top, filled_w, track_h)
            pygame.draw.rect(surface, (80, 180, 255), filled_rect, border_radius=3)
            
        # Handle
        handle_x = self.rect.left + int(self.rect.width * self.value)
        handle_radius = 12 if (self.dragging or self.hovered) else 10
        pygame.draw.circle(surface, (255, 255, 255), (handle_x, self.rect.centery), handle_radius)
        pygame.draw.circle(surface, (50, 150, 255), (handle_x, self.rect.centery), handle_radius, 1)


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
        self.anim_t = 1.0 if value else 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.rect.collidepoint(event.pos):
            self.value = not self.value
            self.callback(self.value)

    def update(self, dt: float) -> None:
        target = 1.0 if self.value else 0.0
        self.anim_t += (target - self.anim_t) * dt * 12

    def draw(self, surface: pygame.Surface) -> None:
        bg_color = lerp_color((60, 70, 90), (40, 180, 100), self.anim_t)
        pygame.draw.rect(surface, bg_color, self.rect, border_radius=self.rect.height // 2)
        
        # Border
        pygame.draw.rect(surface, (150, 200, 255, 100), self.rect, 1, border_radius=self.rect.height // 2)
        
        knob_radius = self.rect.height // 2 - 4
        start_x = self.rect.left + knob_radius + 4
        end_x = self.rect.right - knob_radius - 4
        knob_x = int(start_x + (end_x - start_x) * self.anim_t)
        
        # Knob shadow/glow
        pygame.draw.circle(surface, (255, 255, 255), (knob_x, self.rect.centery), knob_radius)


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
        self.btn_size = rect.height
        self.left_rect = pygame.Rect(rect.left, rect.top, self.btn_size, self.btn_size)
        self.right_rect = pygame.Rect(rect.right - self.btn_size, rect.top, self.btn_size, self.btn_size)
        self.center_rect = pygame.Rect(self.left_rect.right + 4, rect.top, rect.width - self.btn_size * 2 - 8, self.btn_size)
        self.hover_l = False
        self.hover_r = False

    def set_items(self, items: list[str], selected_index: int = 0) -> None:
        self.items = items if items else ["N/A"]
        self.selected_index = max(0, min(selected_index, len(self.items) - 1))
        self.callback(self.selected_index)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.hover_l = self.left_rect.collidepoint(event.pos)
            self.hover_r = self.right_rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.left_rect.collidepoint(event.pos):
                self.selected_index = (self.selected_index - 1) % len(self.items)
                self.callback(self.selected_index)
            elif self.right_rect.collidepoint(event.pos):
                self.selected_index = (self.selected_index + 1) % len(self.items)
                self.callback(self.selected_index)

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        # Buttons
        for rect, symbol, hovered in [(self.left_rect, "<", self.hover_l), (self.right_rect, ">", self.hover_r)]:
            color = (50, 100, 180) if hovered else (30, 60, 110)
            pygame.draw.rect(surface, color, rect, border_radius=8)
            pygame.draw.rect(surface, (100, 200, 255), rect, 1, border_radius=8)
            txt = font.render(symbol, True, (255, 255, 255))
            surface.blit(txt, txt.get_rect(center=rect.center))
            
        # Background
        pygame.draw.rect(surface, (10, 30, 50), self.center_rect, border_radius=8)
        pygame.draw.rect(surface, (60, 120, 180), self.center_rect, 1, border_radius=8)
        
        # Text
        item_txt = self.items[self.selected_index]
        txt = font.render(item_txt, True, (220, 240, 255))
        surface.blit(txt, txt.get_rect(center=self.center_rect.center))

