from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .config import (
    DIFFICULTY_EASY,
    DIFFICULTY_HARD,
    DIFFICULTY_LEVELS,
    DIFFICULTY_LUNATIC,
    DIFFICULTY_NORMAL,
)


@dataclass(slots=True)
class HellBullet:
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    radius: float = 4.0
    sprite_index: int = 0
    frozen: bool = False
    release_vx: float = 0.0
    release_vy: float = 0.0


class BulletHellSystem:
    """Boss battle danmaku with fixed long pattern cycles, 3 phases, and health."""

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
        self._frozen_rotation_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._color_cycle_index = 0

        self.state = self.STATE_INACTIVE
        self.trigger_score = 20
        self.entry_speed = 540.0
        self.hover_seconds = 1.0
        self.hover_timer = 0.0

        self.pattern_base_duration = {
            "spiral_weave": 5.8,
            "petal_fan": 5.4,
            "curtain_wave": 6.2,
            "cross_burst": 5.0,
            "ring_ripple": 5.8,
            "sweep_stream": 4.8,
            "lance_volley": 4.6,
            "stasis_bloom": 12.4,
        }
        self.pattern_base_interval = {
            "spiral_weave": 0.19,
            "petal_fan": 0.58,
            "curtain_wave": 0.36,
            "cross_burst": 0.60,
            "ring_ripple": 0.66,
            "sweep_stream": 0.18,
            "lance_volley": 0.33,
            "stasis_bloom": 0.32,
        }
        self.phase_pattern_cycle = {
            1: ["spiral_weave", "petal_fan", "curtain_wave", "ring_ripple"],
            2: ["petal_fan", "cross_burst", "curtain_wave", "sweep_stream", "ring_ripple"],
            3: ["cross_burst", "lance_volley", "sweep_stream", "stasis_bloom", "ring_ripple", "spiral_weave", "curtain_wave"],
        }
        self.current_pattern = "spiral_weave"
        self.pattern_index = -1
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.pattern_duration = 5.8
        self.pattern_interval = 0.2

        self.spiral_angle = 0.0
        self.ring_angle = 0.0
        self.cross_angle = 0.0
        self.curtain_phase = 0.0
        self.sweep_phase = 0.0
        self.fan_flip = 1.0
        self.stasis_ring_angle = 0.0

        self.repositioning = False
        self.reposition_elapsed = 0.0
        self.reposition_duration = 0.0
        self.move_from_x = self.boss_x
        self.move_from_y = self.boss_y
        self.move_to_x = self.boss_target_x
        self.move_to_y = self.boss_target_y
        self.phase_waypoints = self._build_waypoints_map()
        self.waypoint_index = -1

        self.difficulty = DIFFICULTY_NORMAL
        self._profile = self._difficulty_profile(self.difficulty)
        self.phase_health = tuple(self._profile["phase_health"])
        self.phase = 1
        self.max_health = self._phase_max_health(self.phase)
        self.health = self.max_health
        self.damage_per_pipe = float(self._profile["damage_per_pipe"])
        self.defeated = False
        self.phase_elapsed_seconds = 0.0
        self.phase_patterns_seen: set[str] = set()
        self.phase_pending_break = False
        self.phase_pending_break_source: tuple[int, int] | None = None

        self.phase_transition_active = False
        self.phase_transition_stage = "none"
        self.phase_transition_timer = 0.0
        self.phase_transition_from_x = self.boss_target_x
        self.phase_transition_from_y = self.boss_target_y
        self.phase_break_pulse_active = False
        self.phase_break_pulse_radius = 0.0
        self.phase_break_pulse_prev_radius = 0.0
        self.phase_transition_shake_seconds = 0.40
        self.phase_transition_return_seconds = 0.82
        self.phase_transition_wait_seconds = 0.95

        self.phase_break_pulse_active = False
        self.phase_break_pulse_x = 0.0
        self.phase_break_pulse_y = 0.0
        self.phase_break_pulse_radius = 0.0
        self.phase_break_pulse_prev_radius = 0.0
        self.phase_break_pulse_width = 18.0
        self.phase_break_pulse_speed = 660.0
        self.phase_break_pulse_max_radius = math.hypot(self.window_width, self.play_area_bottom) + 56.0
        self.phase_break_pulse_base_alpha = 182

        self.final_defeat_active = False
        self.final_defeat_stage = "none"
        self.final_defeat_timer = 0.0
        self.final_defeat_shake_seconds = 0.48
        self.final_defeat_exit_seconds = 1.05
        self.final_defeat_from_x = self.boss_target_x
        self.final_defeat_from_y = self.boss_target_y
        self.final_defeat_to_x = float(self.window_width + self.boss_rect.width * 1.24)
        self.final_defeat_to_y = float(max(self.boss_rect.height * 0.45, self.play_area_bottom * 0.16))

        self.stasis_active = False
        self.stasis_stage = "idle"
        self.stasis_stage_timer = 0.0
        self.stasis_frozen_indices: list[int] = []
        self.stasis_center_x = float(self.window_width * 0.50)
        self.stasis_center_y = float(max(self.boss_rect.height * 0.84, self.play_area_bottom * 0.30))
        self.stasis_burst_seconds = 6.0
        self.stasis_hold_seconds = 2.25
        self.stasis_release_seconds = 2.80
        self.stasis_cooldown_seconds = 1.25
        self.stasis_shockwave_active = False
        self.stasis_shockwave_x = self.stasis_center_x
        self.stasis_shockwave_y = self.stasis_center_y
        self.stasis_shockwave_radius = 0.0
        self.stasis_shockwave_speed = 520.0
        self.stasis_shockwave_max_radius = math.hypot(self.window_width, self.play_area_bottom) * 0.55
        self.stasis_shockwave_alpha = 156

    @property
    def is_active(self) -> bool:
        return self.state != self.STATE_INACTIVE

    @property
    def is_firing(self) -> bool:
        return self.state == self.STATE_FIRING

    @property
    def is_defeated(self) -> bool:
        return self.defeated

    @property
    def health_ratio(self) -> float:
        if self.max_health <= 1e-5:
            return 0.0
        return max(0.0, min(1.0, self.health / self.max_health))

    @property
    def pattern_label(self) -> str:
        if self.final_defeat_active:
            if self.final_defeat_stage == "pulse":
                return "FINAL BREAK"
            if self.final_defeat_stage == "shake":
                return "BOSS COLLAPSING"
            if self.final_defeat_stage == "exit":
                return "BOSS RETREATING"
        if self.phase_transition_active:
            if self.phase_transition_stage == "shake":
                return "PHASE BREAK"
            if self.phase_transition_stage == "return":
                return "PHASE SHIFT"
            if self.phase_transition_stage == "wait":
                return "CHARGING"
        if self.current_pattern == "stasis_bloom" and self.stasis_active:
            if self.stasis_stage == "approach":
                return "STASIS PREP"
            if self.stasis_stage == "burst":
                return "STASIS CAST"
            if self.stasis_stage == "hold":
                return "STASIS HOLD"
            if self.stasis_stage == "release":
                return "STASIS RELEASE"
            if self.stasis_stage == "cooldown":
                return "STASIS RECOVERY"
        labels = {
            "spiral_weave": "SPIRAL WEAVE",
            "petal_fan": "PETAL FAN",
            "curtain_wave": "CURTAIN WAVE",
            "cross_burst": "CROSS BURST",
            "ring_ripple": "RING RIPPLE",
            "sweep_stream": "SWEEP STREAM",
            "lance_volley": "LANCE VOLLEY",
            "stasis_bloom": "STASIS BLOOM",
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
        self.current_pattern = "spiral_weave"
        self.pattern_index = -1
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.pattern_duration = self.pattern_base_duration["spiral_weave"]
        self.pattern_interval = self.pattern_base_interval["spiral_weave"]
        self.spiral_angle = 0.0
        self.ring_angle = 0.0
        self.cross_angle = 0.0
        self.curtain_phase = 0.0
        self.sweep_phase = 0.0
        self.fan_flip = 1.0
        self.stasis_ring_angle = 0.0
        self.repositioning = False
        self.reposition_elapsed = 0.0
        self.reposition_duration = 0.0
        self.move_from_x = self.boss_x
        self.move_from_y = self.boss_y
        self.move_to_x = self.boss_target_x
        self.move_to_y = self.boss_target_y
        self.waypoint_index = -1
        self._active_indices.clear()
        self._free_indices = list(range(self.max_bullets - 1, -1, -1))
        self._rotation_cache.clear()
        self._frozen_rotation_cache.clear()
        self.defeated = False
        self.phase = 1
        self.phase_health = tuple(self._profile["phase_health"])
        self.max_health = self._phase_max_health(self.phase)
        self.health = self.max_health
        self.damage_per_pipe = float(self._profile["damage_per_pipe"])
        self.phase_elapsed_seconds = 0.0
        self.phase_patterns_seen.clear()
        self.phase_pending_break = False
        self.phase_pending_break_source = None
        self.phase_transition_active = False
        self.phase_transition_stage = "none"
        self.phase_transition_timer = 0.0
        self.phase_transition_from_x = self.boss_target_x
        self.phase_transition_from_y = self.boss_target_y
        self.phase_break_pulse_active = False
        self.phase_break_pulse_radius = 0.0
        self.phase_break_pulse_prev_radius = 0.0
        self.final_defeat_active = False
        self.final_defeat_stage = "none"
        self.final_defeat_timer = 0.0
        self.final_defeat_from_x = self.boss_target_x
        self.final_defeat_from_y = self.boss_target_y
        self._reset_stasis_state(clear_frozen=True)

    def trigger(self, difficulty: str = DIFFICULTY_NORMAL) -> None:
        if self.state != self.STATE_INACTIVE:
            return
        self._apply_difficulty(difficulty)
        self.state = self.STATE_ENTERING
        self.hover_timer = 0.0
        self.boss_float_phase = 0.0
        self.boss_x = float(self.window_width + self.boss_rect.width * 1.15)
        self.boss_y = float(max(self.boss_rect.height, self.play_area_bottom * 0.26))
        self.idle_anchor_x = self.boss_target_x
        self.idle_anchor_y = self.boss_target_y
        self.pattern_index = -1
        self.current_pattern = "spiral_weave"
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.pattern_duration = self.pattern_base_duration["spiral_weave"]
        self.pattern_interval = self.pattern_base_interval["spiral_weave"]
        self.repositioning = False
        self.waypoint_index = -1
        self.stasis_ring_angle = 0.0
        self.phase = 1
        self.phase_health = tuple(self._profile["phase_health"])
        self.max_health = self._phase_max_health(self.phase)
        self.health = self.max_health
        self.damage_per_pipe = float(self._profile["damage_per_pipe"])
        self.defeated = False
        self.phase_elapsed_seconds = 0.0
        self.phase_patterns_seen.clear()
        self.phase_pending_break = False
        self.phase_pending_break_source = None
        self.phase_transition_active = False
        self.phase_transition_stage = "none"
        self.phase_transition_timer = 0.0
        self.phase_transition_from_x = self.boss_target_x
        self.phase_transition_from_y = self.boss_target_y
        self.phase_break_pulse_active = False
        self.phase_break_pulse_radius = 0.0
        self.phase_break_pulse_prev_radius = 0.0
        self.final_defeat_active = False
        self.final_defeat_stage = "none"
        self.final_defeat_timer = 0.0
        self.final_defeat_from_x = self.boss_target_x
        self.final_defeat_from_y = self.boss_target_y
        self._reset_stasis_state(clear_frozen=True)

    def apply_pipe_damage(self, pipes_cleared: int, source_center: tuple[int, int] | None = None) -> None:
        if pipes_cleared <= 0 or not self.is_active:
            return
        self.apply_damage(float(pipes_cleared) * self.damage_per_pipe, source_center=source_center)

    def apply_damage(self, amount: float, source_center: tuple[int, int] | None = None) -> None:
        if (
            amount <= 0.0
            or not self.is_active
            or self.phase_transition_active
            or self.final_defeat_active
        ):
            return
        self.health = max(0.0, self.health - float(amount))
        if self.health <= 0.0:
            if self.phase >= 3:
                self._start_final_defeat(source_center=source_center)
            else:
                if self._phase_break_ready():
                    self._start_phase_transition(source_center=source_center)
                else:
                    self.health = 1.0
                    self.phase_pending_break = True
                    self.phase_pending_break_source = source_center
            return

    def trigger_player_shockwave(self, source_center: tuple[int, int] | None) -> None:
        if not self.is_active:
            return
        self._start_phase_break_pulse(source_center)

    def debug_advance_phase(self) -> None:
        if not self.is_active:
            return

        if self.final_defeat_active:
            self._finalize_defeat()
            return

        if self.state != self.STATE_FIRING:
            self.state = self.STATE_FIRING
            self.hover_timer = 0.0
            self.boss_x = self.boss_target_x
            self.boss_y = self.boss_target_y
            self.idle_anchor_x = self.boss_target_x
            self.idle_anchor_y = self.boss_target_y
            self.repositioning = False
            self.phase_transition_active = False
            self.phase_transition_stage = "none"
            self.phase_transition_timer = 0.0
            self._finish_stasis_bloom(force_release=True)
            self._clear_all_bullets()
            self.pattern_index = -1
            self.pattern_timer = 0.0
            self.pattern_shot_timer = 0.0
            self.phase_elapsed_seconds = 0.0
            self.phase_patterns_seen.clear()

        if self.phase_transition_active:
            self._advance_phase_after_transition()
            return

        self._finish_stasis_bloom(force_release=True)
        if self.phase < 3:
            self.phase += 1
            self.max_health = self._phase_max_health(self.phase)
            self.health = self.max_health
            self.phase_transition_active = False
            self.phase_transition_stage = "none"
            self.phase_transition_timer = 0.0
            self.repositioning = False
            self.waypoint_index = -1
            self.pattern_index = -1
            self.pattern_timer = 0.0
            self.pattern_shot_timer = 0.0
            self.phase_elapsed_seconds = 0.0
            self.phase_patterns_seen.clear()
            self._clear_all_bullets()
            self._start_next_pattern(reposition=False)
            return

        self._start_final_defeat(source_center=None)

    def update(self, dt: float, bird_rect: pygame.Rect, score: int, difficulty: str = DIFFICULTY_NORMAL) -> None:
        self._apply_difficulty(difficulty)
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
            if self.final_defeat_active:
                self._update_final_defeat(dt)
            elif self.phase_transition_active:
                self._update_phase_transition(dt)
            else:
                self.phase_elapsed_seconds += dt
                if self.phase_pending_break and self._phase_break_ready():
                    self._start_phase_transition(source_center=self.phase_pending_break_source)
                    self.phase_pending_break = False
                    self.phase_pending_break_source = None
                else:
                    self._update_firing_phase(dt, bird_rect, score)
                    if not self.repositioning:
                        self._update_idle_motion(dt)

        self._update_bullets(dt)
        self._update_phase_break_pulse(dt)
        self._update_stasis_shockwave(dt)

    def draw(self, surface: pygame.Surface) -> None:
        if self.state == self.STATE_INACTIVE:
            return
        self._draw_bullets(surface)
        self._draw_phase_break_pulse(surface)
        self._draw_stasis_shockwave(surface)
        self._draw_boss(surface)

    def collides(self, rect: pygame.Rect) -> bool:
        if self.phase_transition_active or self.final_defeat_active:
            return False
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
        self.boss_float_phase += dt * 2.1
        self.boss_x = self.idle_anchor_x + math.sin(self.boss_float_phase * 0.58) * 12.0
        self.boss_y = self.idle_anchor_y + math.sin(self.boss_float_phase) * 8.0

    def _update_firing_phase(self, dt: float, bird_rect: pygame.Rect, score: int) -> None:
        if self.current_pattern == "stasis_bloom":
            self._update_stasis_bloom(dt, score)
            return

        if self.repositioning:
            self._update_reposition(dt)
            return

        intensity = self._current_intensity(score)
        self.pattern_timer += dt
        if self.pattern_timer >= self.pattern_duration:
            self._start_next_pattern()
            return

        self.pattern_shot_timer += dt
        while self.pattern_shot_timer >= self.pattern_interval:
            self.pattern_shot_timer -= self.pattern_interval
            if self.current_pattern == "spiral_weave":
                self._emit_spiral_weave(intensity)
            elif self.current_pattern == "petal_fan":
                self._emit_petal_fan(bird_rect, intensity)
            elif self.current_pattern == "curtain_wave":
                self._emit_curtain_wave(intensity)
            elif self.current_pattern == "cross_burst":
                self._emit_cross_burst(intensity)
            elif self.current_pattern == "ring_ripple":
                self._emit_ring_ripple(intensity)
            elif self.current_pattern == "sweep_stream":
                self._emit_sweep_stream(bird_rect, intensity)
            elif self.current_pattern == "lance_volley":
                self._emit_lance_volley(bird_rect, intensity)
            else:
                self._emit_spiral_weave(intensity)

    def _start_next_pattern(self, *, reposition: bool = True) -> None:
        if self.current_pattern == "stasis_bloom":
            self._finish_stasis_bloom(force_release=True)

        sequence = self.phase_pattern_cycle.get(self.phase, self.phase_pattern_cycle[1])
        self.pattern_index = (self.pattern_index + 1) % len(sequence)
        self.current_pattern = sequence[self.pattern_index]
        self.phase_patterns_seen.add(self.current_pattern)
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.pattern_duration = self._pattern_duration(self.current_pattern)
        self.pattern_interval = self._pattern_interval(self.current_pattern)
        if self.current_pattern == "stasis_bloom":
            self._start_stasis_bloom(reposition=reposition)
        elif reposition:
            self._begin_reposition()

    def _begin_reposition(self, target: tuple[float, float] | None = None, duration_scale: float = 1.0) -> None:
        self.repositioning = True
        self.reposition_elapsed = 0.0
        base_duration = 1.05 + self.phase * 0.07
        self.reposition_duration = base_duration * float(self._profile["reposition_duration_scale"]) * max(0.65, duration_scale)
        self.move_from_x = self.boss_x
        self.move_from_y = self.boss_y
        if target is None:
            self.move_to_x, self.move_to_y = self._select_next_waypoint()
        else:
            self.move_to_x = float(target[0])
            self.move_to_y = float(target[1])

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

    def _start_stasis_bloom(self, *, reposition: bool) -> None:
        self._reset_stasis_state(clear_frozen=False)
        self.stasis_active = True
        self.stasis_stage = "approach" if reposition else "burst"
        self.stasis_stage_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.stasis_ring_angle = 0.0
        if reposition:
            self._begin_reposition((self.stasis_center_x, self.stasis_center_y), duration_scale=1.16)
        else:
            self.repositioning = False
            self.boss_x = self.stasis_center_x
            self.boss_y = self.stasis_center_y
            self.idle_anchor_x = self.stasis_center_x
            self.idle_anchor_y = self.stasis_center_y

    def _update_stasis_bloom(self, dt: float, score: int) -> None:
        intensity = self._current_intensity(score)
        self.pattern_timer += dt
        if self.pattern_timer >= self.pattern_duration:
            self._finish_stasis_bloom(force_release=True)
            self._start_next_pattern()
            return

        if self.stasis_stage == "approach":
            if self.repositioning:
                self._update_reposition(dt)
                return
            self.stasis_stage = "burst"
            self.stasis_stage_timer = 0.0
            self.pattern_shot_timer = 0.0

        self.stasis_stage_timer += dt

        if self.stasis_stage == "burst":
            self.pattern_shot_timer += dt
            while self.pattern_shot_timer >= self.pattern_interval:
                self.pattern_shot_timer -= self.pattern_interval
                self._emit_stasis_burst(intensity)
            if self.stasis_stage_timer >= self._stasis_seconds("burst"):
                self._freeze_stasis_bullets()
                self._start_stasis_shockwave()
                self.stasis_stage = "hold"
                self.stasis_stage_timer = 0.0
            return

        if self.stasis_stage == "hold":
            if self.stasis_stage_timer >= self._stasis_seconds("hold"):
                self._release_stasis_bullets()
                self.stasis_stage = "release"
                self.stasis_stage_timer = 0.0
            return

        if self.stasis_stage == "release":
            if self.stasis_stage_timer >= self._stasis_seconds("release"):
                self.stasis_stage = "cooldown"
                self.stasis_stage_timer = 0.0
            return

        if self.stasis_stage == "cooldown":
            return

    def _finish_stasis_bloom(self, *, force_release: bool) -> None:
        if force_release:
            self._release_stasis_bullets()
        self._reset_stasis_state(clear_frozen=False)

    def _reset_stasis_state(self, *, clear_frozen: bool) -> None:
        self.stasis_active = False
        self.stasis_stage = "idle"
        self.stasis_stage_timer = 0.0
        self.stasis_shockwave_active = False
        self.stasis_shockwave_radius = 0.0
        if clear_frozen:
            for bullet in self.bullets:
                bullet.frozen = False
                bullet.release_vx = 0.0
                bullet.release_vy = 0.0
        self.stasis_frozen_indices.clear()

    def _stasis_seconds(self, stage: str) -> float:
        if stage == "burst":
            return self.stasis_burst_seconds
        duration_scale = max(0.92, min(1.10, float(self._profile["duration_scale"])))
        if stage == "hold":
            return self.stasis_hold_seconds * duration_scale
        if stage == "release":
            return self.stasis_release_seconds * duration_scale
        if stage == "cooldown":
            return self.stasis_cooldown_seconds * duration_scale
        return 0.0

    def _freeze_stasis_bullets(self) -> None:
        self.stasis_frozen_indices.clear()
        cx = self.boss_x
        cy = self.boss_y + self.boss_rect.height * 0.12
        speed_scale = float(self._profile["speed_scale"])
        for idx in self._active_indices:
            bullet = self.bullets[idx]
            radial_angle = math.degrees(math.atan2(bullet.y - cy, bullet.x - cx))
            noise_a = math.sin((idx + bullet.x * 0.013 + bullet.y * 0.017) * 12.9898 + 78.233)
            noise_b = math.cos((idx * 0.371 + bullet.x * 0.021 + bullet.y * 0.009) * 4.123 + 1.17)
            drift = noise_a * 47.0 + noise_b * 31.0
            target_angle = radial_angle + drift
            release_speed = (40.0 + (noise_b + 1.0) * 12.0) * speed_scale
            rad = math.radians(target_angle)
            bullet.release_vx = math.cos(rad) * release_speed
            bullet.release_vy = math.sin(rad) * release_speed
            bullet.vx = 0.0
            bullet.vy = 0.0
            bullet.frozen = True
            self.stasis_frozen_indices.append(idx)

    def _release_stasis_bullets(self) -> None:
        if not self.stasis_frozen_indices:
            return
        active_lookup = set(self._active_indices)
        for idx in self.stasis_frozen_indices:
            if idx not in active_lookup:
                continue
            bullet = self.bullets[idx]
            bullet.frozen = False
            bullet.vx = bullet.release_vx
            bullet.vy = bullet.release_vy
            bullet.angle = math.degrees(math.atan2(-bullet.vx, -bullet.vy))
        self.stasis_frozen_indices.clear()

    def _start_stasis_shockwave(self) -> None:
        self.stasis_shockwave_active = True
        self.stasis_shockwave_x = self.boss_x
        self.stasis_shockwave_y = self.boss_y + self.boss_rect.height * 0.12
        self.stasis_shockwave_radius = 6.0

    def _update_stasis_shockwave(self, dt: float) -> None:
        if not self.stasis_shockwave_active:
            return
        self.stasis_shockwave_radius += self.stasis_shockwave_speed * dt
        if self.stasis_shockwave_radius >= self.stasis_shockwave_max_radius:
            self.stasis_shockwave_active = False

    def _start_phase_transition(self, source_center: tuple[int, int] | None = None) -> None:
        self._finish_stasis_bloom(force_release=True)
        self.phase_transition_active = True
        self.phase_transition_stage = "shake"
        self.phase_transition_timer = 0.0
        self.phase_transition_from_x = self.boss_x
        self.phase_transition_from_y = self.boss_y
        self.phase_pending_break = False
        self.phase_pending_break_source = None
        self.repositioning = False
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self._start_phase_break_pulse(source_center)

    def _update_phase_transition(self, dt: float) -> None:
        if not self.phase_transition_active:
            return

        self.phase_transition_timer += dt
        if self.phase_transition_stage == "shake":
            if self.phase_transition_timer >= self.phase_transition_shake_seconds:
                self.phase_transition_stage = "return"
                self.phase_transition_timer = 0.0
                self.phase_transition_from_x = self.boss_x
                self.phase_transition_from_y = self.boss_y
            return

        if self.phase_transition_stage == "return":
            t = min(1.0, self.phase_transition_timer / max(1e-3, self.phase_transition_return_seconds))
            eased = t * t * (3.0 - 2.0 * t)
            self.boss_x = self.phase_transition_from_x + (self.boss_target_x - self.phase_transition_from_x) * eased
            self.boss_y = self.phase_transition_from_y + (self.boss_target_y - self.phase_transition_from_y) * eased
            self.idle_anchor_x = self.boss_x
            self.idle_anchor_y = self.boss_y
            if t >= 1.0:
                self.phase_transition_stage = "wait"
                self.phase_transition_timer = 0.0
                self.boss_x = self.boss_target_x
                self.boss_y = self.boss_target_y
                self.idle_anchor_x = self.boss_target_x
                self.idle_anchor_y = self.boss_target_y
            return

        if self.phase_transition_stage == "wait":
            if self.phase_transition_timer >= self.phase_transition_wait_seconds:
                self._advance_phase_after_transition()

    def _advance_phase_after_transition(self) -> None:
        self.phase = min(3, self.phase + 1)
        self.max_health = self._phase_max_health(self.phase)
        self.health = self.max_health
        self.phase_transition_active = False
        self.phase_transition_stage = "none"
        self.phase_transition_timer = 0.0
        self.waypoint_index = -1
        self.pattern_index = -1
        self.phase_elapsed_seconds = 0.0
        self.phase_patterns_seen.clear()
        self._start_next_pattern(reposition=False)

    def _start_final_defeat(self, source_center: tuple[int, int] | None = None) -> None:
        self._finish_stasis_bloom(force_release=False)
        self.health = 0.0
        self.phase_pending_break = False
        self.phase_pending_break_source = None
        self.phase_transition_active = False
        self.phase_transition_stage = "none"
        self.phase_transition_timer = 0.0
        self.repositioning = False
        self.pattern_timer = 0.0
        self.pattern_shot_timer = 0.0
        self.final_defeat_active = True
        self.final_defeat_stage = "pulse"
        self.final_defeat_timer = 0.0
        self.final_defeat_from_x = self.boss_x
        self.final_defeat_from_y = self.boss_y
        self._start_phase_break_pulse(source_center)

    def _update_final_defeat(self, dt: float) -> None:
        if not self.final_defeat_active:
            return
        self.final_defeat_timer += dt

        if self.final_defeat_stage == "pulse":
            if not self.phase_break_pulse_active and self.final_defeat_timer >= 0.18:
                self.final_defeat_stage = "shake"
                self.final_defeat_timer = 0.0
            return

        if self.final_defeat_stage == "shake":
            if self.final_defeat_timer >= self.final_defeat_shake_seconds:
                self.final_defeat_stage = "exit"
                self.final_defeat_timer = 0.0
                self.final_defeat_from_x = self.boss_x
                self.final_defeat_from_y = self.boss_y
            return

        if self.final_defeat_stage == "exit":
            t = min(1.0, self.final_defeat_timer / max(1e-3, self.final_defeat_exit_seconds))
            eased = t * t * (3.0 - 2.0 * t)
            self.boss_x = self.final_defeat_from_x + (self.final_defeat_to_x - self.final_defeat_from_x) * eased
            self.boss_y = self.final_defeat_from_y + (self.final_defeat_to_y - self.final_defeat_from_y) * eased
            if t >= 1.0:
                self._finalize_defeat()

    def _finalize_defeat(self) -> None:
        self.health = 0.0
        self.defeated = True
        self.final_defeat_active = False
        self.final_defeat_stage = "none"
        self.final_defeat_timer = 0.0
        self.phase_break_pulse_active = False
        self._reset_stasis_state(clear_frozen=True)
        self.state = self.STATE_INACTIVE
        self._clear_all_bullets()

    def _clear_all_bullets(self) -> None:
        self._active_indices.clear()
        self._free_indices = list(range(self.max_bullets - 1, -1, -1))
        self.stasis_frozen_indices.clear()

    def _start_phase_break_pulse(self, source_center: tuple[int, int] | None) -> None:
        if source_center is None:
            cx = self.window_width * 0.22
            cy = self.play_area_bottom * 0.5
        else:
            cx = float(source_center[0])
            cy = float(source_center[1])
        self.phase_break_pulse_active = True
        self.phase_break_pulse_x = cx
        self.phase_break_pulse_y = cy
        self.phase_break_pulse_radius = 8.0
        self.phase_break_pulse_prev_radius = 0.0

    def _update_phase_break_pulse(self, dt: float) -> None:
        if not self.phase_break_pulse_active:
            return
        self.phase_break_pulse_prev_radius = self.phase_break_pulse_radius
        self.phase_break_pulse_radius += self.phase_break_pulse_speed * dt
        inner = max(0.0, self.phase_break_pulse_prev_radius - self.phase_break_pulse_width * 0.5)
        outer = self.phase_break_pulse_radius + self.phase_break_pulse_width * 0.5
        inner_sq = inner * inner
        outer_sq = outer * outer
        survivors: list[int] = []
        for idx in self._active_indices:
            bullet = self.bullets[idx]
            dx = bullet.x - self.phase_break_pulse_x
            dy = bullet.y - self.phase_break_pulse_y
            dist_sq = dx * dx + dy * dy
            if inner_sq <= dist_sq <= outer_sq:
                self._free_indices.append(idx)
                continue
            survivors.append(idx)
        self._active_indices = survivors
        if self.phase_break_pulse_radius >= self.phase_break_pulse_max_radius:
            self.phase_break_pulse_active = False

    def _draw_phase_break_pulse(self, surface: pygame.Surface) -> None:
        if not self.phase_break_pulse_active:
            return
        progress = min(1.0, self.phase_break_pulse_radius / max(1.0, self.phase_break_pulse_max_radius))
        alpha = int(max(0.0, self.phase_break_pulse_base_alpha * (1.0 - progress)))
        if alpha <= 0:
            return
        pulse_layer = pygame.Surface((self.window_width, self.play_area_bottom), pygame.SRCALPHA)
        center = (int(round(self.phase_break_pulse_x)), int(round(self.phase_break_pulse_y)))
        radius = max(1, int(round(self.phase_break_pulse_radius)))
        width = max(2, int(round(self.phase_break_pulse_width)))
        pygame.draw.circle(pulse_layer, (255, 255, 255, alpha), center, radius, width)
        pygame.draw.circle(
            pulse_layer,
            (210, 240, 255, max(0, alpha - 70)),
            center,
            max(1, radius - width),
            1,
        )
        surface.blit(pulse_layer, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _draw_stasis_shockwave(self, surface: pygame.Surface) -> None:
        if not self.stasis_shockwave_active:
            return
        progress = min(1.0, self.stasis_shockwave_radius / max(1.0, self.stasis_shockwave_max_radius))
        alpha = int(max(0.0, self.stasis_shockwave_alpha * (1.0 - progress)))
        if alpha <= 0:
            return
        wave_layer = pygame.Surface((self.window_width, self.play_area_bottom), pygame.SRCALPHA)
        center = (int(round(self.stasis_shockwave_x)), int(round(self.stasis_shockwave_y)))
        radius = max(1, int(round(self.stasis_shockwave_radius)))
        width = 14
        pygame.draw.circle(wave_layer, (176, 182, 196, alpha), center, radius, width)
        pygame.draw.circle(wave_layer, (134, 140, 154, max(0, alpha - 52)), center, max(1, radius - 9), 1)
        surface.blit(wave_layer, (0, 0))

    def _emit_spiral_weave(self, intensity: float) -> None:
        arms = max(3, min(8, 3 + (1 if self.phase >= 2 else 0) + int(self._profile["count_add"])))
        speed = (170.0 + self.phase * 14.0 + intensity * 26.0) * float(self._profile["speed_scale"])
        self.spiral_angle += 14.0 + self.phase * 4.0
        step = 360.0 / float(arms)
        for idx in range(arms):
            angle = self.spiral_angle + idx * step
            self._spawn_by_angle(angle, speed=speed)
        if self.phase >= 2:
            self._spawn_by_angle(self.spiral_angle + 180.0, speed=speed * 0.90)

    def _emit_petal_fan(self, bird_rect: pygame.Rect, intensity: float) -> None:
        target_angle = self._angle_to_target(float(bird_rect.centerx), float(bird_rect.centery))
        spread = 74.0 - self.phase * 6.0
        bullets = max(4, 5 + self.phase + int(self._profile["count_add"]))
        speed = (208.0 + self.phase * 16.0 + intensity * 20.0) * float(self._profile["speed_scale"])
        if bullets <= 1:
            self._spawn_by_angle(target_angle, speed=speed)
            return
        side_bias = 10.0 * self.fan_flip
        for center_offset in (-16.0, 16.0):
            start = target_angle + center_offset + side_bias - spread * 0.5
            delta = spread / float(bullets - 1)
            for idx in range(bullets):
                angle = start + idx * delta
                scale = 0.95 if (idx % 2 == 0) else 1.02
                self._spawn_by_angle(angle, speed=speed * scale)
        self.fan_flip *= -1.0

    def _emit_curtain_wave(self, intensity: float) -> None:
        self.curtain_phase += 0.54
        center = 176.0 + math.sin(self.curtain_phase * 0.90) * 12.0
        spread = 50.0 + self.phase * 5.0
        bullets = max(3, 3 + self.phase + max(0, int(self._profile["count_add"])))
        speed = (140.0 + self.phase * 12.0 + intensity * 16.0) * float(self._profile["speed_scale"])
        start = center - spread * 0.5
        delta = spread / float(max(1, bullets - 1))
        mid = (bullets - 1) * 0.5
        for idx in range(bullets):
            angle = start + idx * delta
            y_offset = (idx - mid) * 7.0 + math.sin(self.curtain_phase + idx * 0.58) * 3.2
            self._spawn_by_angle(angle, speed=speed, y_offset=y_offset)

    def _emit_cross_burst(self, intensity: float) -> None:
        speed = (188.0 + self.phase * 20.0 + intensity * 22.0) * float(self._profile["speed_scale"])
        self.cross_angle += 10.0
        bases = [self.cross_angle, self.cross_angle + 90.0, self.cross_angle + 180.0, self.cross_angle + 270.0]
        if self.phase >= 2:
            bases.extend(
                [
                    self.cross_angle + 45.0,
                    self.cross_angle + 135.0,
                    self.cross_angle + 225.0,
                    self.cross_angle + 315.0,
                ]
            )
        for angle in bases:
            self._spawn_by_angle(angle, speed=speed)

    def _emit_ring_ripple(self, intensity: float) -> None:
        count = max(8, 10 + self.phase * 2 + int(self._profile["count_add"]))
        speed = (154.0 + self.phase * 12.0 + intensity * 20.0) * float(self._profile["speed_scale"])
        self.ring_angle += 11.0 + self.phase * 1.5
        step = 360.0 / float(count)
        for idx in range(count):
            angle = self.ring_angle + idx * step
            self._spawn_by_angle(angle, speed=speed)

    def _emit_sweep_stream(self, bird_rect: pygame.Rect, intensity: float) -> None:
        target = self._angle_to_target(float(bird_rect.centerx), float(bird_rect.centery))
        self.sweep_phase += 0.30 + self.phase * 0.05
        sweep = math.sin(self.sweep_phase) * (36.0 - self.phase * 2.6)
        base = target + sweep
        offsets = (-14.0, -5.0, 5.0, 14.0)
        if self.phase >= 3:
            offsets = (-20.0, -12.0, -4.0, 4.0, 12.0, 20.0)

        # Keep the sweep stream away from the player's current lane.
        closest_offset = min(abs(offset) for offset in offsets)
        player_safe_gap = 20.0
        required_gap = player_safe_gap + closest_offset
        delta = ((base - target + 180.0) % 360.0) - 180.0
        if abs(delta) < required_gap:
            direction = 1.0 if sweep >= 0.0 else -1.0
            base = target + direction * required_gap

        speed = (212.0 + self.phase * 14.0 + intensity * 20.0) * float(self._profile["speed_scale"])
        for offset in offsets:
            scale = 1.0 if abs(offset) <= 12.0 else 0.92
            self._spawn_by_angle(base + offset, speed=speed * scale)

    def _emit_lance_volley(self, bird_rect: pygame.Rect, intensity: float) -> None:
        base = self._angle_to_target(float(bird_rect.centerx), float(bird_rect.centery))
        speed = (266.0 + self.phase * 18.0 + intensity * 30.0) * float(self._profile["speed_scale"])
        self._spawn_by_angle(base, speed=speed * 1.04)
        self._spawn_by_angle(base - 6.0, speed=speed)
        self._spawn_by_angle(base + 6.0, speed=speed)
        self._spawn_by_angle(base - 16.0, speed=speed * 0.90)
        self._spawn_by_angle(base + 16.0, speed=speed * 0.90)
        if self.phase >= 3:
            self._spawn_by_angle(base - 28.0, speed=speed * 0.84)
            self._spawn_by_angle(base + 28.0, speed=speed * 0.84)

    def _emit_stasis_burst(self, intensity: float) -> None:
        speed_scale = float(self._profile["speed_scale"])
        speed = (164.0 + intensity * 18.0) * speed_scale
        self.stasis_ring_angle += 8.0
        swing_primary = math.sin(self.stasis_stage_timer * 2.20) * 46.0
        swing_secondary = math.sin(self.stasis_stage_timer * 2.20 + math.pi * 0.5) * 26.0
        base = self.stasis_ring_angle
        cross_angles = (0.0, 90.0, 180.0, 270.0)
        diag_angles = (45.0, 135.0, 225.0, 315.0)
        for angle in cross_angles:
            self._spawn_by_angle(base + angle, speed=speed, y_offset=swing_primary)
        self._spawn_by_angle(base + 0.0, speed=speed * 0.90, y_offset=-swing_primary * 0.78)
        self._spawn_by_angle(base + 180.0, speed=speed * 0.90, y_offset=-swing_primary * 0.78)
        for angle in diag_angles:
            self._spawn_by_angle(base + angle, speed=speed * 0.84, y_offset=swing_secondary)
        side_bias = 24.0 if self.fan_flip > 0 else -24.0
        self._spawn_by_angle(base + 90.0 + side_bias, speed=speed * 0.78, y_offset=-swing_secondary)
        self._spawn_by_angle(base + 270.0 - side_bias, speed=speed * 0.78, y_offset=swing_secondary)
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
        bullet.frozen = False
        bullet.release_vx = 0.0
        bullet.release_vy = 0.0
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
            if not bullet.frozen:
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
        if self.phase_transition_active and self.phase_transition_stage == "shake":
            progress = min(1.0, self.phase_transition_timer / max(1e-3, self.phase_transition_shake_seconds))
            amplitude = int(round((1.0 - progress) * 9.0))
            if amplitude > 0:
                center_x += self._rng.randint(-amplitude, amplitude)
                center_y += self._rng.randint(-amplitude, amplitude)
        if self.final_defeat_active and self.final_defeat_stage == "shake":
            progress = min(1.0, self.final_defeat_timer / max(1e-3, self.final_defeat_shake_seconds))
            amplitude = int(round((1.0 - progress) * 11.0))
            if amplitude > 0:
                center_x += self._rng.randint(-amplitude, amplitude)
                center_y += self._rng.randint(-amplitude, amplitude)
        aura_radius = 56 if self.state == self.STATE_FIRING else 44
        aura_alpha = 46 if self.state == self.STATE_FIRING else 28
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
            frame = self._rotated_bullet_frame(bullet.sprite_index, bullet.angle, frozen=bullet.frozen)
            rect = frame.get_rect(center=(int(round(bullet.x)), int(round(bullet.y))))
            surface.blit(frame, rect)

    def _rotated_bullet_frame(self, sprite_index: int, angle: float, *, frozen: bool = False) -> pygame.Surface:
        quantized = int(round(angle / self._rotation_step)) * self._rotation_step
        key = (sprite_index, quantized)
        cache = self._frozen_rotation_cache if frozen else self._rotation_cache
        cached = cache.get(key)
        if cached is not None:
            return cached
        base = self.bullet_frames[sprite_index % len(self.bullet_frames)]
        rotated = pygame.transform.rotate(base, quantized).convert_alpha()
        if frozen:
            frozen_frame = rotated.copy()
            frozen_frame.fill((136, 136, 136, 220), special_flags=pygame.BLEND_RGBA_MULT)
            cache[key] = frozen_frame
            return frozen_frame
        cache[key] = rotated
        return rotated

    def _angle_to_target(self, target_x: float, target_y: float) -> float:
        dx = target_x - self.boss_x
        dy = target_y - self.boss_y
        return math.degrees(math.atan2(dy, dx))

    def _build_waypoints_map(self) -> dict[int, list[tuple[float, float]]]:
        return {
            1: self._waypoints_from_percent(((0.79, 0.24), (0.84, 0.33), (0.72, 0.29), (0.82, 0.22))),
            2: self._waypoints_from_percent(((0.70, 0.22), (0.82, 0.26), (0.76, 0.42), (0.66, 0.34), (0.84, 0.38))),
            3: self._waypoints_from_percent(((0.64, 0.18), (0.86, 0.22), (0.74, 0.32), (0.62, 0.46), (0.82, 0.52), (0.70, 0.58))),
        }

    def _waypoints_from_percent(self, points: tuple[tuple[float, float], ...]) -> list[tuple[float, float]]:
        out: list[tuple[float, float]] = []
        for px, py in points:
            out.append((self.window_width * px, self.play_area_bottom * py))
        return out

    def _select_next_waypoint(self) -> tuple[float, float]:
        waypoints = self.phase_waypoints.get(self.phase, self.phase_waypoints[1])
        if not waypoints:
            return self.boss_target_x, self.boss_target_y
        self.waypoint_index = (self.waypoint_index + 1) % len(waypoints)
        return waypoints[self.waypoint_index]

    def _next_sprite_index(self) -> int:
        if not self.bullet_frames:
            return 0
        idx = self._color_cycle_index % len(self.bullet_frames)
        self._color_cycle_index += 1
        return idx

    def _apply_difficulty(self, difficulty: str) -> None:
        if difficulty not in DIFFICULTY_LEVELS:
            difficulty = DIFFICULTY_NORMAL
        if difficulty == self.difficulty:
            return
        old_ratio = self.health_ratio
        self.difficulty = difficulty
        self._profile = self._difficulty_profile(difficulty)
        self.phase_health = tuple(self._profile["phase_health"])
        self.damage_per_pipe = float(self._profile["damage_per_pipe"])
        if not self.is_active:
            self.max_health = self._phase_max_health(1)
            self.health = self.max_health
            return
        if self.defeated:
            self.max_health = self._phase_max_health(self.phase)
            self.health = 0.0
            return
        self.max_health = self._phase_max_health(self.phase)
        self.health = max(1.0, self.max_health * old_ratio)

    def _difficulty_profile(self, difficulty: str) -> dict[str, float | int]:
        profiles: dict[str, dict[str, float | int]] = {
            DIFFICULTY_EASY: {
                "phase_health": (130, 150, 170),
                "damage_per_pipe": 7,
                "speed_scale": 0.84,
                "interval_scale": 1.22,
                "count_add": -1,
                "duration_scale": 1.15,
                "reposition_duration_scale": 1.14,
            },
            DIFFICULTY_NORMAL: {
                "phase_health": (170, 180, 250),
                "damage_per_pipe": 6,
                "speed_scale": 1.00,
                "interval_scale": 1.00,
                "count_add": 0,
                "duration_scale": 1.00,
                "reposition_duration_scale": 1.00,
            },
            DIFFICULTY_HARD: {
                "phase_health": (170, 210, 300),
                "damage_per_pipe": 5,
                "speed_scale": 1.12,
                "interval_scale": 0.88,
                "count_add": 1,
                "duration_scale": 0.92,
                "reposition_duration_scale": 0.88,
            },
            DIFFICULTY_LUNATIC: {
                "phase_health": (200, 240, 380),
                "damage_per_pipe": 4,
                "speed_scale": 1.24,
                "interval_scale": 0.76,
                "count_add": 2,
                "duration_scale": 0.86,
                "reposition_duration_scale": 0.76,
            },
        }
        return profiles.get(difficulty, profiles[DIFFICULTY_NORMAL])

    def _current_intensity(self, score: int) -> float:
        phase_base = 0.20 + (self.phase - 1) * 0.33
        score_extra = min(0.20, max(0.0, (score - self.trigger_score) / 120.0))
        return max(0.0, min(1.0, phase_base + score_extra))

    def _pattern_duration(self, pattern: str) -> float:
        base = self.pattern_base_duration.get(pattern, 5.0)
        if pattern == "stasis_bloom":
            approach = (1.05 + self.phase * 0.07) * float(self._profile["reposition_duration_scale"]) * 1.16
            total = (
                approach
                + self._stasis_seconds("burst")
                + self._stasis_seconds("hold")
                + self._stasis_seconds("release")
                + self._stasis_seconds("cooldown")
                + 0.36
            )
            scaled = base * max(0.92, float(self._profile["duration_scale"]))
            return max(total, scaled)
        return max(3.8, base * float(self._profile["duration_scale"]))

    def _pattern_interval(self, pattern: str) -> float:
        base = self.pattern_base_interval.get(pattern, 0.2)
        interval = base * float(self._profile["interval_scale"])
        if self.phase == 2:
            interval *= 0.92
        elif self.phase == 3:
            interval *= 0.84
        return max(0.10, interval)

    def _phase_min_seconds(self) -> float:
        base_map = {1: 15.0, 2: 20.0, 3: 24.0}
        base = base_map.get(self.phase, 18.0)
        return base * max(0.80, float(self._profile["duration_scale"]))

    def _phase_break_ready(self) -> bool:
        sequence = self.phase_pattern_cycle.get(self.phase, self.phase_pattern_cycle[1])
        shown_all = all(name in self.phase_patterns_seen for name in sequence)
        return shown_all and self.phase_elapsed_seconds >= self._phase_min_seconds()

    def _phase_max_health(self, phase: int) -> float:
        phase = max(1, min(3, int(phase)))
        return float(self.phase_health[phase - 1])

    def _defeat(self) -> None:
        self.health = 0.0
        self.defeated = True
        self.phase_transition_active = False
        self.phase_transition_stage = "none"
        self.phase_transition_timer = 0.0
        self.phase_break_pulse_active = False
        self._reset_stasis_state(clear_frozen=True)
        self.state = self.STATE_INACTIVE
        self._clear_all_bullets()
