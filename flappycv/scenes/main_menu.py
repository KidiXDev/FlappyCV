from __future__ import annotations

import math
import pygame

from ..scene_base import Scene
from ..ui.controls import Button
from ..visuals import draw_menu_backdrop, draw_panel


class MainMenuScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.panel_rect = pygame.Rect(0, 0, 0, 0)
        self.footer_y = 0
        self.title_y = 0
        self.subtitle_y = 0
        self.highscore_y = 0
        self.buttons: list[Button] = []
        self._build_layout()
        self.tick_seconds = 0.0

    def handle_event(self, event: pygame.event.Event) -> None:
        for button in self.buttons:
            button.handle_event(event)

    def on_enter(self, **kwargs) -> None:
        self.app.audio.play_bgm()
        self.tick_seconds = 0.0

    def update(self, dt: float) -> None:
        self.tick_seconds += dt
        for button in self.buttons:
            button.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_backdrop(surface, self.tick_seconds)
        draw_panel(surface, self.panel_rect, alpha=190)

        title_font = self.app.assets.fonts.title
        heading_font = self.app.assets.fonts.heading
        body_font = self.app.assets.fonts.body
        small_font = self.app.assets.fonts.small

        # Animated Title
        title_y_offset = math.sin(self.tick_seconds * 2.5) * 8
        title_text = "Flappy Bird CV"
        title = title_font.render(title_text, True, (255, 255, 255))
        
        title_rect = title.get_rect(center=(self.panel_rect.centerx, self.title_y + title_y_offset))
        surface.blit(title, title_rect)
        
        subtitle = body_font.render("Face Controlled Edition", True, (160, 220, 255))
        surface.blit(subtitle, subtitle.get_rect(center=(self.panel_rect.centerx, self.subtitle_y + title_y_offset * 0.5)))

        highscore = heading_font.render(f"High Score: {self.app.high_score}", True, (255, 220, 80))
        surface.blit(highscore, highscore.get_rect(center=(self.panel_rect.centerx, self.highscore_y)))

        for button in self.buttons:
            button.draw(surface)

        footer = small_font.render("Move your head to control the bird", True, (180, 210, 240))
        surface.blit(footer, footer.get_rect(center=(self.panel_rect.centerx, self.footer_y)))

    def _build_layout(self) -> None:
        width, height = self.app.window_size
        panel_width = min(720, width - 56)
        panel_height = min(520, height - 52)
        self.panel_rect = pygame.Rect(0, 0, panel_width, panel_height)
        self.panel_rect.center = (width // 2, height // 2)

        self.title_y = self.panel_rect.top + 60
        self.subtitle_y = self.panel_rect.top + 110
        self.highscore_y = self.panel_rect.top + 154
        self.footer_y = self.panel_rect.bottom - 60

        button_area_top = self.panel_rect.top + int(panel_height * 0.46)
        button_area_bottom = self.panel_rect.bottom - int(panel_height * 0.13)
        button_area_height = max(180, button_area_bottom - button_area_top)

        button_gap = max(10, int(button_area_height * 0.07))
        button_height = (button_area_height - button_gap * 2) // 3
        button_height = max(44, min(56, button_height))

        body_font = self.app.assets.fonts.body
        button_width = self.panel_rect.width - 160
        button_x = self.panel_rect.left + 80

        first_y = button_area_top + max(0, (button_area_height - (button_height * 3 + button_gap * 2)) // 2)
        self.buttons = [
            Button(
                pygame.Rect(button_x, first_y + (button_height + button_gap) * 0, button_width, button_height),
                "Play",
                body_font,
                callback=self.app.start_game,
            ),
            Button(
                pygame.Rect(button_x, first_y + (button_height + button_gap) * 1, button_width, button_height),
                "Options",
                body_font,
                callback=lambda: self.app.change_scene("options", return_scene="main_menu"),
            ),
            Button(
                pygame.Rect(button_x, first_y + (button_height + button_gap) * 2, button_width, button_height),
                "Quit",
                body_font,
                callback=self.app.request_quit,
            ),
        ]
