from __future__ import annotations

import math
import pygame

from ..scene_base import Scene
from ..ui.controls import Button
from ..visuals import draw_menu_backdrop, draw_panel, lerp_color


class GameOverScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.score = 0
        self.new_high_score = False
        self.tick_seconds = 0.0

        width, height = self.app.window_size
        self.panel = pygame.Rect(0, 0, min(620, width - 80), min(480, height - 80))
        self.panel.center = (width // 2, height // 2)

        body_font = self.app.assets.fonts.body
        button_w = self.panel.width - 120
        self.replay_button = Button(
            pygame.Rect(self.panel.left + 60, self.panel.top + 290, button_w, 52),
            "Play Again",
            body_font,
            callback=self.app.start_game,
        )
        self.menu_button = Button(
            pygame.Rect(self.panel.left + 60, self.panel.top + 354, button_w, 52),
            "Main Menu",
            body_font,
            callback=lambda: self.app.change_scene("main_menu"),
        )

    def on_enter(self, **kwargs) -> None:
        self.score = int(kwargs.get("score", 0))
        self.new_high_score = bool(kwargs.get("new_high_score", False))
        self.tick_seconds = 0.0
        self.app.audio.stop_bgm()
        self.app.audio.play_sfx("game_over")

    def handle_event(self, event: pygame.event.Event) -> None:
        self.replay_button.handle_event(event)
        self.menu_button.handle_event(event)

    def update(self, dt: float) -> None:
        self.tick_seconds += dt
        self.replay_button.update(dt)
        self.menu_button.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_backdrop(surface, self.tick_seconds)
        draw_panel(surface, self.panel, alpha=200)

        fonts = self.app.assets.fonts
        
        # Animated Game Over Title
        title_y_offset = math.sin(self.tick_seconds * 3.0) * 5
        title = fonts.heading.render("Game Over", True, (255, 255, 255))
        title_rect = title.get_rect(center=(self.panel.centerx, self.panel.top + 72 + title_y_offset))
        surface.blit(title, title_rect)

        score_text = fonts.body.render(f"Score: {self.score}", True, (220, 240, 255))
        surface.blit(score_text, score_text.get_rect(center=(self.panel.centerx, self.panel.top + 172)))

        high_text = fonts.body.render(f"Best Score: {self.app.high_score}", True, (255, 230, 150))
        surface.blit(high_text, high_text.get_rect(center=(self.panel.centerx, self.panel.top + 224)))

        if self.new_high_score:
            pulse = (math.sin(self.tick_seconds * 8.0) + 1) / 2
            banner_color = lerp_color((255, 240, 150), (255, 255, 255), pulse)
            banner = fonts.small.render("New High Score!", True, banner_color)
            surface.blit(banner, banner.get_rect(center=(self.panel.centerx, self.panel.top + 204)))

        self.replay_button.draw(surface)
        self.menu_button.draw(surface)
