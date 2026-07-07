from __future__ import annotations

import math
import threading

import pygame

from ..scene_base import Scene
from ..visuals import draw_menu_backdrop, draw_panel, lerp_color


class LoadingScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.task = None
        self.target_scene = "main_menu"
        self.message = "Loading..."
        self.return_scene = "main_menu"
        self._thread: threading.Thread | None = None
        self._done = False
        self._success = False
        self._error: Exception | None = None
        self._tick_seconds = 0.0
        self._panel = pygame.Rect(0, 0, min(560, self.app.window_size[0] - 80), 220)
        self._panel.center = (self.app.window_size[0] // 2, self.app.window_size[1] // 2)

    def on_enter(self, **kwargs) -> None:
        self.task = kwargs.get("task")
        self.target_scene = kwargs.get("target_scene", "main_menu")
        self.return_scene = kwargs.get("return_scene", "main_menu")
        self.message = kwargs.get("message", "Loading...")
        self._done = False
        self._success = False
        self._error = None
        self._tick_seconds = 0.0

        if callable(self.task):
            self._thread = threading.Thread(target=self._run_task, daemon=True)
            self._thread.start()
        else:
            self._done = True
            self._success = True

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYUP and event.key == pygame.K_ESCAPE:
            if not self._done:
                return
            self.app.change_scene(self.return_scene)

    def update(self, dt: float) -> None:
        self._tick_seconds += dt
        if not self._done:
            return
        if self._success:
            self.app.change_scene(self.target_scene)
        else:
            self.app.change_scene(self.return_scene)

    def draw(self, surface: pygame.Surface) -> None:
        draw_menu_backdrop(surface, self._tick_seconds)
        draw_panel(surface, self._panel, alpha=190)

        fonts = self.app.assets.fonts
        title = fonts.heading.render("Preparing Game", True, (255, 255, 255))
        
        pulse = (math.sin(self._tick_seconds * 4.0) + 1) / 2
        loading_color = lerp_color((180, 220, 255), (255, 255, 255), pulse)
        
        dots = "." * (1 + int(self._tick_seconds * 3.0) % 3)
        loading_text = fonts.body.render(f"{self.message}{dots}", True, loading_color)
        hint = fonts.small.render("Please wait", True, (160, 200, 240))

        surface.blit(title, title.get_rect(center=(self._panel.centerx, self._panel.top + 56)))
        surface.blit(loading_text, loading_text.get_rect(center=(self._panel.centerx, self._panel.top + 124)))
        surface.blit(hint, hint.get_rect(center=(self._panel.centerx, self._panel.top + 168)))

    def _run_task(self) -> None:
        try:
            result = self.task()
            self._success = bool(result) if result is not None else True
        except Exception as error:
            self._error = error
            self._success = False
        finally:
            self._done = True

