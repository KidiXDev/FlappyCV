from __future__ import annotations

import pygame

from ..scene_base import Scene
from ..ui.controls import Button
from ..visuals import draw_menu_backdrop, draw_panel


class GameOverScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.score = 0
        self.new_high_score = False
        self.tick_seconds = 0.0

        width, height = self.app.window_size
        self.panel = pygame.Rect(0, 0, min(620, width - 80), min(420, height - 80))
        self.panel.center = (width // 2, height // 2)

        body_font = self.app.assets.fonts.body
        button_w = self.panel.width - 100
        self.replay_button = Button(
            pygame.Rect(self.panel.left + 50, self.panel.top + 250, button_w, 52),
            "Play Again",
            body_font,
            callback=self.app.start_game,
        )
        self.menu_button = Button(
            pygame.Rect(self.panel.left + 50, self.panel.top + 314, button_w, 52),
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

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_backdrop(surface, self.tick_seconds)
        draw_panel(surface, self.panel, alpha=188)

        fonts = self.app.assets.fonts
        title = fonts.heading.render("Game Over", True, (245, 251, 255))
        score = fonts.body.render(f"Score: {self.score}", True, (213, 235, 249))
        high = fonts.body.render(f"High Score: {self.app.high_score}", True, (255, 228, 115))

        surface.blit(title, title.get_rect(center=(self.panel.centerx, self.panel.top + 64)))
        surface.blit(score, score.get_rect(center=(self.panel.centerx, self.panel.top + 126)))
        surface.blit(high, high.get_rect(center=(self.panel.centerx, self.panel.top + 166)))

        if self.new_high_score:
            banner = fonts.small.render("New high score unlocked!", True, (255, 245, 186))
            surface.blit(banner, banner.get_rect(center=(self.panel.centerx, self.panel.top + 200)))

        self.replay_button.draw(surface)
        self.menu_button.draw(surface)
