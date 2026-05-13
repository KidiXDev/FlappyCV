from __future__ import annotations

import random

import cv2 as cv
import pygame

from ..config import (
    BASE_PIPE_SPAWN_SECONDS,
    BASE_PIPE_SPEED,
    MIN_PIPE_SPAWN_SECONDS,
    PIPE_SPAWN_REDUCTION_PER_STAGE,
    PIPE_SPEED_PER_STAGE,
    STAGE_ADVANCE_SECONDS,
)
from ..entities import PipeField
from ..scene_base import Scene
from ..visuals import bgr_to_pygame_surface, draw_gradient, draw_panel


class GameplayScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.window_width, self.window_height = self.app.window_size
        self.bird_image = self.app.assets.sprites.bird
        self.pipe_image = self.app.assets.sprites.pipe
        self.pipe_image_top = pygame.transform.flip(self.pipe_image, False, True)
        self.pipe_field = PipeField(self.pipe_image.get_rect(), self.app.window_size)
        self.bird_rect = self.bird_image.get_rect()
        self.last_frame_surface: pygame.Surface | None = None
        self.score = 0
        self.stage = 1
        self.stage_timer = 0.0
        self.spawn_timer = 0.0
        self.paused = False
        self.no_face_seconds = 0.0
        self.manual_move_up = False
        self.manual_move_down = False
        self.is_dying = False
        self.death_timer = 0.0
        self.death_velocity = 0.0
        self.death_finished = False
        self.death_sfx_channel: pygame.mixer.Channel | None = None
        self.death_total_seconds = 0.95
        self.death_shake_seconds = 0.34
        self.death_freeze_seconds = 0.08
        self.rng = random.Random()
        self._reset_round()

    def on_enter(self, **kwargs) -> None:
        self._reset_round()
        self.app.audio.play_bgm()
        self.app.ensure_capture_ready()

    def on_exit(self) -> None:
        self.app.capture_source.close()

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.is_dying:
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.manual_move_up = True
            elif event.key == pygame.K_DOWN:
                self.manual_move_down = True
        elif event.type == pygame.KEYUP:
            if event.key == pygame.K_ESCAPE:
                self.app.change_scene("main_menu")
                return
            if event.key == pygame.K_p:
                self.paused = not self.paused
            if event.key == pygame.K_UP:
                self.manual_move_up = False
            elif event.key == pygame.K_DOWN:
                self.manual_move_down = False

    def update(self, dt: float) -> None:
        if self.is_dying:
            self._update_death_animation(dt)
            return

        if self.paused:
            return

        self._update_capture_and_bird(dt)
        self._update_difficulty(dt)

        spawn_interval = max(
            MIN_PIPE_SPAWN_SECONDS,
            BASE_PIPE_SPAWN_SECONDS - (self.stage - 1) * PIPE_SPAWN_REDUCTION_PER_STAGE,
        )
        self.spawn_timer += dt
        while self.spawn_timer >= spawn_interval:
            self.spawn_timer -= spawn_interval
            self.pipe_field.spawn()

        speed = BASE_PIPE_SPEED + (self.stage - 1) * PIPE_SPEED_PER_STAGE
        self.pipe_field.update(speed, dt)
        self._apply_manual_fallback_input(dt)

        gained = self.pipe_field.update_score(self.bird_rect.centerx)
        if gained:
            self.score += gained
            self.app.audio.play_sfx("coin")

        if self._bird_outside_bounds() or self.pipe_field.collides(self.bird_rect):
            self._start_death_sequence()

    def draw(self, surface: pygame.Surface) -> None:
        frame_surface = pygame.Surface(self.app.window_size)

        if self.last_frame_surface is not None:
            camera_surface = pygame.transform.smoothscale(self.last_frame_surface, self.app.window_size)
            frame_surface.blit(camera_surface, (0, 0))
            overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
            overlay.fill((11, 23, 47, 88))
            frame_surface.blit(overlay, (0, 0))
        else:
            draw_gradient(frame_surface, (12, 56, 96), (50, 132, 177))

        for pair in self.pipe_field.pipes:
            frame_surface.blit(self.pipe_image_top, pair.top)
            frame_surface.blit(self.pipe_image, pair.bottom)
        frame_surface.blit(self.bird_image, self.bird_rect)

        self._draw_hud(frame_surface)

        if self.paused:
            self._draw_paused_overlay(frame_surface)
        elif self.no_face_seconds >= 1.0 and not self.is_dying:
            fonts = self.app.assets.fonts
            text = fonts.small.render("Face not detected - adjust camera position.", True, (251, 236, 168))
            frame_surface.blit(text, text.get_rect(center=(self.window_width // 2, self.window_height - 48)))

        if self.is_dying:
            sx, sy = self._death_shake_offset()
            surface.fill((0, 0, 0))
            surface.blit(frame_surface, (sx, sy))
        else:
            surface.blit(frame_surface, (0, 0))

    def _draw_hud(self, surface: pygame.Surface) -> None:
        panel_width = max(240, min(340, int(self.window_width * 0.29)))
        panel_height = max(112, min(152, int(self.window_height * 0.20)))
        panel = pygame.Rect(20, 20, panel_width, panel_height)
        draw_panel(surface, panel, alpha=168)

        fonts = self.app.assets.fonts
        score = fonts.heading.render(f"Score: {self.score}", True, (240, 251, 255))
        stage = fonts.body.render(f"Stage: {self.stage}", True, (207, 231, 248))
        high = fonts.small.render(f"High Score: {self.app.high_score}", True, (255, 225, 108))

        top = panel.top + 12
        surface.blit(score, (panel.left + 16, top))
        surface.blit(stage, (panel.left + 16, top + score.get_height() + 6))
        surface.blit(high, (panel.left + 16, panel.bottom - high.get_height() - 10))

    def _draw_paused_overlay(self, surface: pygame.Surface) -> None:
        overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
        overlay.fill((6, 14, 27, 120))
        surface.blit(overlay, (0, 0))
        panel = pygame.Rect(0, 0, 360, 160)
        panel.center = (self.window_width // 2, self.window_height // 2)
        draw_panel(surface, panel, alpha=210)
        fonts = self.app.assets.fonts
        title = fonts.heading.render("Paused", True, (242, 251, 255))
        desc = fonts.small.render("Press P to resume or ESC for menu", True, (212, 234, 249))
        surface.blit(title, title.get_rect(center=(panel.centerx, panel.centery - 24)))
        surface.blit(desc, desc.get_rect(center=(panel.centerx, panel.centery + 24)))

    def _update_capture_and_bird(self, dt: float) -> None:
        ok, frame = self.app.capture_source.read()
        if not ok or frame is None:
            self.no_face_seconds += dt
            return

        marker, landmarks = self.app.face_tracker.nose_y(frame)
        if self.app.settings.show_landmarks and landmarks is not None:
            self.app.face_tracker.draw_landmarks(frame, landmarks)

        frame = cv.flip(frame, 1)
        self.last_frame_surface = bgr_to_pygame_surface(frame)

        if marker is None:
            self.no_face_seconds += dt
            return

        self.no_face_seconds = 0.0
        target_center_y = int((marker - 0.5) * 1.55 * self.window_height + self.window_height / 2)
        blend = min(1.0, dt * 15.0)
        self.bird_rect.centery += int((target_center_y - self.bird_rect.centery) * blend)
        self.bird_rect.top = max(0, self.bird_rect.top)
        self.bird_rect.bottom = min(self.window_height, self.bird_rect.bottom)

    def _apply_manual_fallback_input(self, dt: float) -> None:
        direction = 0
        if self.manual_move_up:
            direction -= 1
        if self.manual_move_down:
            direction += 1
        if direction == 0:
            return
        self.bird_rect.centery += int(direction * 420 * dt)
        self.bird_rect.top = max(0, self.bird_rect.top)
        self.bird_rect.bottom = min(self.window_height, self.bird_rect.bottom)

    def _start_death_sequence(self) -> None:
        if self.is_dying:
            return
        self.is_dying = True
        self.death_timer = 0.0
        self.death_velocity = -180.0
        self.death_finished = False
        self.paused = False
        self.manual_move_up = False
        self.manual_move_down = False
        self.app.audio.stop_bgm()
        self.death_sfx_channel = self.app.audio.play_sfx("death")

    def _update_death_animation(self, dt: float) -> None:
        self.death_timer += dt

        if self.death_timer > self.death_freeze_seconds:
            self.death_velocity += 1400.0 * dt
            self.bird_rect.centery += int(self.death_velocity * dt)
            if self.bird_rect.bottom >= self.window_height:
                self.bird_rect.bottom = self.window_height
                self.death_velocity = 0.0

        if self.death_finished:
            return

        if self.death_sfx_channel is not None:
            sfx_finished = not self.death_sfx_channel.get_busy()
            ready_to_transition = self.death_timer >= self.death_freeze_seconds and sfx_finished
        else:
            # Fallback when mixer is unavailable or death sfx file is missing.
            ready_to_transition = self.death_timer >= self.death_total_seconds

        if ready_to_transition:
            self.death_finished = True
            self.app.finish_game(self.score)

    def _death_shake_offset(self) -> tuple[int, int]:
        if self.death_timer >= self.death_shake_seconds:
            return 0, 0
        remaining = 1.0 - (self.death_timer / self.death_shake_seconds)
        amplitude = max(1, int(12 * remaining))
        return self.rng.randint(-amplitude, amplitude), self.rng.randint(-amplitude, amplitude)

    def _update_difficulty(self, dt: float) -> None:
        self.stage_timer += dt
        while self.stage_timer >= STAGE_ADVANCE_SECONDS:
            self.stage_timer -= STAGE_ADVANCE_SECONDS
            self.stage += 1

    def _bird_outside_bounds(self) -> bool:
        return self.bird_rect.top <= 0 or self.bird_rect.bottom >= self.window_height

    def _reset_round(self) -> None:
        self.score = 0
        self.stage = 1
        self.stage_timer = 0.0
        self.spawn_timer = 0.0
        self.paused = False
        self.no_face_seconds = 0.0
        self.manual_move_up = False
        self.manual_move_down = False
        self.is_dying = False
        self.death_timer = 0.0
        self.death_velocity = 0.0
        self.death_finished = False
        self.death_sfx_channel = None
        self.last_frame_surface = None
        self.pipe_field.reset()
        self.bird_rect = self.bird_image.get_rect()
        self.bird_rect.center = (self.window_width // 6, self.window_height // 2)
