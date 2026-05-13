from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame


@dataclass(slots=True)
class HellBullet:
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    radius: float = 4.0
    sprite_index: int = 0


class BulletHellSystem:
    """Touhou-inspired bullet phase with movement phases, pattern cycling, and cached bullets."""

    STATE_INACTIVE = "inactive"
    STATE_ENTERING = "entering"
    STATE_HOVER = "hover"
    STATE_FIRING = "firing"

    def __init__(
        self,
        window_size: tuple[int, int],
        play_area_bottom: int,
        boss_sprite: pygame.Surface,
        bullet_frames: tuple[pygame.Surface, ...],
        rng: random.Random | None = None,
        *,
        max_bullets: int = 220,
    ) -> None:
        self.window_width = int(window_size[0])
        self.window_height = int(window_size[1])
        self.play_area_bottom = int(play_area_bottom)
        self.boss_base = boss_sprite
        self.bullet_frames = bullet_frames
        self._rng = rng if rng is not None else random.Random()
        self.max_bullets = max(64, int(max_bullets))

        self.boss_rect = self.boss_base.get_rect()
        self.boss_x = float(self.window_width + self.boss_rect.width * 1.15)
        self.boss_y = float(max(self.boss_rect.height, self.play_area_bottom * 0.26))
        self.boss_target_x = float(self.window_width * 0.74)
        self.boss_target_y = float(max(self.boss_rect.height * 0.74, self.play_area_bottom * 0.30))
        self.idle_anchor_x = self.boss_target_x
        self.idle_anchor_y = self.boss_target_y
        self.boss_float_phase = 0.0

        bullet_radius_base = 6.0
        if self.bullet_frames:
            sample = self.bullet_frames[0]
            bullet_radius_base = max(4.0, min(sample.get_width(), sample.get_height()) * 0.28)
        self.bullet_radius = bullet_radius_base

        self.bullets = [HellBullet(radius=self.bullet_radius) for _ in range(self.max_bullets)]
        self._free_indices = list(range(self.max_bullets - 1, -1, -1))
        self._active_indices: list[int] = []
        self._rotation_step = 7
        self._rotation_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._color_cycle_index = 0

        self.state = self.STATE_INACTIVE
        self.trigger_score = 20
        self.entry_speed = 540.0
        self.hover_seconds = 1.0
        self.hover_timer = 0.0

        self.pattern_order = (
            "spiral_weave",
            "petal_fan",
            "curtain_wave",
            "needle_chase",
        )
        self.pattern_durations = {
            "spiral_weave": 3.4,
            "petal_fan": 3.0,
            "curtain_wave": 3.6,
            "needle_chase": 2.8,
        }
        self.current_pattern = self.pattern_order[0]
        self.pattern_index = -1
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.spiral_angle = 0.0
        self.curtain_phase = 0.0
        self.fan_flip = 1.0

        self.repositioning = False
        self.reposition_elapsed = 0.0
        self.reposition_duration = 0.0
        self.move_from_x = self.boss_x
        self.move_from_y = self.boss_y
        self.move_to_x = self.boss_target_x
        self.move_to_y = self.boss_target_y
        self.waypoints = self._build_waypoints()
        self._last_waypoint_index = -1

    @property
    def is_active(self) -> bool:
        return self.state != self.STATE_INACTIVE

    @property
    def is_firing(self) -> bool:
        return self.state == self.STATE_FIRING

    @property
    def pattern_label(self) -> str:
        labels = {
            "spiral_weave": "SPIRAL WEAVE",
            "petal_fan": "PETAL FAN",
            "curtain_wave": "CURTAIN WAVE",
            "needle_chase": "NEEDLE CHASE",
        }
        return labels.get(self.current_pattern, "DANMAKU")

    def reset(self) -> None:
        self.state = self.STATE_INACTIVE
        self.hover_timer = 0.0
        self.boss_float_phase = 0.0
        self.boss_x = float(self.window_width + self.boss_rect.width * 1.15)
        self.boss_y = float(max(self.boss_rect.height, self.play_area_bottom * 0.26))
        self.idle_anchor_x = self.boss_target_x
        self.idle_anchor_y = self.boss_target_y
        self.current_pattern = self.pattern_order[0]
        self.pattern_index = -1
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.spiral_angle = 0.0
        self.curtain_phase = 0.0
        self.fan_flip = 1.0
        self.repositioning = False
        self.reposition_elapsed = 0.0
        self.reposition_duration = 0.0
        self.move_from_x = self.boss_x
        self.move_from_y = self.boss_y
        self.move_to_x = self.boss_target_x
        self.move_to_y = self.boss_target_y
        self._last_waypoint_index = -1
        self._active_indices.clear()
        self._free_indices = list(range(self.max_bullets - 1, -1, -1))
        self._rotation_cache.clear()

    def trigger(self) -> None:
        if self.state != self.STATE_INACTIVE:
            return
        self.state = self.STATE_ENTERING
        self.hover_timer = 0.0
        self.boss_float_phase = 0.0
        self.boss_x = float(self.window_width + self.boss_rect.width * 1.15)
        self.boss_y = float(max(self.boss_rect.height, self.play_area_bottom * 0.26))
        self.idle_anchor_x = self.boss_target_x
        self.idle_anchor_y = self.boss_target_y
        self.pattern_index = -1
        self.current_pattern = self.pattern_order[0]
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.repositioning = False

    def update(self, dt: float, bird_rect: pygame.Rect, score: int) -> None:
        if self.state == self.STATE_INACTIVE:
            return

        if self.state == self.STATE_ENTERING:
            self._update_enter(dt)
        elif self.state == self.STATE_HOVER:
            self._update_idle_motion(dt)
            self.hover_timer += dt
            if self.hover_timer >= self.hover_seconds:
                self.state = self.STATE_FIRING
                self._start_next_pattern()
        elif self.state == self.STATE_FIRING:
            self._update_firing_phase(dt, bird_rect, score)
            if not self.repositioning:
                self._update_idle_motion(dt)

        self._update_bullets(dt)

    def draw(self, surface: pygame.Surface) -> None:
        if self.state == self.STATE_INACTIVE:
            return

        self._draw_bullets(surface)
        self._draw_boss(surface)

    def collides(self, rect: pygame.Rect) -> bool:
        if self.state == self.STATE_INACTIVE or not self._active_indices:
            return False
        left = float(rect.left)
        right = float(rect.right)
        top = float(rect.top)
        bottom = float(rect.bottom)
        for idx in self._active_indices:
            bullet = self.bullets[idx]
            closest_x = left if bullet.x < left else right if bullet.x > right else bullet.x
            closest_y = top if bullet.y < top else bottom if bullet.y > bottom else bullet.y
            dx = bullet.x - closest_x
            dy = bullet.y - closest_y
            if dx * dx + dy * dy <= bullet.radius * bullet.radius:
                return True
        return False

    def _update_enter(self, dt: float) -> None:
        dx = self.boss_target_x - self.boss_x
        dy = self.boss_target_y - self.boss_y
        distance = math.hypot(dx, dy)
        if distance <= 1e-5:
            self.boss_x = self.boss_target_x
            self.boss_y = self.boss_target_y
            self.idle_anchor_x = self.boss_target_x
            self.idle_anchor_y = self.boss_target_y
            self.state = self.STATE_HOVER
            self.hover_timer = 0.0
            return
        step = self.entry_speed * dt
        if step >= distance:
            self.boss_x = self.boss_target_x
            self.boss_y = self.boss_target_y
            self.idle_anchor_x = self.boss_target_x
            self.idle_anchor_y = self.boss_target_y
            self.state = self.STATE_HOVER
            self.hover_timer = 0.0
            return
        scale = step / distance
        self.boss_x += dx * scale
        self.boss_y += dy * scale

    def _update_idle_motion(self, dt: float) -> None:
        self.boss_float_phase += dt * 2.2
        self.boss_x = self.idle_anchor_x + math.sin(self.boss_float_phase * 0.58) * 12.0
        self.boss_y = self.idle_anchor_y + math.sin(self.boss_float_phase) * 8.0

    def _update_firing_phase(self, dt: float, bird_rect: pygame.Rect, score: int) -> None:
        if self.repositioning:
            self._update_reposition(dt)
            return

        intensity = max(0.0, min(1.0, (score - self.trigger_score) / 45.0))
        duration = self.pattern_durations.get(self.current_pattern, 3.2)
        self.pattern_timer += dt
        if self.pattern_timer >= duration:
            self._start_next_pattern()
            return

        self.pattern_shot_timer += dt

        if self.current_pattern == "spiral_weave":
            interval = max(0.13, 0.18 - intensity * 0.03)
            while self.pattern_shot_timer >= interval:
                self.pattern_shot_timer -= interval
                self._emit_spiral_step(intensity)
            return

        if self.current_pattern == "petal_fan":
            interval = max(0.48, 0.62 - intensity * 0.11)
            while self.pattern_shot_timer >= interval:
                self.pattern_shot_timer -= interval
                self._emit_petal_fan(bird_rect, intensity)
            return

        if self.current_pattern == "curtain_wave":
            interval = max(0.15, 0.20 - intensity * 0.03)
            while self.pattern_shot_timer >= interval:
                self.pattern_shot_timer -= interval
                self._emit_curtain_wave(intensity)
            return

        # needle_chase
        interval = max(0.17, 0.24 - intensity * 0.04)
        while self.pattern_shot_timer >= interval:
            self.pattern_shot_timer -= interval
            self._emit_needle_chase(bird_rect, intensity)

    def _start_next_pattern(self) -> None:
        self.pattern_index = (self.pattern_index + 1) % len(self.pattern_order)
        self.current_pattern = self.pattern_order[self.pattern_index]
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self._begin_reposition()

    def _begin_reposition(self) -> None:
        self.repositioning = True
        self.reposition_elapsed = 0.0
        self.reposition_duration = self._rng.uniform(0.78, 1.24)
        self.move_from_x = self.boss_x
        self.move_from_y = self.boss_y
        self.move_to_x, self.move_to_y = self._select_next_waypoint()

    def _update_reposition(self, dt: float) -> None:
        self.reposition_elapsed += dt
        t = min(1.0, self.reposition_elapsed / max(1e-3, self.reposition_duration))
        eased = t * t * (3.0 - 2.0 * t)
        self.boss_x = self.move_from_x + (self.move_to_x - self.move_from_x) * eased
        self.boss_y = self.move_from_y + (self.move_to_y - self.move_from_y) * eased
        if t >= 1.0:
            self.repositioning = False
            self.idle_anchor_x = self.move_to_x
            self.idle_anchor_y = self.move_to_y
            self.pattern_shot_timer = 0.0

    def _emit_spiral_step(self, intensity: float) -> None:
        arms = 3
        speed = 178.0 + intensity * 34.0
        self.spiral_angle += 18.0 + intensity * 7.0
        step = 360.0 / float(arms)
        for idx in range(arms):
            angle = self.spiral_angle + idx * step
            self._spawn_by_angle(angle, speed=speed)
        if self._rng.random() < 0.35 + intensity * 0.25:
            self._spawn_by_angle(self.spiral_angle + 164.0, speed=speed * 0.94)
            self._spawn_by_angle(self.spiral_angle - 164.0, speed=speed * 0.94)

    def _emit_petal_fan(self, bird_rect: pygame.Rect, intensity: float) -> None:
        target_angle = self._angle_to_target(float(bird_rect.centerx), float(bird_rect.centery))
        spread = 76.0 - intensity * 12.0
        bullets = 6 + int(round(2.0 * intensity))
        speed = 216.0 + intensity * 44.0
        if bullets <= 1:
            self._spawn_by_angle(target_angle, speed=speed)
            return
        side_bias = 10.0 * self.fan_flip
        for center_offset in (-14.0, 14.0):
            start = target_angle + center_offset + side_bias - spread * 0.5
            delta = spread / float(bullets - 1)
            for idx in range(bullets):
                angle = start + idx * delta
                scale = 0.94 if (idx % 2 == 0) else 1.02
                self._spawn_by_angle(angle, speed=speed * scale)
        self.fan_flip *= -1.0

    def _emit_curtain_wave(self, intensity: float) -> None:
        self.curtain_phase += 0.62
        center = 182.0 + math.sin(self.curtain_phase) * 18.0
        spread = 66.0
        bullets = 5
        speed = 166.0 + intensity * 30.0
        start = center - spread * 0.5
        delta = spread / float(bullets - 1)
        mid = (bullets - 1) * 0.5
        for idx in range(bullets):
            angle = start + idx * delta
            y_offset = (idx - mid) * 8.0 + math.sin(self.curtain_phase + idx * 0.65) * 4.0
            self._spawn_by_angle(angle, speed=speed, y_offset=y_offset)

    def _emit_needle_chase(self, bird_rect: pygame.Rect, intensity: float) -> None:
        wobble_target_y = float(bird_rect.centery) + math.sin(self.pattern_timer * 4.2) * 24.0
        base = self._angle_to_target(float(bird_rect.centerx), wobble_target_y)
        speed = 258.0 + intensity * 34.0
        self._spawn_by_angle(base - 10.0, speed=speed)
        self._spawn_by_angle(base, speed=speed * 1.02)
        self._spawn_by_angle(base + 10.0, speed=speed)
        if self._rng.random() < 0.22 + intensity * 0.12:
            side = 26.0 * self.fan_flip
            self._spawn_by_angle(base + side, speed=speed * 0.88)
            self._spawn_by_angle(base - side, speed=speed * 0.88)
            self.fan_flip *= -1.0

    def _spawn_by_angle(
        self,
        angle_deg: float,
        *,
        speed: float,
        x_offset: float = 0.0,
        y_offset: float = 0.0,
    ) -> bool:
        if not self._free_indices:
            return False
        rad = math.radians(angle_deg)
        vx = math.cos(rad) * speed
        vy = math.sin(rad) * speed
        return self._spawn(vx, vy, x_offset=x_offset, y_offset=y_offset)

    def _spawn(self, vx: float, vy: float, *, x_offset: float = 0.0, y_offset: float = 0.0) -> bool:
        if not self._free_indices:
            return False

        idx = self._free_indices.pop()
        bullet = self.bullets[idx]
        bullet.x = self.boss_x + x_offset
        bullet.y = self.boss_y + self.boss_rect.height * 0.12 + y_offset
        bullet.vx = vx
        bullet.vy = vy
        bullet.angle = math.degrees(math.atan2(-vx, -vy))
        bullet.radius = self.bullet_radius
        bullet.sprite_index = self._next_sprite_index()
        self._active_indices.append(idx)
        return True

    def _update_bullets(self, dt: float) -> None:
        if not self._active_indices:
            return
        margin = 52.0
        x_min = -margin
        x_max = self.window_width + margin
        y_min = -margin
        y_max = self.play_area_bottom + margin
        survivors: list[int] = []
        for idx in self._active_indices:
            bullet = self.bullets[idx]
            bullet.x += bullet.vx * dt
            bullet.y += bullet.vy * dt
            if bullet.x < x_min or bullet.x > x_max or bullet.y < y_min or bullet.y > y_max:
                self._free_indices.append(idx)
                continue
            survivors.append(idx)
        self._active_indices = survivors

    def _draw_boss(self, surface: pygame.Surface) -> None:
        center_x = int(round(self.boss_x))
        center_y = int(round(self.boss_y))
        aura_radius = 54 if self.state == self.STATE_FIRING else 42
        aura_alpha = 44 if self.state == self.STATE_FIRING else 26
        aura_surface = pygame.Surface((aura_radius * 2, aura_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(
            aura_surface,
            (255, 140, 180, aura_alpha),
            (aura_radius, aura_radius),
            aura_radius,
        )
        surface.blit(aura_surface, aura_surface.get_rect(center=(center_x, center_y)))
        rect = self.boss_base.get_rect(center=(center_x, center_y))
        surface.blit(self.boss_base, rect)

    def _draw_bullets(self, surface: pygame.Surface) -> None:
        for idx in self._active_indices:
            bullet = self.bullets[idx]
            frame = self._rotated_bullet_frame(bullet.sprite_index, bullet.angle)
            rect = frame.get_rect(center=(int(round(bullet.x)), int(round(bullet.y))))
            surface.blit(frame, rect)

    def _rotated_bullet_frame(self, sprite_index: int, angle: float) -> pygame.Surface:
        quantized = int(round(angle / self._rotation_step)) * self._rotation_step
        key = (sprite_index, quantized)
        cached = self._rotation_cache.get(key)
        if cached is not None:
            return cached
        base = self.bullet_frames[sprite_index % len(self.bullet_frames)]
        rotated = pygame.transform.rotate(base, quantized).convert_alpha()
        self._rotation_cache[key] = rotated
        return rotated

    def _angle_to_target(self, target_x: float, target_y: float) -> float:
        dx = target_x - self.boss_x
        dy = target_y - self.boss_y
        return math.degrees(math.atan2(dy, dx))

    def _build_waypoints(self) -> list[tuple[float, float]]:
        x_values = (0.62, 0.70, 0.78, 0.84)
        y_values = (0.22, 0.34, 0.46, 0.58)
        points: list[tuple[float, float]] = []
        for xi in x_values:
            for yi in y_values:
                points.append((self.window_width * xi, self.play_area_bottom * yi))
        return points

    def _select_next_waypoint(self) -> tuple[float, float]:
        candidates: list[tuple[int, tuple[float, float]]] = []
        current = (self.boss_x, self.boss_y)
        for idx, point in enumerate(self.waypoints):
            if idx == self._last_waypoint_index:
                continue
            if math.hypot(point[0] - current[0], point[1] - current[1]) < 90.0:
                continue
            candidates.append((idx, point))
        if not candidates:
            candidates = list(enumerate(self.waypoints))
        idx, point = self._rng.choice(candidates)
        self._last_waypoint_index = idx
        return point

    def _next_sprite_index(self) -> int:
        if not self.bullet_frames:
            return 0
        idx = self._color_cycle_index % len(self.bullet_frames)
        self._color_cycle_index += 1
        return idx
