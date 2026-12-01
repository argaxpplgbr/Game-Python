"""Utilitas tampilan bersama untuk semua game (hanya pygame + stdlib)."""

import math
import random

import pygame

FONT_STACK = "segoeui,helveticaneue,arial,dejavusans,liberationsans"


def font(size, bold=False):
    return pygame.font.SysFont(FONT_STACK, size, bold=bold)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1[:3], c2[:3]))


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def vertical_gradient(size, top, bottom):
    """Buat surface gradien vertikal (dibuat sekali, lalu di-blit)."""
    width, height = size
    surface = pygame.Surface(size).convert()
    for y in range(height):
        pygame.draw.line(surface, mix(top, bottom, y / max(1, height - 1)), (0, y), (width, y))
    return surface


_GLOW_CACHE = {}


def glow(surface, center, radius, color, alpha=90):
    """Lingkaran cahaya lembut (hasil render di-cache supaya ringan)."""
    key = (radius, tuple(color[:3]), alpha)
    layer = _GLOW_CACHE.get(key)
    if layer is None:
        size = radius * 2
        layer = pygame.Surface((size, size), pygame.SRCALPHA)
        for r in range(radius, 0, -max(1, radius // 12)):
            a = int(alpha * (1 - r / radius) ** 1.6)
            pygame.draw.circle(layer, (*color[:3], a), (radius, radius), r)
        if len(_GLOW_CACHE) > 200:
            _GLOW_CACHE.clear()
        _GLOW_CACHE[key] = layer
    surface.blit(layer, (int(center[0]) - radius, int(center[1]) - radius))


def shadowed_rect(surface, rect, color, radius=16, shadow=8, border=None, border_width=2):
    rect = pygame.Rect(rect)
    layer = pygame.Surface((rect.w + shadow * 4, rect.h + shadow * 4), pygame.SRCALPHA)
    for i in range(shadow, 0, -1):
        pygame.draw.rect(layer, (0, 0, 0, 12), (shadow * 2 - i, shadow * 2 - i + shadow // 2,
                                                  rect.w + i * 2, rect.h + i * 2), border_radius=radius + i)
    surface.blit(layer, (rect.x - shadow * 2, rect.y - shadow * 2))
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surface, border, rect, border_width, border_radius=radius)


def draw_text(surface, fnt, message, pos, color, anchor="topleft", shadow=False):
    image = fnt.render(message, True, color)
    rect = image.get_rect(**{anchor: pos})
    if shadow:
        surface.blit(fnt.render(message, True, (0, 0, 0)), rect.move(2, 2))
    surface.blit(image, rect)
    return rect


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size", "gravity")

    def __init__(self, x, y, vx, vy, life, color, size=4, gravity=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color, self.size, self.gravity = color, size, gravity


class ParticleSystem:
    def __init__(self):
        self.items = []

    def burst(self, x, y, color, count=24, speed=220, life=0.9, size=5, gravity=260):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            velocity = random.uniform(speed * 0.3, speed)
            self.items.append(Particle(x, y, math.cos(angle) * velocity, math.sin(angle) * velocity,
                                       random.uniform(life * 0.5, life), color, random.uniform(2, size), gravity))

    def float_text(self, x, y, message, color, fnt):
        self.items.append((x, y, message, color, fnt, 1.1))

    def update(self, dt):
        alive = []
        for item in self.items:
            if isinstance(item, tuple):
                x, y, message, color, fnt, life = item
                life -= dt
                if life > 0:
                    alive.append((x, y - 38 * dt, message, color, fnt, life))
                continue
            item.life -= dt
            if item.life > 0:
                item.vy += item.gravity * dt
                item.x += item.vx * dt
                item.y += item.vy * dt
                alive.append(item)
        self.items = alive

    def draw(self, surface):
        for item in self.items:
            if isinstance(item, tuple):
                x, y, message, color, fnt, life = item
                image = fnt.render(message, True, color)
                image.set_alpha(int(255 * min(1, life / 0.5)))
                surface.blit(image, image.get_rect(center=(int(x), int(y))))
                continue
            fade = item.life / item.max_life
            size = max(1, int(item.size * fade))
            layer = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
            pygame.draw.circle(layer, (*item.color[:3], int(230 * fade)), (size, size), size)
            surface.blit(layer, (int(item.x) - size, int(item.y) - size))


class Button:
    """Tombol dengan animasi hover halus."""

    def __init__(self, rect, label, color=(71, 205, 218), text_color=(12, 18, 31)):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.color = color
        self.text_color = text_color
        self.hover = 0.0
        self.press = 0.0
        self.enabled = True

    def update(self, dt, mouse):
        target = 1.0 if self.enabled and self.rect.collidepoint(mouse) else 0.0
        self.hover += (target - self.hover) * min(1, dt * 14)
        self.press = max(0.0, self.press - dt * 6)

    def click(self, pos):
        if self.enabled and self.rect.collidepoint(pos):
            self.press = 1.0
            return True
        return False

    def draw(self, surface, fnt, selected=False):
        rect = self.rect.inflate(int(self.hover * 6 - self.press * 6), int(self.hover * 4 - self.press * 4))
        base = (38, 52, 78)
        if not self.enabled:
            fill, ink = (30, 38, 54), (95, 108, 130)
        elif selected:
            fill, ink = self.color, self.text_color
        else:
            fill, ink = mix(base, self.color, self.hover * 0.85), mix((235, 242, 252), self.text_color, self.hover)
        pygame.draw.rect(surface, fill, rect, border_radius=12)
        if selected or self.hover > 0.05:
            pygame.draw.rect(surface, mix(fill, (255, 255, 255), 0.35), rect, 2, border_radius=12)
        draw_text(surface, fnt, self.label, rect.center, ink, "center")
