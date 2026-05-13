from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    radius: float
    radius_velocity: float
    gravity: float
    color: tuple[int, int, int]
    alpha: float


class ParticleSystem:
    """Simple circle particle system with optional additive blending."""

    def __init__(self, size: tuple[int, int], max_particles: int = 2400, seed: int | None = None) -> None:
        self.width = int(size[0])
        self.height = int(size[1])
        self.max_particles = max(64, int(max_particles))
        self.particles: list[Particle] = []
        self._rng = random.Random(seed)
        self._layer = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

    def resize(self, size: tuple[int, int]) -> None:
        self.width = int(size[0])
        self.height = int(size[1])
        self._layer = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

    def clear(self) -> None:
        self.particles.clear()

    def emit(
        self,
        x: float,
        y: float,
        count: int,
        *,
        speed_range: tuple[float, float],
        angle_range: tuple[float, float],
        life_range: tuple[float, float],
        radius_range: tuple[float, float],
        color: tuple[int, int, int],
        alpha_range: tuple[float, float] = (120.0, 220.0),
        gravity: float = 0.0,
        radius_velocity_range: tuple[float, float] = (-16.0, -5.0),
    ) -> None:
        remaining = self.max_particles - len(self.particles)
        if remaining <= 0 or count <= 0:
            return
        total = min(int(count), remaining)

        speed_min, speed_max = speed_range
        angle_min, angle_max = angle_range
        life_min, life_max = life_range
        radius_min, radius_max = radius_range
        alpha_min, alpha_max = alpha_range
        rv_min, rv_max = radius_velocity_range

        for _ in range(total):
            speed = self._rng.uniform(speed_min, speed_max)
            angle = self._rng.uniform(angle_min, angle_max)
            lifetime = max(0.05, self._rng.uniform(life_min, life_max))
            self.particles.append(
                Particle(
                    x=float(x),
                    y=float(y),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    life=lifetime,
                    max_life=lifetime,
                    radius=max(0.8, self._rng.uniform(radius_min, radius_max)),
                    radius_velocity=self._rng.uniform(rv_min, rv_max),
                    gravity=float(gravity),
                    color=color,
                    alpha=self._rng.uniform(alpha_min, alpha_max),
                )
            )

    def update(self, dt: float) -> None:
        if not self.particles:
            return

        survivors: list[Particle] = []
        for particle in self.particles:
            particle.life -= dt
            if particle.life <= 0.0:
                continue
            particle.vy += particle.gravity * dt
            particle.x += particle.vx * dt
            particle.y += particle.vy * dt
            particle.radius += particle.radius_velocity * dt
            if particle.radius <= 0.2:
                continue
            if particle.x < -40 or particle.x > self.width + 40 or particle.y < -40 or particle.y > self.height + 40:
                continue
            survivors.append(particle)
        self.particles = survivors

    def draw(self, surface: pygame.Surface, *, additive: bool = True) -> None:
        if not self.particles:
            return

        if self._layer.get_size() != surface.get_size():
            self._layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)

        self._layer.fill((0, 0, 0, 0))
        for particle in self.particles:
            life_ratio = max(0.0, min(1.0, particle.life / particle.max_life))
            alpha = int(max(0.0, min(255.0, particle.alpha * life_ratio)))
            radius = max(1, int(round(particle.radius)))
            pygame.draw.circle(
                self._layer,
                (particle.color[0], particle.color[1], particle.color[2], alpha),
                (int(round(particle.x)), int(round(particle.y))),
                radius,
            )

        if additive:
            surface.blit(self._layer, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        else:
            surface.blit(self._layer, (0, 0))
