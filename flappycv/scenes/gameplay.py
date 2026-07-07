from __future__ import annotations

import math
import random

import cv2 as cv
import pygame

from ..bullethell import BulletHellSystem
from ..config import (
    BASE_PIPE_SPAWN_SECONDS,
    BASE_PIPE_SPEED,
    DIFFICULTY_EASY,
    DIFFICULTY_HARD,
    DIFFICULTY_LUNATIC,
    MIN_PIPE_SPAWN_SECONDS,
    PIPE_GAP,
)
from ..entities import PipeField
from ..particles import ParticleSystem
from ..scene_base import Scene
from ..visuals import bgr_to_pygame_surface, draw_gradient, draw_panel


class GameplayScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.window_width, self.window_height = self.app.window_size
        self.bird_base_image = self.app.assets.sprites.bird
        self.bird_image = self.bird_base_image
        self.bird_draw_rect = self.bird_base_image.get_rect()
        self.bird_angle = 0.0
        self.bird_wobble_phase = 0.0
        self.bird_vertical_speed = 0.0
        self.pipe_image = self.app.assets.sprites.pipe
        self.ground_image = self.app.assets.sprites.ground
        self.ground_width = self.ground_image.get_width()
        self.ground_height = self.ground_image.get_height()
        self.play_area_bottom = self.window_height - self.ground_height

        self.pipe_image_top = pygame.transform.flip(self.pipe_image, False, True)
        self.pipe_field = PipeField(self.pipe_image.get_rect(), (self.window_width, self.play_area_bottom))
        self.bird_rect = self.bird_base_image.get_rect()
        self.bird_base_center_x = float(self.window_width // 6)
        self.bird_center_x = float(self.bird_rect.centerx)
        self.bird_horizontal_velocity = 0.0
        self.bird_center_y = float(self.bird_rect.centery)
        self.smoothed_marker_y: float | None = None

        self.last_frame_surface: pygame.Surface | None = None
        self.last_frame_seq = -1
        self.last_landmarks = None

        self.frame_buffer = pygame.Surface(self.app.window_size).convert()
        self.camera_overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
        self.camera_overlay.fill((11, 23, 47, 92))
        self.pause_overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
        self.pause_overlay.fill((6, 14, 27, 120))
        self.light_overlay = pygame.Surface(self.app.window_size, pygame.SRCALPHA)
        self.vignette_overlay = self._build_vignette_overlay()

        self.game_particles = ParticleSystem(self.app.window_size, max_particles=1400)
        self.ambient_particles = ParticleSystem(self.app.window_size, max_particles=260, seed=9142)
        self.trail_emit_timer = 0.0
        self.wind_emit_timer = 0.0
        self.ambient_emit_timer = 0.0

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
        self.wind_total_duration = 0.0
        self.wind_elapsed = 0.0
        self.wind_force = 0.0
        self.wind_intensity = 0.0
        self.wind_cooldown = 2.5
        self.last_marker_y: float | None = None
        self.marker_velocity = 0.0
        self.bird_follow_velocity = 0.0
        self.filtered_target_center_y: float | None = None
        self.marker_prediction_seconds = 0.035
        self.rng = random.Random()
        self.bullet_hell = BulletHellSystem(
            self.app.window_size,
            self.play_area_bottom,
            self.app.assets.sprites.character,
            self.app.assets.sprites.bullet_frames,
            rng=self.rng,
            max_bullets=236,
        )
        self.boss_music_switched = False
        self.boss_pipe_spawn_pause = 0.0
        self.boss_battle_cleared = False
        self.boss_max_lives = 5
        self.boss_lives = self.boss_max_lives
        self.boss_respawn_invuln_seconds = 3.0
        self.boss_respawn_timer = 0.0
        self.boss_respawn_blink_seconds = 0.12
        self.boss_hitbox_scale = 0.56
        self._reset_round()

    def on_enter(self, **kwargs) -> None:
        self._reset_round()
        self.app.audio.play_bgm("default", fade_ms=260)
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
            elif event.key == pygame.K_s and self.app.settings.debug_mode:
                self._handle_debug_shortcut()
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
            self._update_particles(dt, can_emit=False)
            return

        if self.paused:
            self._update_particles(dt, can_emit=False)
            return

        self.elapsed_seconds += dt
        if self.boss_respawn_timer > 0.0:
            self.boss_respawn_timer = max(0.0, self.boss_respawn_timer - dt)
        old_center = self.bird_center_y
        if self.boss_pipe_spawn_pause > 0.0:
            self.boss_pipe_spawn_pause = max(0.0, self.boss_pipe_spawn_pause - dt)

        self._update_wind(dt)
        self._update_capture_and_bird(dt)
        self._update_horizontal_wind(dt)

        spawn_interval = self._current_spawn_interval()
        self.spawn_timer += dt
        if self.boss_pipe_spawn_pause <= 0.0:
            while self.spawn_timer >= spawn_interval:
                self.spawn_timer -= spawn_interval
                self._spawn_pipe_variant()
        else:
            # Prevent burst-spawn when pause ends.
            self.spawn_timer = min(self.spawn_timer, spawn_interval * 0.5)

        speed = self._current_pipe_speed()
        self.pipe_field.update(speed, dt, self.elapsed_seconds)
        self.ground_scroll_speed = max(140.0, speed * 0.72)
        self._update_ground_scroll(dt)
        self._apply_manual_fallback_input(dt)

        self.bird_vertical_speed = (self.bird_center_y - old_center) / max(1e-3, dt)
        self._update_bird_visuals(dt)
        self._update_particles(dt, can_emit=True)

        gained = self.pipe_field.update_score(self.bird_rect.centerx)
        if gained:
            self.score += gained
            self.app.audio.play_sfx("coin")
            self._emit_score_spark(gained)
            if self.bullet_hell.is_active:
                self.bullet_hell.apply_pipe_damage(gained, self.bird_rect.center)

        if self.bullet_hell.is_defeated and not self.boss_battle_cleared:
            self._handle_boss_defeated()

        if (
            not self.app.settings.disable_boss_battle
            and self.score >= self.bullet_hell.trigger_score
            and not self.bullet_hell.is_active
            and not self.boss_battle_cleared
            and not self.bullet_hell.is_defeated
        ):
            self._trigger_boss_battle()
        self.bullet_hell.update(dt, self.bird_rect, self.score, self.app.settings.difficulty)
        if self.bullet_hell.is_defeated and not self.boss_battle_cleared:
            self._handle_boss_defeated()

        if not self.app.cheat_noclip and self._bird_hit_hazard():
            if self._boss_battle_active():
                self._handle_boss_hit()
            else:
                self._start_death_sequence()

    def draw(self, surface: pygame.Surface) -> None:
        frame_surface = self.frame_buffer
        frame_surface.fill((0, 0, 0))

        if self.last_frame_surface is not None:
            if self.last_frame_surface.get_size() == self.app.window_size:
                frame_surface.blit(self.last_frame_surface, (0, 0))
            else:
                camera_surface = pygame.transform.scale(self.last_frame_surface, self.app.window_size)
                frame_surface.blit(camera_surface, (0, 0))
            frame_surface.blit(self.camera_overlay, (0, 0))
        else:
            draw_gradient(frame_surface, (10, 48, 92), (44, 122, 176))

        self._draw_atmosphere(frame_surface)
        self._draw_pipe_layer(frame_surface)
        self.bullet_hell.draw(frame_surface)
        self._draw_bird(frame_surface)
        self._draw_ground(frame_surface)

        self.ambient_particles.draw(frame_surface, additive=True)
        self.game_particles.draw(frame_surface, additive=True)
        self._draw_lighting(frame_surface)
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

        frame_surface.blit(self.vignette_overlay, (0, 0))

        if self.is_dying:
            sx, sy = self._death_shake_offset()
            surface.fill((0, 0, 0))
            surface.blit(frame_surface, (sx, sy))
        else:
            surface.blit(frame_surface, (0, 0))

    def _draw_hud(self, surface: pygame.Surface) -> None:
        px, py = 20, 20
        panel_width = 200
        panel_height = 120
        panel = pygame.Rect(20, 20, panel_width, panel_height)
        
        draw_panel(surface, panel, alpha=160)

        fonts = self.app.assets.fonts
        score_txt = fonts.heading.render(f"{self.score}", True, (255, 255, 255))
        label_txt = fonts.small.render("SCORE", True, (160, 210, 255))
        high_label = fonts.small.render(f"BEST: {self.app.high_score}", True, (255, 220, 100))
        
        # Fixed vertical spacing to prevent overlap
        surface.blit(label_txt, (panel.left + px, panel.top + py))
        surface.blit(score_txt, (panel.left + px, panel.top + py + 20))
        surface.blit(high_label, (panel.left + px, panel.bottom - py - high_label.get_height()))

        if self.wind_direction != 0.0 and self.wind_duration > 0.0:
            # Wind indicator
            indicator_rect = pygame.Rect(panel.left, panel.bottom + 10, panel_width, 30)
            draw_panel(surface, indicator_rect, alpha=140)
            
            label = "WIND >>" if self.wind_direction > 0 else "<< WIND"
            gust = fonts.small.render(f"{label} {int(self.wind_intensity * 100)}%", True, (255, 200, 100))
            surface.blit(gust, gust.get_rect(center=indicator_rect.center))

        if self.bullet_hell.is_active:
            indicator_y = panel.bottom + (46 if self.wind_duration > 0.0 and self.wind_direction != 0.0 else 10)
            indicator_rect = pygame.Rect(panel.left, indicator_y, panel_width, 30)
            draw_panel(surface, indicator_rect, alpha=152)
            if self.bullet_hell.is_firing:
                label = f"SPELL: {self.bullet_hell.pattern_label}"
                color = (255, 175, 220)
            else:
                label = "BOSS APPROACHING"
                color = (255, 214, 164)
            phase = fonts.small.render(label, True, color)
            surface.blit(phase, phase.get_rect(center=indicator_rect.center))

            health_rect = pygame.Rect(panel.left, indicator_rect.bottom + 8, panel_width, 16)
            draw_panel(surface, health_rect, alpha=148)
            inner = health_rect.inflate(-8, -8)
            if inner.width > 0 and inner.height > 0:
                fill_width = int(round(inner.width * self.bullet_hell.health_ratio))
                if fill_width > 0:
                    fill = pygame.Rect(inner.left, inner.top, fill_width, inner.height)
                    pygame.draw.rect(surface, (255, 108, 128), fill, border_radius=4)
                pygame.draw.rect(surface, (255, 215, 224), inner, 1, border_radius=4)
            hp_text = fonts.small.render(
                f"BOSS HP {int(round(self.bullet_hell.health))}/{int(round(self.bullet_hell.max_health))}  P{self.bullet_hell.phase}",
                True,
                (255, 236, 242),
            )
            hp_pos = (health_rect.left, health_rect.bottom + 2)
            surface.blit(hp_text, hp_pos)
            life_color = (255, 226, 236) if self.boss_lives > 1 else (255, 170, 170)
            lives = fonts.small.render(f"LIFE {self.boss_lives}/{self.boss_max_lives}", True, life_color)
            surface.blit(lives, (health_rect.left, health_rect.bottom + 20))
            if self._boss_respawn_invulnerable():
                invuln = fonts.small.render(f"RESPAWN {self.boss_respawn_timer:.1f}s", True, (206, 243, 255))
                surface.blit(invuln, (health_rect.left + 88, health_rect.bottom + 20))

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
        # Step 1: Read the camera or video frame.
        ok, frame, frame_seq = self.app.capture_source.read()
        if not ok or frame is None:
            self.no_face_seconds += dt
            # Decelerate follow velocity if video source fails or webcam isn't sending frames.
            self.bird_follow_velocity *= max(0.0, 1.0 - dt * 10.0)
            return

        is_new_frame = frame_seq != self.last_frame_seq
        if is_new_frame:
            self.last_frame_seq = frame_seq

            # Step 2: Track face nose landmark Y position (normalized 0.0 to 1.0).
            marker, landmarks = self.app.face_tracker.nose_y(frame)
            if marker is not None:
                # Calculate instant velocity of nose movement to use for prediction.
                if self.last_marker_y is not None:
                    instant_velocity = (marker - self.last_marker_y) / max(1e-3, dt)
                    self.marker_velocity += (instant_velocity - self.marker_velocity) * min(1.0, dt * 12.0)
                self.last_marker_y = marker
                
                # Step 3: Adaptive low-latency smoothing.
                # It blends faster during fast movement to remain responsive,
                # and blends slower during calm/stable states to prevent jittering.
                if self.smoothed_marker_y is None:
                    self.smoothed_marker_y = marker
                else:
                    marker_delta = marker - self.smoothed_marker_y
                    marker_blend = min(1.0, dt * (20.0 + min(16.0, abs(marker_delta) * 90.0)))
                    self.smoothed_marker_y += (marker - self.smoothed_marker_y) * marker_blend
            self.last_landmarks = landmarks

            # Draw optional face mesh visual overlay onto camera frame.
            display_frame = frame.copy() if self.app.settings.show_landmarks and self.last_landmarks is not None else frame
            if self.app.settings.show_landmarks and self.last_landmarks is not None:
                self.app.face_tracker.draw_landmarks(display_frame, self.last_landmarks)

            # Flip camera frame horizontally to act like a mirror for natural player coordination.
            display_frame = cv.flip(display_frame, 1)
            self.last_frame_surface = bgr_to_pygame_surface(display_frame)

        if self.smoothed_marker_y is None:
            self.no_face_seconds += dt
            self.bird_follow_velocity *= max(0.0, 1.0 - dt * 10.0)
            return

        self.no_face_seconds = 0.0

        # Step 4: Latency Compensation (Predictive Tracking).
        # We project the position 35ms into the future based on velocity to counter webcam latency.
        predicted_marker_y = self.smoothed_marker_y + self.marker_velocity * self.marker_prediction_seconds
        predicted_marker_y = max(0.0, min(1.0, predicted_marker_y))
        
        # Step 5: Screen Coordinate Mapping.
        # Maps the normalized Y range (0.0 top, 1.0 bottom) to actual screen play area height.
        target_center_y = (predicted_marker_y - 0.5) * 1.5 * self.play_area_bottom + self.play_area_bottom / 2.0
        
        # Secondary low-pass filter on the mapped target coordinate.
        if self.filtered_target_center_y is None:
            self.filtered_target_center_y = target_center_y
        else:
            target_filter_blend = min(1.0, dt * 16.0)
            self.filtered_target_center_y += (target_center_y - self.filtered_target_center_y) * target_filter_blend
        target_center_y = self.filtered_target_center_y

        # Step 6: Critically-damped spring-mass-damper physics model.
        # Instead of snapping the bird instantly, we calculate an acceleration pulling the bird 
        # towards the target position. This acts as a physical filter for extremely smooth, organic flight.
        spring = 190.0
        damping = 28.0
        target_velocity = self.marker_velocity * self.play_area_bottom * 0.72
        position_error = target_center_y - self.bird_center_y
        accel = (
            position_error * spring
            + (target_velocity - self.bird_follow_velocity) * 9.0
            - self.bird_follow_velocity * damping
        )
        self.bird_follow_velocity += accel * dt
        self.bird_follow_velocity = max(-980.0, min(980.0, self.bird_follow_velocity))
        self.bird_center_y += self.bird_follow_velocity * dt
        self._sync_bird_rect_from_float()

    def _apply_manual_fallback_input(self, dt: float) -> None:
        direction = 0
        if self.manual_move_up:
            direction -= 1
        if self.manual_move_down:
            direction += 1
        if direction != 0:
            self.bird_follow_velocity += direction * 1200.0 * dt
            self.bird_follow_velocity = max(-980.0, min(980.0, self.bird_follow_velocity))
            self.bird_center_y += direction * 320.0 * dt
        else:
            self.bird_follow_velocity *= max(0.0, 1.0 - dt * 6.0)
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
        self.bird_follow_velocity = 0.0
        self.bird_horizontal_velocity = 0.0
        self.app.audio.stop_bgm(fade_ms=180)
        self.death_sfx_channel = self.app.audio.play_sfx("death")
        self.game_particles.emit(
            self.bird_rect.centerx,
            self.bird_rect.centery,
            28,
            speed_range=(70.0, 240.0),
            angle_range=(0.0, math.tau),
            life_range=(0.35, 0.7),
            radius_range=(1.8, 3.8),
            color=(255, 180, 68),
            alpha_range=(96.0, 170.0),
            gravity=420.0,
        )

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

        self.bird_vertical_speed = self.death_velocity
        self._update_bird_visuals(dt)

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
        if self.bullet_hell.is_active:
            self.wind_duration = 0.0
            self.wind_total_duration = 0.0
            self.wind_elapsed = 0.0
            self.wind_direction = 0.0
            self.wind_strength = 0.0
            self.wind_force = 0.0
            self.wind_intensity = 0.0
            self.wind_timer = 0.0
            return

        if self.wind_duration > 0.0:
            self.wind_duration = max(0.0, self.wind_duration - dt)
            self.wind_elapsed += dt
            progress = 0.0
            if self.wind_total_duration > 1e-3:
                progress = min(1.0, self.wind_elapsed / self.wind_total_duration)

            fade_in = min(1.0, progress / 0.22)
            fade_out = min(1.0, (1.0 - progress) / 0.34)
            envelope = max(0.0, min(fade_in, fade_out))
            envelope = envelope * envelope * (3.0 - 2.0 * envelope)
            self.wind_intensity = envelope
            self.wind_force = self.wind_direction * self.wind_strength * self.wind_intensity

            if self.wind_duration <= 0.0:
                self.wind_duration = 0.0
                self.wind_total_duration = 0.0
                self.wind_elapsed = 0.0
                self.wind_direction = 0.0
                self.wind_strength = 0.0
                self.wind_force = 0.0
                self.wind_intensity = 0.0
                self.wind_cooldown = self.rng.uniform(3.4, 5.8)
            return

        self.wind_timer += dt
        if self.wind_timer >= self.wind_cooldown and self.score >= 3:
            self.wind_timer = 0.0
            self.wind_direction = 1.0
            difficulty = self._current_difficulty()
            max_offset = self._wind_max_offset_limit()
            min_offset = max(46.0, max_offset * 0.62)
            self.wind_strength = self.rng.uniform(min_offset, max_offset)
            self.wind_total_duration = self.rng.uniform(2.6, 4.2) + difficulty * 0.8
            self.wind_duration = self.wind_total_duration
            self.wind_elapsed = 0.0
            self.wind_force = 0.0
            self.wind_intensity = 0.0

    def _update_horizontal_wind(self, dt: float) -> None:
        base_x = self.bird_base_center_x
        if self.wind_duration > 0.0 and self.wind_intensity > 0.0:
            if self.wind_direction > 0.0:
                # Right wind pushes bird right, capped by this gust's strength.
                target_x = base_x + self.wind_force
                spring = 42.0
                damping = 16.0
            else:
                # Left wind can only pull back to base lane, never past it.
                target_x = base_x
                pull_factor = 1.18 + self.wind_intensity * 0.72
                spring = 48.0 * pull_factor
                damping = 18.0 * pull_factor
        else:
            target_x = base_x
            spring = 34.0
            damping = 14.0

        accel = (target_x - self.bird_center_x) * spring - self.bird_horizontal_velocity * damping
        self.bird_horizontal_velocity += accel * dt
        self.bird_horizontal_velocity = max(-460.0, min(460.0, self.bird_horizontal_velocity))
        self.bird_center_x += self.bird_horizontal_velocity * dt
        self._sync_bird_rect_from_float()

    def _wind_max_offset_limit(self) -> float:
        center_right_room = max(40.0, (self.window_width * 0.5 - self.bird_base_center_x) * 0.78)
        hard_cap = self.window_width * 0.22
        return max(72.0, min(center_right_room, hard_cap))

    def _current_difficulty(self) -> float:
        score_factor = min(1.0, self.score / 25.0)
        time_factor = min(1.0, self.elapsed_seconds / 80.0)
        return min(1.0, score_factor * 0.72 + time_factor * 0.48)

    def _current_spawn_interval(self) -> float:
        difficulty = self._current_difficulty()
        interval = max(MIN_PIPE_SPAWN_SECONDS, BASE_PIPE_SPAWN_SECONDS - difficulty * 0.78)
        if self.bullet_hell.is_active:
            boss_profile = self._boss_difficulty_profile()
            interval += float(boss_profile["spawn_add"])
        return interval

    def _current_pipe_speed(self) -> float:
        difficulty = self._current_difficulty()
        speed = BASE_PIPE_SPEED + difficulty * 185.0
        if self.bullet_hell.is_active:
            boss_profile = self._boss_difficulty_profile()
            speed *= float(boss_profile["speed_scale"])
        return speed

    def _current_pipe_gap(self) -> int:
        difficulty = self._current_difficulty()
        dynamic_gap = int(round(PIPE_GAP - difficulty * 54.0))
        if self.bullet_hell.is_active:
            boss_profile = self._boss_difficulty_profile()
            dynamic_gap += int(boss_profile["gap_bonus"])
            return max(int(boss_profile["gap_min"]), dynamic_gap)
        return max(178, dynamic_gap)

    def _spawn_pipe_variant(self) -> None:
        gap = self._current_pipe_gap()
        difficulty = self._current_difficulty()
        wave_chance = 0.15 + difficulty * 0.30
        if self.bullet_hell.is_active:
            self.pipe_field.spawn(gap=gap)
        elif self.score >= 6 and self.rng.random() < wave_chance:
            wave_amp = self.rng.uniform(12.0, 34.0 + difficulty * 26.0)
            wave_speed = self.rng.uniform(1.4, 2.6)
            self.pipe_field.spawn(gap=gap, wave_amp=wave_amp, wave_speed=wave_speed)
        else:
            self.pipe_field.spawn(gap=gap)

        if self.pipe_field.pipes:
            pair = self.pipe_field.pipes[-1]
            gap_center_y = pair.bottom.top - gap / 2
            self.game_particles.emit(
                pair.top.left,
                gap_center_y,
                4,
                speed_range=(16.0, 58.0),
                angle_range=(math.pi * 0.7, math.pi * 1.3),
                life_range=(0.28, 0.5),
                radius_range=(0.9, 2.3),
                color=(114, 212, 255),
                alpha_range=(42.0, 88.0),
            )

    def _bird_outside_bounds(self, rect: pygame.Rect | None = None) -> bool:
        candidate = self.bird_rect if rect is None else rect
        return candidate.top <= 0 or candidate.bottom >= self.play_area_bottom

    def _bird_collision_rect(self) -> pygame.Rect:
        rect = self.bird_rect.copy()
        if not self._boss_battle_active():
            return rect
        width = max(8, int(round(rect.width * self.boss_hitbox_scale)))
        height = max(8, int(round(rect.height * self.boss_hitbox_scale)))
        hitbox = pygame.Rect(0, 0, width, height)
        hitbox.center = rect.center
        return hitbox

    def _boss_battle_active(self) -> bool:
        return self.bullet_hell.is_active and not self.bullet_hell.is_defeated

    def _boss_respawn_invulnerable(self) -> bool:
        return self._boss_battle_active() and self.boss_respawn_timer > 0.0

    def _bird_hit_hazard(self) -> bool:
        if self._boss_respawn_invulnerable():
            return False
        collision_rect = self._bird_collision_rect()
        return (
            self._bird_outside_bounds(collision_rect)
            or self._pipe_collides(collision_rect)
            or self.bullet_hell.collides(collision_rect)
        )

    def _pipe_collides(self, rect: pygame.Rect) -> bool:
        if not self._boss_battle_active():
            return self.pipe_field.collides(rect)
        for pair in self.pipe_field.pipes:
            if rect.colliderect(pair.top):
                return True
        return False

    def _handle_boss_hit(self) -> None:
        hit_center = self.bird_rect.center
        self.bullet_hell.trigger_player_shockwave(hit_center)
        self._emit_boss_life_break(hit_center)
        self.boss_lives = max(0, self.boss_lives - 1)
        self.bird_follow_velocity = 0.0
        self.bird_horizontal_velocity = 0.0
        self.bird_vertical_speed = 0.0
        self.marker_velocity = 0.0
        self.filtered_target_center_y = None
        if self.boss_lives <= 0:
            self._start_death_sequence()
            return
        self.boss_respawn_timer = self.boss_respawn_invuln_seconds
        self.bird_center_x = self.bird_base_center_x
        self.bird_center_y = float(self.play_area_bottom * 0.52)
        self._sync_bird_rect_from_float()
        self.app.audio.play_sfx("death")

    def _emit_boss_life_break(self, center: tuple[int, int]) -> None:
        self.game_particles.emit(
            center[0],
            center[1],
            32,
            speed_range=(80.0, 260.0),
            angle_range=(0.0, math.tau),
            life_range=(0.28, 0.62),
            radius_range=(1.7, 3.9),
            color=(255, 255, 255),
            alpha_range=(100.0, 172.0),
            gravity=380.0,
        )
        self.game_particles.emit(
            center[0],
            center[1],
            20,
            speed_range=(52.0, 180.0),
            angle_range=(0.0, math.tau),
            life_range=(0.35, 0.72),
            radius_range=(1.2, 3.2),
            color=(186, 226, 255),
            alpha_range=(82.0, 150.0),
            gravity=260.0,
        )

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

        shade = pygame.Rect(0, self.play_area_bottom - 2, self.window_width, 4)
        pygame.draw.rect(surface, (255, 236, 167, 68), shade)

    def _sync_bird_rect_from_float(self, clamp_to_playfield: bool = True) -> None:
        min_x = self.bird_base_center_x
        max_x = self.bird_base_center_x + self._wind_max_offset_limit()
        self.bird_center_x = max(min_x, min(max_x, self.bird_center_x))
        self.bird_rect.centerx = int(round(self.bird_center_x))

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
        self.ground_scroll_speed = 210.0
        self.wind_timer = 0.0
        self.wind_direction = 0.0
        self.wind_strength = 0.0
        self.wind_duration = 0.0
        self.wind_total_duration = 0.0
        self.wind_elapsed = 0.0
        self.wind_force = 0.0
        self.wind_intensity = 0.0
        self.wind_cooldown = self.rng.uniform(2.5, 4.2)
        self.smoothed_marker_y = None
        self.last_marker_y = None
        self.marker_velocity = 0.0
        self.bird_follow_velocity = 0.0
        self.bird_horizontal_velocity = 0.0
        self.filtered_target_center_y = None
        self.last_frame_seq = -1
        self.last_landmarks = None
        self.last_frame_surface = None
        self.bird_wobble_phase = 0.0
        self.bird_vertical_speed = 0.0
        self.bird_angle = 0.0
        self.trail_emit_timer = 0.0
        self.wind_emit_timer = 0.0
        self.ambient_emit_timer = 0.0
        self.game_particles.clear()
        self.ambient_particles.clear()
        self.pipe_field.reset()
        self.bullet_hell.reset()
        self.boss_music_switched = False
        self.boss_pipe_spawn_pause = 0.0
        self.boss_battle_cleared = False
        self.boss_lives = self.boss_max_lives
        self.boss_respawn_timer = 0.0
        self.bird_rect = self.bird_base_image.get_rect()
        self.bird_base_center_x = float(self.window_width // 6)
        self.bird_center_x = self.bird_base_center_x
        self.bird_rect.center = (int(round(self.bird_base_center_x)), self.window_height // 2)
        self.bird_center_y = float(self.bird_rect.centery)
        self.bird_image = self.bird_base_image
        self.bird_draw_rect = self.bird_image.get_rect(center=self.bird_rect.center)

    def _trigger_boss_battle(self) -> None:
        self.boss_battle_cleared = False
        self.bullet_hell.trigger(self.app.settings.difficulty)
        self.boss_lives = self.boss_max_lives
        self.boss_respawn_timer = 0.0
        # Keep currently visible pipes for smooth transition; trim only far-right queued pipes.
        visible_limit = int(self.window_width * 0.90)
        self.pipe_field.pipes = [pair for pair in self.pipe_field.pipes if pair.top.left <= visible_limit]
        self.boss_pipe_spawn_pause = 1.6
        self.spawn_timer = 0.0
        if not self.boss_music_switched:
            self.app.audio.play_bgm("boss", fade_ms=900)
            self.boss_music_switched = True

    def _handle_debug_shortcut(self) -> None:
        if self.app.settings.disable_boss_battle:
            return
        if not self._boss_battle_active():
            self._trigger_boss_battle()
            return
        self.bullet_hell.debug_advance_phase()
        if self.bullet_hell.is_defeated and not self.boss_battle_cleared:
            self._handle_boss_defeated()

    def _handle_boss_defeated(self) -> None:
        self.boss_battle_cleared = True
        self.boss_music_switched = False
        self.boss_respawn_timer = 0.0
        self.boss_pipe_spawn_pause = max(self.boss_pipe_spawn_pause, 0.45)
        self.app.audio.play_bgm("default", fade_ms=850)

    def _boss_difficulty_profile(self) -> dict[str, float | int]:
        level = self.app.settings.difficulty
        if level == DIFFICULTY_EASY:
            return {
                "spawn_add": 0.86,
                "speed_scale": 0.52,
                "gap_bonus": 262,
                "gap_min": 408,
            }
        if level == DIFFICULTY_HARD:
            return {
                "spawn_add": 0.56,
                "speed_scale": 0.66,
                "gap_bonus": 208,
                "gap_min": 356,
            }
        if level == DIFFICULTY_LUNATIC:
            return {
                "spawn_add": 0.44,
                "speed_scale": 0.74,
                "gap_bonus": 172,
                "gap_min": 324,
            }
        # normal
        return {
            "spawn_add": 0.70,
            "speed_scale": 0.60,
            "gap_bonus": 236,
            "gap_min": 384,
        }

    def _update_bird_visuals(self, dt: float) -> None:
        self.bird_wobble_phase += dt * 5.4
        velocity_ratio = max(-1.0, min(1.0, self.bird_vertical_speed / 360.0))
        wobble = math.sin(self.bird_wobble_phase) * (1.8 + abs(velocity_ratio) * 2.5)
        wind_lean = self.wind_direction * self.wind_intensity * 4.2 if self.wind_duration > 0.0 else 0.0
        target_angle = velocity_ratio * 18.0 + wind_lean
        self.bird_angle += (target_angle - self.bird_angle) * min(1.0, dt * 9.0)

        rotated = pygame.transform.rotozoom(self.bird_base_image, -self.bird_angle + wobble, 1.0)
        self.bird_image = rotated
        self.bird_draw_rect = self.bird_image.get_rect(center=self.bird_rect.center)

    def _draw_bird(self, surface: pygame.Surface) -> None:
        if self._boss_respawn_invulnerable():
            blink_elapsed = self.boss_respawn_invuln_seconds - self.boss_respawn_timer
            blink_tick = int(blink_elapsed / max(0.05, self.boss_respawn_blink_seconds))
            if blink_tick % 2 == 0:
                return
        surface.blit(self.bird_image, self.bird_draw_rect)

    def _draw_pipe_layer(self, surface: pygame.Surface) -> None:
        self.light_overlay.fill((0, 0, 0, 0))
        boss_top_only = self._boss_battle_active()
        for pair in self.pipe_field.pipes:
            shadow_top = pair.top.move(5, 4)
            pygame.draw.rect(self.light_overlay, (7, 18, 32, 46), shadow_top, border_radius=5)

            surface.blit(self.pipe_image_top, pair.top)
            if not boss_top_only:
                shadow_bottom = pair.bottom.move(5, 4)
                pygame.draw.rect(self.light_overlay, (7, 18, 32, 46), shadow_bottom, border_radius=5)
                surface.blit(self.pipe_image, pair.bottom)

            glow_x = pair.top.centerx
            gap_center = (pair.top.bottom + pair.bottom.top) // 2
            pygame.draw.circle(self.light_overlay, (84, 214, 255, 10), (glow_x, gap_center), 42)

        surface.blit(self.light_overlay, (0, 0))

    def _draw_atmosphere(self, surface: pygame.Surface) -> None:
        layer = self.light_overlay
        layer.fill((0, 0, 0, 0))
        top_band_h = max(48, self.play_area_bottom // 8)
        top_band = pygame.Rect(0, 0, self.window_width, top_band_h)
        pygame.draw.rect(layer, (88, 178, 228, 14), top_band)
        surface.blit(layer, (0, 0))

    def _draw_lighting(self, surface: pygame.Surface) -> None:
        layer = self.light_overlay
        layer.fill((0, 0, 0, 0))

        if self.wind_duration > 0.0 and self.wind_intensity > 0.01:
            stripe_count = 3 + int(round(self.wind_intensity * 2.0))
            alpha = int(8 + self.wind_intensity * 24)
            length = int(self.window_width * (0.14 + self.wind_intensity * 0.10))
            for idx in range(stripe_count):
                wave = math.sin(self.elapsed_seconds * 11.0 + idx * 0.75)
                y = int(self.play_area_bottom * (0.18 + idx * 0.15) + wave * 16.0)
                offset = int((self.elapsed_seconds * (250 + idx * 22)) % (self.window_width + length))
                if self.wind_direction > 0.0:
                    x = offset - length
                else:
                    x = self.window_width - offset
                rect = pygame.Rect(x, y, length, 3)
                pygame.draw.rect(layer, (117, 208, 255, alpha), rect, border_radius=2)

        surface.blit(layer, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _update_particles(self, dt: float, can_emit: bool) -> None:
        self.game_particles.update(dt)
        self.ambient_particles.update(dt)

        if not can_emit:
            return

        self.ambient_emit_timer += dt
        while self.ambient_emit_timer >= 0.18:
            self.ambient_emit_timer -= 0.18
            self.ambient_particles.emit(
                self.rng.uniform(0.0, float(self.window_width)),
                self.rng.uniform(0.0, float(self.play_area_bottom)),
                1,
                speed_range=(5.0, 14.0),
                angle_range=(math.pi * 1.1, math.pi * 1.9),
                life_range=(1.4, 3.0),
                radius_range=(0.8, 1.8),
                color=(136, 215, 252),
                alpha_range=(14.0, 36.0),
            )

        self.trail_emit_timer += dt
        speed_factor = min(1.8, abs(self.bird_vertical_speed) / 170.0)
        trail_interval = max(0.026, 0.050 - speed_factor * 0.01)
        while self.trail_emit_timer >= trail_interval:
            self.trail_emit_timer -= trail_interval
            self.game_particles.emit(
                self.bird_rect.left + 4,
                self.bird_rect.centery + self.rng.uniform(-3.0, 3.0),
                1,
                speed_range=(35.0, 88.0 + abs(self.bird_vertical_speed) * 0.16),
                angle_range=(math.pi * 0.82, math.pi * 1.22),
                life_range=(0.16, 0.28),
                radius_range=(1.0, 2.1),
                color=(255, 216, 112),
                alpha_range=(74.0, 130.0),
                gravity=-40.0,
            )

        if self.wind_duration > 0.0 and self.wind_intensity > 0.01:
            self.wind_emit_timer += dt
            interval = max(0.02, 0.08 - self.wind_intensity * 0.05)
            while self.wind_emit_timer >= interval:
                self.wind_emit_timer -= interval
                y = self.rng.uniform(0.0, float(self.play_area_bottom))
                x = self.rng.uniform(0.0, float(self.window_width))
                if self.wind_direction > 0.0:
                    angle_min, angle_max = math.pi * 0.36, math.pi * 0.64
                else:
                    angle_min, angle_max = math.pi * 1.36, math.pi * 1.64
                self.game_particles.emit(
                    x,
                    y,
                    1,
                    speed_range=(
                        70.0 + 110.0 * self.wind_intensity,
                        120.0 + 220.0 * self.wind_intensity,
                    ),
                    angle_range=(angle_min, angle_max),
                    life_range=(0.12, 0.22),
                    radius_range=(0.8, 1.3),
                    color=(156, 226, 255),
                    alpha_range=(
                        20.0 + 44.0 * self.wind_intensity,
                        36.0 + 86.0 * self.wind_intensity,
                    ),
                )

    def _emit_score_spark(self, gained: int) -> None:
        total = max(8, gained * 10)
        self.game_particles.emit(
            self.bird_rect.centerx + self.rng.uniform(-8.0, 8.0),
            self.bird_rect.centery + self.rng.uniform(-10.0, 10.0),
            total,
            speed_range=(80.0, 180.0),
            angle_range=(0.0, math.tau),
            life_range=(0.24, 0.46),
            radius_range=(1.2, 2.9),
            color=(255, 211, 92),
            alpha_range=(84.0, 148.0),
            gravity=260.0,
        )

    def _build_vignette_overlay(self) -> pygame.Surface:
        layer = pygame.Surface((self.window_width, self.window_height), pygame.SRCALPHA)
        edge = max(40, self.window_width // 10)
        for x in range(edge):
            t = x / max(1, edge - 1)
            alpha = int((1.0 - t) ** 1.7 * 42)
            pygame.draw.line(layer, (4, 10, 22, alpha), (x, 0), (x, self.window_height))
            pygame.draw.line(layer, (4, 10, 22, alpha), (self.window_width - 1 - x, 0), (self.window_width - 1 - x, self.window_height))

        top_edge = max(28, self.window_height // 12)
        for y in range(top_edge):
            t = y / max(1, top_edge - 1)
            alpha = int((1.0 - t) ** 1.5 * 30)
            pygame.draw.line(layer, (4, 10, 20, alpha), (0, y), (self.window_width, y))

        return layer
