from __future__ import annotations

import math
import random

import cv2 as cv
import pygame

from ..config import (
    BASE_PIPE_SPAWN_SECONDS,
    BASE_PIPE_SPEED,
    MIN_PIPE_SPAWN_SECONDS,
    PIPE_GAP,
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
        self.ground_image = self.app.assets.sprites.ground
        self.ground_width = self.ground_image.get_width()
        self.ground_height = self.ground_image.get_height()
        self.play_area_bottom = self.window_height - self.ground_height

        self.pipe_image_top = pygame.transform.flip(self.pipe_image, False, True)
        self.pipe_field = PipeField(self.pipe_image.get_rect(), (self.window_width, self.play_area_bottom))
        self.bird_rect = self.bird_image.get_rect()
        self.bird_center_y = float(self.bird_rect.centery)
        self.smoothed_marker_y: float | None = None

        self.last_frame_surface: pygame.Surface | None = None
        self.last_frame_seq = -1
        self.last_landmarks = None

        self.frame_buffer = pygame.Surface(self.app.window_size).convert()
        self.camera_overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
        self.camera_overlay.fill((11, 23, 47, 88))
        self.pause_overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
        self.pause_overlay.fill((6, 14, 27, 120))

        self.score = 0
        self.elapsed_seconds = 0.0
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
        self.ground_scroll_x = 0.0
        self.ground_scroll_speed = 210.0
        self.wind_timer = 0.0
        self.wind_direction = 0.0
        self.wind_strength = 0.0
        self.wind_duration = 0.0
        self.wind_cooldown = 2.5
        self.last_marker_y: float | None = None
        self.marker_velocity = 0.0
        self.filtered_target_center_y: float | None = None
        self.jitter_deadzone_px = 4.0
        self.velocity_noise_cutoff = 0.55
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

        self.elapsed_seconds += dt
        self._update_capture_and_bird(dt)
        self._update_wind(dt)

        spawn_interval = self._current_spawn_interval()
        self.spawn_timer += dt
        while self.spawn_timer >= spawn_interval:
            self.spawn_timer -= spawn_interval
            self._spawn_pipe_variant()

        speed = self._current_pipe_speed()
        self.pipe_field.update(speed, dt, self.elapsed_seconds)
        self.ground_scroll_speed = max(140.0, speed * 0.72)
        self._update_ground_scroll(dt)
        self._apply_manual_fallback_input(dt)

        gained = self.pipe_field.update_score(self.bird_rect.centerx)
        if gained:
            self.score += gained
            self.app.audio.play_sfx("coin")

        if self._bird_outside_bounds() or self.pipe_field.collides(self.bird_rect):
            self._start_death_sequence()

    def draw(self, surface: pygame.Surface) -> None:
        frame_surface = self.frame_buffer

        if self.last_frame_surface is not None:
            if self.last_frame_surface.get_size() == self.app.window_size:
                frame_surface.blit(self.last_frame_surface, (0, 0))
            else:
                camera_surface = pygame.transform.scale(self.last_frame_surface, self.app.window_size)
                frame_surface.blit(camera_surface, (0, 0))
            frame_surface.blit(self.camera_overlay, (0, 0))
        else:
            draw_gradient(frame_surface, (12, 56, 96), (50, 132, 177))

        for pair in self.pipe_field.pipes:
            frame_surface.blit(self.pipe_image_top, pair.top)
            frame_surface.blit(self.pipe_image, pair.bottom)
        frame_surface.blit(self.bird_image, self.bird_rect)
        self._draw_ground(frame_surface)

        self._draw_hud(frame_surface)

        if self.paused:
            self._draw_paused_overlay(frame_surface)
        elif self.no_face_seconds >= 1.0 and not self.is_dying:
            fonts = self.app.assets.fonts
            text = fonts.small.render("Face not detected - adjust camera position.", True, (251, 236, 168))
            frame_surface.blit(
                text,
                text.get_rect(center=(self.window_width // 2, self.play_area_bottom - 24)),
            )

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
        speed_text = fonts.body.render(f"Speed: {int(self._current_pipe_speed())}", True, (207, 231, 248))
        high = fonts.small.render(f"High Score: {self.app.high_score}", True, (255, 225, 108))

        top = panel.top + 12
        surface.blit(score, (panel.left + 16, top))
        surface.blit(speed_text, (panel.left + 16, top + score.get_height() + 6))
        surface.blit(high, (panel.left + 16, panel.bottom - high.get_height() - 10))
        if self.wind_direction != 0.0 and self.wind_duration > 0.0:
            label = "Wind >>" if self.wind_direction > 0 else "<< Wind"
            gust = fonts.small.render(label, True, (255, 213, 130))
            surface.blit(gust, (panel.left + 16, panel.bottom + 8))

    def _draw_paused_overlay(self, surface: pygame.Surface) -> None:
        surface.blit(self.pause_overlay, (0, 0))
        panel = pygame.Rect(0, 0, 360, 160)
        panel.center = (self.window_width // 2, self.window_height // 2)
        draw_panel(surface, panel, alpha=210)
        fonts = self.app.assets.fonts
        title = fonts.heading.render("Paused", True, (242, 251, 255))
        desc = fonts.small.render("Press P to resume or ESC for menu", True, (212, 234, 249))
        surface.blit(title, title.get_rect(center=(panel.centerx, panel.centery - 24)))
        surface.blit(desc, desc.get_rect(center=(panel.centerx, panel.centery + 24)))

    def _update_capture_and_bird(self, dt: float) -> None:
        ok, frame, frame_seq = self.app.capture_source.read()
        if not ok or frame is None:
            self.no_face_seconds += dt
            return

        is_new_frame = frame_seq != self.last_frame_seq
        if is_new_frame:
            self.last_frame_seq = frame_seq

            marker, landmarks = self.app.face_tracker.nose_y(frame)
            if marker is not None:
                if self.last_marker_y is not None:
                    self.marker_velocity = (marker - self.last_marker_y) / max(1e-3, dt)
                self.last_marker_y = marker
                if self.smoothed_marker_y is None:
                    self.smoothed_marker_y = marker
                else:
                    marker_blend = min(1.0, dt * 18.0)
                    self.smoothed_marker_y += (marker - self.smoothed_marker_y) * marker_blend
            self.last_landmarks = landmarks

            display_frame = frame.copy() if self.app.settings.show_landmarks and self.last_landmarks is not None else frame
            if self.app.settings.show_landmarks and self.last_landmarks is not None:
                self.app.face_tracker.draw_landmarks(display_frame, self.last_landmarks)

            display_frame = cv.flip(display_frame, 1)
            self.last_frame_surface = bgr_to_pygame_surface(display_frame)

        if self.smoothed_marker_y is None:
            self.no_face_seconds += dt
            return

        self.no_face_seconds = 0.0
        predicted_marker_y = self.smoothed_marker_y + self.marker_velocity * 0.055
        predicted_marker_y = max(0.0, min(1.0, predicted_marker_y))
        target_center_y = (predicted_marker_y - 0.5) * 1.5 * self.play_area_bottom + self.play_area_bottom / 2.0
        if self.wind_direction != 0.0 and self.wind_duration > 0.0:
            target_center_y += self.wind_direction * self.wind_strength * dt

        if self.filtered_target_center_y is None:
            self.filtered_target_center_y = target_center_y
        else:
            target_delta = target_center_y - self.filtered_target_center_y
            if abs(target_delta) > self.jitter_deadzone_px:
                target_filter_blend = min(1.0, dt * 22.0)
                self.filtered_target_center_y += target_delta * target_filter_blend
            target_center_y = self.filtered_target_center_y

        movement_delta = target_center_y - self.bird_center_y
        if abs(movement_delta) < self.jitter_deadzone_px and abs(self.marker_velocity) < self.velocity_noise_cutoff:
            movement_delta = 0.0

        blend = min(1.0, dt * 24.0)
        self.bird_center_y += movement_delta * blend
        self._sync_bird_rect_from_float()

    def _apply_manual_fallback_input(self, dt: float) -> None:
        direction = 0
        if self.manual_move_up:
            direction -= 1
        if self.manual_move_down:
            direction += 1
        if direction == 0:
            return
        self.bird_center_y += direction * 420.0 * dt
        self._sync_bird_rect_from_float()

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
            self.bird_center_y += self.death_velocity * dt
            self._sync_bird_rect_from_float(clamp_to_playfield=False)
            if self.bird_rect.bottom >= self.play_area_bottom:
                self.bird_rect.bottom = self.play_area_bottom
                self.bird_center_y = float(self.bird_rect.centery)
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

    def _update_wind(self, dt: float) -> None:
        if self.wind_duration > 0.0:
            self.wind_duration -= dt
            if self.wind_duration <= 0.0:
                self.wind_duration = 0.0
                self.wind_direction = 0.0
                self.wind_strength = 0.0
                self.wind_cooldown = self.rng.uniform(3.0, 6.0)
            return

        self.wind_timer += dt
        if self.wind_timer >= self.wind_cooldown and self.score >= 4:
            self.wind_timer = 0.0
            self.wind_direction = self.rng.choice((-1.0, 1.0))
            self.wind_strength = self.rng.uniform(150.0, 230.0)
            self.wind_duration = self.rng.uniform(1.1, 1.7)

    def _current_difficulty(self) -> float:
        score_factor = min(1.0, self.score / 25.0)
        time_factor = min(1.0, self.elapsed_seconds / 80.0)
        return min(1.0, score_factor * 0.72 + time_factor * 0.48)

    def _current_spawn_interval(self) -> float:
        difficulty = self._current_difficulty()
        return max(MIN_PIPE_SPAWN_SECONDS, BASE_PIPE_SPAWN_SECONDS - difficulty * 0.78)

    def _current_pipe_speed(self) -> float:
        difficulty = self._current_difficulty()
        return BASE_PIPE_SPEED + difficulty * 185.0

    def _current_pipe_gap(self) -> int:
        difficulty = self._current_difficulty()
        dynamic_gap = int(round(PIPE_GAP - difficulty * 54.0))
        return max(178, dynamic_gap)

    def _spawn_pipe_variant(self) -> None:
        gap = self._current_pipe_gap()
        difficulty = self._current_difficulty()
        wave_chance = 0.15 + difficulty * 0.30
        if self.score >= 6 and self.rng.random() < wave_chance:
            wave_amp = self.rng.uniform(12.0, 34.0 + difficulty * 26.0)
            wave_speed = self.rng.uniform(1.4, 2.6)
            self.pipe_field.spawn(gap=gap, wave_amp=wave_amp, wave_speed=wave_speed)
        else:
            self.pipe_field.spawn(gap=gap)

    def _bird_outside_bounds(self) -> bool:
        return self.bird_rect.top <= 0 or self.bird_rect.bottom >= self.play_area_bottom

    def _update_ground_scroll(self, dt: float) -> None:
        self.ground_scroll_x += self.ground_scroll_speed * dt
        loop_width = float(self.ground_width)
        if self.ground_scroll_x >= loop_width:
            self.ground_scroll_x %= loop_width

    def _draw_ground(self, surface: pygame.Surface) -> None:
        start_x = -int(self.ground_scroll_x)
        y = self.play_area_bottom
        x = start_x
        while x < self.window_width:
            surface.blit(self.ground_image, (x, y))
            x += self.ground_width

    def _sync_bird_rect_from_float(self, clamp_to_playfield: bool = True) -> None:
        half_h = self.bird_rect.height / 2.0
        min_center = half_h
        max_center = self.play_area_bottom - half_h if clamp_to_playfield else self.window_height - half_h
        if max_center < min_center:
            max_center = min_center
        self.bird_center_y = max(min_center, min(max_center, self.bird_center_y))
        self.bird_rect.centery = int(round(self.bird_center_y))

    def _reset_round(self) -> None:
        self.score = 0
        self.elapsed_seconds = 0.0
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
        self.ground_scroll_x = 0.0
        self.wind_timer = 0.0
        self.wind_direction = 0.0
        self.wind_strength = 0.0
        self.wind_duration = 0.0
        self.wind_cooldown = self.rng.uniform(2.5, 4.2)
        self.smoothed_marker_y = None
        self.last_marker_y = None
        self.marker_velocity = 0.0
        self.filtered_target_center_y = None
        self.last_frame_seq = -1
        self.last_landmarks = None
        self.last_frame_surface = None
        self.pipe_field.reset()
        self.bird_rect = self.bird_image.get_rect()
        self.bird_rect.center = (self.window_width // 6, self.window_height // 2)
        self.bird_center_y = float(self.bird_rect.centery)
