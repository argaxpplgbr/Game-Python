"""SPBU Tycoon - simulasi pengelolaan SPBU bergaya isometric 2D.

Logika simulasi ada di spbu_core.py. File ini hanya mengurus tampilan, input, dan efek.
"""

import math
import random

import pygame

from spbu_core import (BASE_PRICES, CALL_COST, FUEL_TYPES, LENGTH, MAX_PUMPS, PUMP_Y, RESTOCK_LITERS, ROAD_Y,
                       TANK_UPGRADE_PRICE, TARGET_BALANCE, TOW_TIME, VEHICLES, SPBUSim)
from ui import Button, ParticleSystem, draw_text, font, glow, mix, vertical_gradient

WIDTH, HEIGHT = 1180, 760
TOP, BOTTOM = 96, 690
PANEL_X = 908
OX, OY, KX, KY = 395, 190, 20, 10

SKY_TOP, SKY_BOTTOM = (22, 40, 66), (44, 78, 96)
WHITE = (239, 245, 250)
MUTED = (155, 174, 192)
CYAN = (71, 205, 218)
GOLD = (255, 194, 86)
GREEN = (89, 211, 151)
RED = (239, 105, 116)
PANEL = (21, 31, 48)
CARD = (29, 42, 63)
FUEL_COLORS = {"Pertalite": (96, 204, 128), "Pertamax": (84, 160, 255), "Solar": (255, 190, 70)}
DIMENSIONS = {"Motor": (LENGTH["Motor"], 0.42, 11), "Mobil": (LENGTH["Mobil"], 0.82, 15),
              "Bus": (LENGTH["Bus"], 1.05, 25), "Truk": (LENGTH["Truk"], 1.05, 23)}
GLASS, GLASS_DARK = (86, 122, 150), (38, 56, 76)
TARPS = ((52, 110, 168), (60, 140, 90), (205, 112, 48))  # terpal truk


def P(x, y, z=0.0):
    """Proyeksi dunia (tile) ke layar isometric."""
    return (OX + (x - y) * KX, OY + (x + y) * KY - z)


def shade(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color[:3])


def rp(value):
    return f"Rp{int(value):,}".replace(",", ".")


def short_rp(value):
    value = abs(value)
    if value >= 1_000_000:
        text = f"{value / 1_000_000:.1f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"Rp{text} jt"
    return f"Rp{int(value / 1000)} rb"


def box_faces(x, y, w, d, h, z0=0.0):
    a, b, c, dd = P(x, y, z0), P(x + w, y, z0), P(x + w, y + d, z0), P(x, y + d, z0)

    def up(p):
        return (p[0], p[1] - h)

    top = [up(a), up(b), up(c), up(dd)]
    left = [dd, c, up(c), up(dd)]
    right = [b, c, up(c), up(b)]
    return top, left, right


def draw_box(surface, x, y, w, d, h, top, left, right, z0=0.0, outline=None):
    t, l, r = box_faces(x, y, w, d, h, z0)
    pygame.draw.polygon(surface, left, l)
    pygame.draw.polygon(surface, right, r)
    pygame.draw.polygon(surface, top, t)
    if outline:
        for face in (t, l, r):
            pygame.draw.polygon(surface, outline, face, 1)
    return t, l, r


def quad_point(quad, u, v):
    bottom = (quad[0][0] + (quad[1][0] - quad[0][0]) * u, quad[0][1] + (quad[1][1] - quad[0][1]) * u)
    top = (quad[3][0] + (quad[2][0] - quad[3][0]) * u, quad[3][1] + (quad[2][1] - quad[3][1]) * u)
    return (bottom[0] + (top[0] - bottom[0]) * v, bottom[1] + (top[1] - bottom[1]) * v)


def quad_sub(quad, u0, u1, v0, v1):
    return [quad_point(quad, u0, v0), quad_point(quad, u1, v0), quad_point(quad, u1, v1), quad_point(quad, u0, v1)]


def ground(surface, color, x0, y0, x1, y1, z=0.0):
    pygame.draw.polygon(surface, color, [P(x0, y0, z), P(x1, y0, z), P(x1, y1, z), P(x0, y1, z)])


def star_points(cx, cy, outer, inner):
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else inner
        angle = -math.pi / 2 + i * math.pi / 5
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


def darkness(hour):
    if 7 <= hour < 17:
        return 0.0
    if 17 <= hour < 20:
        return 0.6 * (hour - 17) / 3
    if hour >= 20 or hour < 5:
        return 0.6
    return 0.6 * (1 - (hour - 5) / 2)


class ActionButton(Button):
    def __init__(self, rect, label, color=CYAN):
        super().__init__(rect, label, color)
        self.sub = ""

    def draw_action(self, surface, f_main, f_sub, active=False):
        rect = self.rect.inflate(int(self.hover * 4 - self.press * 4), int(self.hover * 3 - self.press * 3))
        if not self.enabled:
            fill, ink, sub = (28, 37, 54), (100, 112, 132), (80, 92, 112)
        elif active:
            fill, ink, sub = self.color, (12, 22, 32), (22, 50, 58)
        else:
            fill = mix((40, 55, 80), self.color, self.hover * 0.9)
            ink = mix(WHITE, (12, 22, 32), self.hover)
            sub = mix(MUTED, (22, 50, 58), self.hover)
        pygame.draw.rect(surface, fill, rect, border_radius=11)
        draw_text(surface, f_main, self.label, (rect.centerx, rect.y + 14), ink, "center")
        draw_text(surface, f_sub, self.sub, (rect.centerx, rect.y + 31), sub, "center")


class SPBUTycoon:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("SPBU Tycoon")
        self.clock = pygame.time.Clock()
        self.f_tiny = font(12)
        self.f_small = font(14)
        self.f_body = font(16)
        self.f_bold = font(16, True)
        self.f_value = font(21, True)
        self.f_big = font(30, True)
        self.sim = SPBUSim()
        self.particles = ParticleSystem()
        self.time = 0.0
        self.sky = vertical_gradient((WIDTH, HEIGHT), SKY_TOP, SKY_BOTTOM)
        self.night = pygame.Surface((PANEL_X, BOTTOM - TOP))
        self.night.fill((6, 12, 38))
        self.windows = []
        self.lamps = []
        self.static = self.build_static()
        self.rain = [[random.uniform(0, PANEL_X), random.uniform(TOP, BOTTOM), random.uniform(0.7, 1.2)] for _ in range(110)]
        self.report = None
        self.report_age = 99.0
        self.banner = None
        self.banner_age = 99.0
        self.notice = None
        self.notice_age = 99.0
        self.flash = 0.0
        self.running = True
        self.build_controls()

    # ---------- kontrol ----------
    def build_controls(self):
        x = 24
        self.speed_buttons = [Button((x, 700, 78, 34), "JEDA", GOLD)]
        for index, speed in enumerate((1, 2, 4)):
            self.speed_buttons.append(Button((x + 88 + index * 56, 700, 48, 34), f"{speed}x", CYAN))
        self.call_button = ActionButton((0, 0, 134, 52), "TELEPON 112", RED)
        self.call_button.enabled = False
        left = PANEL_X + 14
        self.actions = {
            "buy": ActionButton((left, 454, 110, 44), "Beli 1.000 L", GREEN),
            "tank": ActionButton((left + 118, 454, 110, 44), "Upgrade Tangki", CYAN),
            "pump": ActionButton((left, 506, 110, 44), "Tambah Pompa", GOLD),
            "auto": ActionButton((left + 118, 506, 110, 44), "Auto-restock", (255, 140, 100)),
        }

    def card_rect(self, index):
        return pygame.Rect(PANEL_X + 14, 134 + index * 104, 228, 96)

    def price_buttons(self, index):
        card = self.card_rect(index)
        return (pygame.Rect(card.right - 66, card.y + 9, 27, 25), pygame.Rect(card.right - 34, card.y + 9, 27, 25))

    # ---------- scene statis ----------
    def build_static(self):
        surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        # pulau (slab) dengan ketebalan
        x0, y0, x1, y1 = -3.0, -1.0, 26.5, 20.0
        slab = [P(x0, y1, 0), P(x1, y1, 0), P(x1, y1, -22), P(x0, y1, -22)]
        pygame.draw.polygon(surface, (24, 44, 46), [P(x0, y1), P(x1, y1), P(x1, y1, -22), P(x0, y1, -22)])
        pygame.draw.polygon(surface, (18, 34, 38), [P(x1, y0), P(x1, y1), P(x1, y1, -22), P(x1, y0, -22)])
        ground(surface, (58, 112, 88), x0, y0, x1, y1)
        for i in range(0, 30, 2):  # corak rumput berselang
            ground(surface, (62, 118, 92), x0 + i, y0, min(x1, x0 + i + 1), y1)
        # jalan
        ground(surface, (62, 70, 80), x0, 14.6, x1, 17.6)
        ground(surface, (170, 176, 176), x0, 14.1, x1, 14.6)
        ground(surface, (170, 176, 176), x0, 17.6, x1, 18.1)
        ground(surface, (52, 59, 68), x0, 14.6, x1, 15.0)
        x = x0 + 0.5
        while x < x1 - 1:
            ground(surface, (226, 208, 140), x, 15.96, x + 1.3, 16.08)
            x += 2.6
        # area SPBU
        ground(surface, (96, 104, 110), 2.2, 5.5, 23.2, 14.1)
        ground(surface, (114, 122, 126), 2.2, 5.5, 23.2, 5.8)
        for lx in (2.2, 23.2):
            ground(surface, (230, 188, 80), lx - 0.06, 5.5, lx + 0.06, 14.1)
        # gedung latar
        buildings = [(0.0, 0.5, 2.6, 2.6, 78, (90, 108, 140)), (3.2, 0.8, 2.4, 2.4, 110, (100, 120, 150)),
                     (6.4, 0.3, 3.0, 2.8, 64, (120, 104, 140)), (10.2, 0.6, 2.6, 2.4, 130, (82, 112, 134)),
                     (13.4, 0.3, 3.2, 2.8, 86, (140, 112, 112)), (17.2, 0.7, 2.6, 2.6, 102, (96, 124, 146)),
                     (20.4, 0.4, 3.0, 2.6, 72, (118, 126, 150))]
        self.windows = []
        for bx, by, bw, bd, bh, color in buildings:
            t, l, r = draw_box(surface, bx, by, bw, bd, bh, shade(color, 1.18), shade(color, 0.92), shade(color, 0.7))
            for face, base in ((l, 0.95), (r, 0.7)):
                cols, rows = 3, max(2, bh // 26)
                for c in range(cols):
                    for rr in range(rows):
                        quad = quad_sub(face, 0.12 + c * 0.29, 0.12 + c * 0.29 + 0.18,
                                        0.1 + rr / rows * 0.82, 0.1 + rr / rows * 0.82 + 0.45 / rows)
                        pygame.draw.polygon(surface, (34, 52, 72), quad)
                        if random.random() < 0.6:
                            self.windows.append(quad)
        # pohon dan lampu jalan
        for tx, ty in [(-1.2, 4.5), (-1.4, 8), (-1.0, 11.5), (24.8, 7), (25.2, 10.5), (24.7, 13), (1.0, 19.4),
                       (6.5, 19.6), (12.5, 19.2), (18.5, 19.6), (23.5, 19.2), (0.4, 5.0), (23.9, 5.0)]:
            self.tree(surface, tx, ty)
        self.lamps = []
        for lx in (0.5, 6.5, 12.5, 18.5, 24.5):
            base, headtop = P(lx, 18.0), P(lx, 18.0, 62)
            pygame.draw.line(surface, (36, 44, 54), base, headtop, 4)
            pygame.draw.line(surface, (36, 44, 54), headtop, (headtop[0] + 11, headtop[1] + 5), 3)
            pygame.draw.circle(surface, (250, 232, 170), (headtop[0] + 11, headtop[1] + 6), 4)
            self.lamps.append((headtop[0] + 11, headtop[1] + 8))
        return surface.convert_alpha()

    @staticmethod
    def tree(surface, x, y):
        base = P(x, y)
        pygame.draw.ellipse(surface, (30, 70, 58), (base[0] - 16, base[1] - 5, 34, 14))
        pygame.draw.line(surface, (92, 66, 48), base, (base[0], base[1] - 22), 5)
        for dx, dy, r, c in ((0, -34, 16, (46, 128, 92)), (-9, -26, 11, (38, 112, 84)), (9, -27, 11, (60, 148, 100))):
            pygame.draw.circle(surface, c, (base[0] + dx, base[1] + dy), r)

    # ---------- gambar objek dinamis ----------
    def draw_pillar(self, x):
        bottom, top = P(x, 7.9), P(x, 7.9, 84)
        pygame.draw.line(self.screen, (206, 213, 220), bottom, top, 7)
        pygame.draw.line(self.screen, (160, 170, 180), (bottom[0] + 3, bottom[1]), (top[0] + 3, top[1]), 2)

    def draw_pump(self, pump):
        px = pump.x
        draw_box(self.screen, px - 0.95, 8.35, 1.9, 1.45, 4, (152, 160, 166), (122, 130, 136), (98, 106, 112))
        top, left, right = draw_box(self.screen, px - 0.45, 8.6, 0.9, 0.8, 34, (246, 248, 249), (224, 230, 234),
                                    (188, 196, 202), z0=4)
        pygame.draw.polygon(self.screen, (28, 142, 166), quad_sub(left, 0.12, 0.88, 0.5, 0.88))
        pygame.draw.polygon(self.screen, (40, 52, 66), quad_sub(right, 0.2, 0.8, 0.18, 0.46))
        number = self.f_tiny.render(str(pump.index + 1), True, WHITE)
        center = quad_point(left, 0.5, 0.69)
        self.screen.blit(number, number.get_rect(center=(int(center[0]), int(center[1]))))
        lamp = (255, 190, 70) if pump.busy and int(self.time * 4) % 2 == 0 else (255, 150, 60) if pump.busy else (80, 220, 140)
        if pump.blocked:
            lamp = (235, 70, 70) if int(self.time * 4) % 2 == 0 else (120, 30, 30)
        pygame.draw.polygon(self.screen, lamp, quad_sub(right, 0.3, 0.7, 0.62, 0.78))

    def draw_hose(self, pump, vehicle):
        start = P(pump.x + 0.45, 9.0, 24)
        end = P(vehicle.x, vehicle.y - 0.25, 10)
        mid = ((start[0] + end[0]) / 2, max(start[1], end[1]) + 14)
        points = [(((1 - t) ** 2) * start[0] + 2 * (1 - t) * t * mid[0] + t * t * end[0],
                   ((1 - t) ** 2) * start[1] + 2 * (1 - t) * t * mid[1] + t * t * end[1]) for t in (i / 8 for i in range(9))]
        pygame.draw.lines(self.screen, (28, 34, 40), False, points, 3)

    def draw_vehicle(self, v, lights):
        length, width, height = DIMENSIONS[v.kind]
        horizontal = abs(v.dir[0]) >= abs(v.dir[1])
        sign = 1 if (v.dir[0] if horizontal else v.dir[1]) >= 0 else -1
        axis = (sign, 0) if horizontal else (0, sign)
        front_visible = sign > 0  # sisi ujung yang terlihat kamera adalah depan jika bergerak ke sumbu positif
        base = v.color

        def at(t):  # titik pada sumbu panjang kendaraan, t > 0 ke arah depan
            return v.x + axis[0] * t, v.y + axis[1] * t

        def box(t, ln, wd, h, top, left, right, z0=0.0):
            cx, cy = at(t)
            bw, bd = (ln, wd) if horizontal else (wd, ln)
            _, l, r = draw_box(self.screen, cx - bw / 2, cy - bd / 2, bw, bd, h, top, left, right, z0)
            return (l, r) if horizontal else (r, l)  # (sisi panjang, ujung)

        def wheel(t, radius):
            cx, cy = at(t)
            x, y = P(cx + (0 if horizontal else width / 2), cy + (width / 2 if horizontal else 0))
            pygame.draw.circle(self.screen, (22, 26, 32), (int(x), int(y) - 1), radius)
            pygame.draw.circle(self.screen, (122, 130, 140), (int(x), int(y) - 1), max(1, radius // 2))

        def lamps(end, v0, v1):
            color = (255, 238, 170) if front_visible else (214, 58, 58)
            for u0, u1 in ((0.08, 0.32), (0.68, 0.92)):
                pygame.draw.polygon(self.screen, color, quad_sub(end, u0, u1, v0, v1))

        def glass(face, u0, u1, v0, v1, lit=True):
            pygame.draw.polygon(self.screen, GLASS if lit else GLASS_DARK, quad_sub(face, u0, u1, v0, v1))

        sx, sy = P(v.x, v.y)
        pygame.draw.ellipse(self.screen, (22, 30, 34), (sx - length * 15, sy - 4, length * 30, 13 + width * 8))
        lt, md, dk = shade(base, 1.14), shade(base, 0.9), shade(base, 0.66)

        if v.kind == "Motor":
            box(0, length, width * 0.5, 5, lt, md, dk, z0=3)
            wheel(length * 0.32, 4)
            wheel(-length * 0.32, 4)
            box(-0.08, 0.35, width * 0.75, 8, (48, 56, 72), (40, 48, 62), (30, 36, 48), z0=8)
            head = P(*at(-0.08), 22)
            pygame.draw.circle(self.screen, lt, (int(head[0]), int(head[1])), 4)
        elif v.kind == "Mobil":
            side, end = box(0, length, width, 6, lt, md, dk, z0=2)
            lamps(end, 0.3, 0.65)
            cside, cend = box(-0.07 * length, length * 0.52, width * 0.86, 6, shade(base, 1.05), shade(base, 0.92), shade(base, 0.7), z0=8)
            glass(cside, 0.08, 0.92, 0.18, 0.86)
            pygame.draw.polygon(self.screen, shade(base, 0.92), quad_sub(cside, 0.46, 0.54, 0.18, 0.86))
            glass(cend, 0.1, 0.9, 0.18, 0.86, front_visible)
            wheel(length * 0.3, 4)
            wheel(-length * 0.3, 4)
        elif v.kind == "Bus":
            side, end = box(0, length, width, height - 4, lt, md, dk, z0=4)
            pygame.draw.polygon(self.screen, (245, 245, 245), quad_sub(side, 0, 1, 0.05, 0.2))  # livery putih
            for i in range(5):
                glass(side, 0.06 + i * 0.18, 0.21 + i * 0.18, 0.5, 0.85)
            glass(end, 0.08, 0.92, 0.45, 0.88, front_visible)
            lamps(end, 0.12, 0.32)
            box(0, length * 0.3, width * 0.5, 3, (200, 206, 212), (170, 176, 184), (140, 148, 156), z0=height)  # AC atap
            wheel(length * 0.3, 5)
            wheel(-length * 0.3, 5)
        else:  # Truk bak kayu bergaya Indonesia: kabin berwarna, bak papan, muatan ditutup terpal
            tarp = TARPS[int(v.color[0] + v.color[2]) % 3]
            box(0, length * 0.98, width * 0.8, 3, (40, 44, 52), (34, 38, 46), (26, 30, 38), z0=2)

            def bed():
                bside, _ = box(-length * 0.17, length * 0.66, width, 11, (186, 136, 80), (150, 104, 56), (116, 78, 40), z0=5)
                for f in (0.4, 0.7):  # sambungan papan
                    pygame.draw.line(self.screen, (104, 68, 34), quad_point(bside, 0, f), quad_point(bside, 1, f), 1)
                tside, _ = box(-length * 0.17, length * 0.58, width * 0.9, 9, shade(tarp, 1.25), shade(tarp, 0.95), shade(tarp, 0.7), z0=16)
                for u in (0.2, 0.5, 0.8):  # tali pengikat
                    pygame.draw.line(self.screen, shade(tarp, 0.5), quad_point(tside, u, 0), quad_point(tside, u, 1), 1)

            def cab():
                cside, cend = box(length * 0.36, length * 0.26, width, 16, lt, md, dk, z0=5)
                glass(cside, 0.15, 0.85, 0.5, 0.88)
                glass(cend, 0.1, 0.9, 0.5, 0.88, front_visible)
                lamps(cend, 0.12, 0.32)

            for part in ((bed, cab) if sign > 0 else (cab, bed)):  # yang lebih dekat kamera digambar belakangan
                part()
            for t in (0.38, -0.26, -0.4):
                wheel(length * t, 5)

        front, rear = P(*at(length / 2), height * 0.32), P(*at(-length / 2), height * 0.32)
        if v.state == "crashed" and int(self.time * 3) % 2 == 0:  # lampu hazard
            for point in (front, rear):
                pygame.draw.circle(self.screen, (255, 170, 40), (int(point[0]), int(point[1])), 4)
        lights.append((front, rear))
        top = P(v.x, v.y, height + 20)
        if v.state == "service":
            self.mini_bar(top, 1 - v.service_left / v.service_total, FUEL_COLORS[v.fuel])
        elif v.state == "queue" and v.pump >= 0 and v in self.sim.pumps[v.pump].queue[1:]:
            ratio = max(0.0, v.patience / VEHICLES[v.kind]["patience"])
            self.mini_bar(top, ratio, mix(RED, GREEN, ratio))
        elif v.state == "leave" and v.y < ROAD_Y - 0.6:
            self.mood_bubble(top, v.mood)

    def mini_bar(self, pos, ratio, color):
        rect = pygame.Rect(int(pos[0]) - 17, int(pos[1]), 34, 6)
        pygame.draw.rect(self.screen, (14, 20, 28), rect.inflate(4, 4), border_radius=5)
        pygame.draw.rect(self.screen, mix((50, 62, 80), color, 0.15), rect, border_radius=3)
        pygame.draw.rect(self.screen, color, (rect.x, rect.y, max(2, int(rect.w * max(0.0, min(1.0, ratio)))), rect.h), border_radius=3)

    def mood_bubble(self, pos, mood):
        if mood not in ("happy", "angry"):
            return
        x, y = int(pos[0]), int(pos[1]) - 4
        color = GREEN if mood == "happy" else RED
        pygame.draw.circle(self.screen, (14, 20, 28), (x, y), 11)
        pygame.draw.circle(self.screen, color, (x, y), 9)
        if mood == "happy":
            pygame.draw.lines(self.screen, WHITE, False, [(x - 4, y), (x - 1, y + 3), (x + 4, y - 3)], 2)
        else:
            pygame.draw.line(self.screen, WHITE, (x, y - 5), (x, y + 1), 2)
            pygame.draw.circle(self.screen, WHITE, (x, y + 5), 1)

    def draw_pylon(self):
        base, top = P(1.2, 13.3), P(1.2, 13.3, 118)
        pygame.draw.line(self.screen, (50, 60, 72), base, top, 7)
        board = pygame.Rect(int(top[0]) - 62, int(top[1]) - 74, 124, 92)
        pygame.draw.rect(self.screen, (14, 24, 34), board.move(3, 4), border_radius=10)
        pygame.draw.rect(self.screen, (25, 66, 80), board, border_radius=10)
        pygame.draw.rect(self.screen, CYAN, (board.x + 8, board.y + 7, board.w - 16, 20), border_radius=6)
        draw_text(self.screen, self.f_tiny, "SPBU 24 JAM", (board.centerx, board.y + 17), (10, 24, 34), "center")
        for i, fuel in enumerate(FUEL_TYPES):
            y = board.y + 41 + i * 17
            pygame.draw.circle(self.screen, FUEL_COLORS[fuel], (board.x + 16, y), 4)
            draw_text(self.screen, self.f_tiny, fuel, (board.x + 25, y), WHITE, "midleft")
            draw_text(self.screen, self.f_tiny, f"{self.sim.prices[fuel] / 1000:.1f}".replace(".", ","),
                      (board.right - 10, y), GOLD, "midright")
        return board.center

    def draw_canopy(self, lights):
        pumps = self.sim.pumps
        x0, x1 = pumps[0].x - 1.6, pumps[-1].x + 2.4
        y0, y1, z = 7.6, 12.0, 84
        top, left, right = box_faces(x0, y0, x1 - x0, y1 - y0, 8, z)
        pygame.draw.polygon(self.screen, (28, 146, 168), left)
        pygame.draw.polygon(self.screen, (18, 100, 126), right)
        stripe = quad_sub(left, 0.0, 1.0, 0.35, 0.6)
        pygame.draw.polygon(self.screen, (240, 244, 246), stripe)
        pygame.draw.polygon(self.screen, (236, 240, 242), top)
        pygame.draw.polygon(self.screen, (206, 216, 222), top, 2)
        for pump in pumps:
            lights.append(("canopy", P(pump.x, 10.0, z - 4)))

    # ---------- HUD ----------
    def draw_panel_bg(self):
        pygame.draw.rect(self.screen, PANEL, (0, 0, WIDTH, TOP))
        pygame.draw.line(self.screen, (44, 62, 88), (0, TOP), (WIDTH, TOP), 2)
        pygame.draw.rect(self.screen, PANEL, (0, BOTTOM, WIDTH, HEIGHT - BOTTOM))
        pygame.draw.line(self.screen, (44, 62, 88), (0, BOTTOM), (WIDTH, BOTTOM), 2)
        pygame.draw.rect(self.screen, (18, 27, 42), (PANEL_X, TOP + 2, WIDTH - PANEL_X, BOTTOM - TOP - 2))
        pygame.draw.line(self.screen, (44, 62, 88), (PANEL_X, TOP), (PANEL_X, BOTTOM), 2)

    def draw_top(self):
        sim = self.sim
        draw_text(self.screen, self.f_big, "SPBU TYCOON", (24, 10), WHITE)
        clock = f"{int(sim.hour):02d}:{int((sim.hour % 1) * 60):02d}"
        draw_text(self.screen, self.f_bold, f"HARI {sim.day}  •  {clock}", (26, 50), CYAN)
        night = darkness(sim.hour) > 0.3
        center = (240, 58)
        if night:
            pygame.draw.circle(self.screen, (226, 230, 248), center, 12)
            pygame.draw.circle(self.screen, PANEL, (center[0] + 6, center[1] - 3), 10)
        else:
            pygame.draw.circle(self.screen, GOLD, center, 9)
            for i in range(8):
                a = i * math.pi / 4 + self.time
                pygame.draw.line(self.screen, GOLD, (center[0] + math.cos(a) * 13, center[1] + math.sin(a) * 13),
                                 (center[0] + math.cos(a) * 18, center[1] + math.sin(a) * 18), 2)
        pygame.draw.rect(self.screen, (44, 58, 80), (26, 78, 196, 6), border_radius=3)
        pygame.draw.rect(self.screen, CYAN, (26, 78, int(196 * sim.hour / 24), 6), border_radius=3)

        traffic = sim.traffic
        level = "Sepi" if traffic < 0.5 else "Normal" if traffic < 1.2 else "Ramai" if traffic < 1.7 else "Padat"
        profit = sim.profit_today()
        margin = (profit / sim.revenue_today * 100) if sim.revenue_today else 0
        cards = [
            ("SALDO", rp(sim.balance), GOLD, f"Target {short_rp(TARGET_BALANCE)}"),
            ("PENDAPATAN HARI INI", rp(sim.revenue_today), GREEN, f"Margin kotor {margin:.0f}%"),
            ("LABA KOTOR", rp(profit), CYAN if profit >= 0 else RED, f"Biaya harian tetap berlaku"),
            ("DILAYANI", f"{sim.served_today} kendaraan", WHITE, f"Hilang: {sim.lost_today}"),
            ("REPUTASI", "", GOLD, f"Lalu lintas: {level}"),
        ]
        for i, (label, value, color, sub) in enumerate(cards):
            rect = pygame.Rect(292 + i * 176, 12, 166, 72)
            pygame.draw.rect(self.screen, CARD, rect, border_radius=12)
            draw_text(self.screen, self.f_tiny, label, (rect.x + 12, rect.y + 9), MUTED)
            if label == "REPUTASI":
                for s in range(5):
                    fill = max(0.0, min(1.0, sim.reputation - s))
                    pygame.draw.polygon(self.screen, mix((52, 64, 84), GOLD, fill),
                                        star_points(rect.x + 22 + s * 25, rect.y + 36, 11, 5))
            else:
                draw_text(self.screen, self.f_value if len(value) < 15 else self.f_bold, value, (rect.x + 12, rect.y + 25), color)
            if label == "SALDO":
                ratio = max(0.0, min(1.0, sim.balance / TARGET_BALANCE))
                pygame.draw.rect(self.screen, (50, 64, 86), (rect.x + 12, rect.y + 56, rect.w - 24, 5), border_radius=3)
                pygame.draw.rect(self.screen, GOLD, (rect.x + 12, rect.y + 56, int((rect.w - 24) * ratio), 5), border_radius=3)
            else:
                draw_text(self.screen, self.f_tiny, sub, (rect.x + 12, rect.y + 54), MUTED)

    def draw_fuel_cards(self, mouse):
        sim = self.sim
        draw_text(self.screen, self.f_bold, "STOK & HARGA BBM", (PANEL_X + 18, 112), WHITE)
        for index, fuel in enumerate(FUEL_TYPES):
            card = self.card_rect(index)
            selected = sim.selected == index
            hover = card.collidepoint(mouse)
            pygame.draw.rect(self.screen, mix(CARD, (44, 62, 90), 1.0 if selected else 0.4 if hover else 0.0), card, border_radius=14)
            if selected:
                pygame.draw.rect(self.screen, FUEL_COLORS[fuel], card, 2, border_radius=14)
            pygame.draw.circle(self.screen, FUEL_COLORS[fuel], (card.x + 16, card.y + 21), 6)
            draw_text(self.screen, self.f_bold, fuel, (card.x + 30, card.y + 21), WHITE, "midleft")
            for rect, label in zip(self.price_buttons(index), ("-", "+")):
                pygame.draw.rect(self.screen, mix((52, 70, 100), CYAN, 0.85 if rect.collidepoint(mouse) else 0.0), rect, border_radius=8)
                draw_text(self.screen, self.f_bold, label, rect.center,
                          (12, 22, 32) if rect.collidepoint(mouse) else WHITE, "center")
            ratio = sim.stock[fuel] / sim.capacity[fuel]
            draw_text(self.screen, self.f_small, f"{sim.stock[fuel]:,} / {sim.capacity[fuel]:,} L".replace(",", "."),
                      (card.x + 14, card.y + 46), WHITE, "midleft")
            draw_text(self.screen, self.f_small, f"{ratio * 100:.0f}%", (card.right - 14, card.y + 46),
                      mix(RED, GREEN, min(1, ratio * 1.6)), "midright")
            bar = pygame.Rect(card.x + 14, card.y + 59, card.w - 28, 8)
            pygame.draw.rect(self.screen, (52, 66, 84), bar, border_radius=4)
            color = RED if ratio < 0.2 else GOLD if ratio < 0.45 else GREEN
            if ratio < 0.2 and int(self.time * 3) % 2 == 0:
                color = (255, 150, 150)
            pygame.draw.rect(self.screen, color, (bar.x, bar.y, max(3, int(bar.w * ratio)), bar.h), border_radius=4)
            draw_text(self.screen, self.f_bold, rp(sim.prices[fuel]) + "/L", (card.x + 14, card.y + 80), GOLD, "midleft")
            margin = sim.margin(fuel)
            draw_text(self.screen, self.f_tiny, f"margin {'+' if margin >= 0 else '-'}{abs(margin):,}".replace(",", "."),
                      (card.right - 14, card.y + 80), GREEN if margin > 0 else RED, "midright")

    def draw_actions(self):
        sim = self.sim
        fuel = sim.fuel
        liters = min(RESTOCK_LITERS, sim.capacity[fuel] - sim.stock[fuel])
        buy_cost = liters * sim.cost_price(fuel)
        info = {
            "buy": (f"Beli {liters:,} L".replace(",", "."), f"B • {short_rp(buy_cost)}", liters > 0 and sim.balance >= buy_cost),
            "tank": ("Upgrade Tangki", f"T • {short_rp(TANK_UPGRADE_PRICE)}", sim.balance >= TANK_UPGRADE_PRICE),
            "pump": (f"Pompa {len(sim.pumps)}/{MAX_PUMPS}", "P • Maks" if len(sim.pumps) >= MAX_PUMPS else f"P • {short_rp(sim.pump_price())}",
                     len(sim.pumps) < MAX_PUMPS and sim.balance >= sim.pump_price()),
            "auto": ("Auto-restock", "A • " + ("ON" if sim.auto_restock else "OFF"), True),
        }
        for key, button in self.actions.items():
            label, sub, enabled = info[key]
            button.label, button.sub, button.enabled = label, sub, enabled
            button.draw_action(self.screen, self.f_small, self.f_tiny, active=key == "auto" and sim.auto_restock)

    def draw_chart(self):
        sim = self.sim
        left = PANEL_X + 14
        draw_text(self.screen, self.f_tiny, "PENDAPATAN PER JAM  •  HARI INI", (left + 2, 566), MUTED)
        area = pygame.Rect(left, 580, 228, 62)
        pygame.draw.rect(self.screen, CARD, area.inflate(8, 8), border_radius=10)
        peak = max(max(sim.hour_revenue), 2_000_000)
        now = int(sim.hour)
        for hour, value in enumerate(sim.hour_revenue):
            height = int(area.h * value / peak)
            x = area.x + hour * 9.5
            color = CYAN if hour == now else (70, 128, 168) if hour < now else (44, 58, 80)
            pygame.draw.rect(self.screen, (40, 54, 76), (x, area.bottom - 3, 7, 3))
            if height:
                pygame.draw.rect(self.screen, color, (x, area.bottom - height, 7, height), border_radius=2)
        for hour in (0, 6, 12, 18):
            draw_text(self.screen, self.f_tiny, f"{hour:02d}", (area.x + hour * 9.5, area.bottom + 8), MUTED)
        waiting = sum(len(p.queue) for p in sim.pumps)
        draw_text(self.screen, self.f_tiny, f"Antrean {waiting}  •  Kendaraan {len(sim.vehicles)}",
                  (PANEL_X + 18, 668), MUTED)

    def draw_bottom(self, mouse):
        sim = self.sim
        for index, button in enumerate(self.speed_buttons):
            button.label = ("LANJUT" if sim.paused else "JEDA") if index == 0 else button.label
            button.draw(self.screen, self.f_small, selected=(index == 0 and sim.paused) or (index > 0 and sim.speed == (1, 2, 4)[index - 1]))
        if sim.message_timer > 0:
            alpha = min(1.0, sim.message_timer / 0.6)
            draw_text(self.screen, self.f_body, sim.message[:110], (344, 717), mix(PANEL, WHITE, alpha), "midleft")
        else:
            draw_text(self.screen, self.f_body, "Kelola stok dan harga agar pelanggan puas.", (344, 717), MUTED, "midleft")
        draw_text(self.screen, self.f_tiny, "SPACE jeda  •  1/2/4 kecepatan  •  ↑↓ pilih BBM  •  +/- harga  •  B beli  •  T tangki  •  P pompa  •  A auto  •  ESC kembali",
                  (24, 748), MUTED, "midleft")

    def draw_event_banner(self):
        event = self.sim.event
        if not event:
            return
        text = f"{event['name'].upper()}  •  {event['desc']}  (sisa {event['left']} hari)"
        label = self.f_small.render(text, True, (14, 24, 34))
        rect = label.get_rect(center=(PANEL_X // 2, TOP + 24)).inflate(36, 14)
        pygame.draw.rect(self.screen, GOLD, rect, border_radius=16)
        self.screen.blit(label, label.get_rect(center=rect.center))

    def draw_report(self):
        if not self.report or self.report_age > 12:
            return
        slide = min(1.0, self.report_age / 0.4)
        fade = min(1.0, (12 - self.report_age) / 0.6)
        r = self.report
        rect = pygame.Rect(int(-340 + 364 * (1 - (1 - slide) ** 3)), 470, 330, 206)
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (18, 28, 44, 240), layer.get_rect(), border_radius=16)
        pygame.draw.rect(layer, (*CYAN, 255), layer.get_rect(), 2, border_radius=16)
        lines = [("Pendapatan", rp(r["revenue"]), GREEN), ("Modal BBM", rp(r["cogs"]), MUTED),
                 ("Biaya tetap", rp(r["fixed"]), MUTED), ("Laba bersih", rp(r["profit"]), CYAN if r["profit"] >= 0 else RED),
                 ("Dilayani / hilang", f"{r['served']} / {r['lost']}", WHITE)]
        layer.blit(self.f_bold.render(f"LAPORAN HARI {r['day']}", True, CYAN), (16, 12))
        for i, (label, value, color) in enumerate(lines):
            y = 44 + i * 24
            layer.blit(self.f_small.render(label, True, MUTED), (16, y))
            image = self.f_small.render(value, True, color)
            layer.blit(image, (rect.w - 16 - image.get_width(), y))
        peak = max(max(r["hours"]), 1)
        for hour, value in enumerate(r["hours"]):
            h = int(24 * value / peak)
            pygame.draw.rect(layer, (70, 128, 168, 255), (16 + hour * 12.5, 190 - h, 9, max(h, 1)), border_radius=2)
        layer.set_alpha(int(255 * fade))
        self.screen.blit(layer, rect)

    def set_notice(self, title, desc, tip, color):
        self.notice, self.notice_age = {"title": title, "desc": desc, "tip": tip, "color": color}, 0.0

    def draw_notice(self):
        notice = self.notice
        if not notice or self.notice_age > 8:
            return
        slide = min(1.0, self.notice_age / 0.35)
        fade = min(1.0, (8 - self.notice_age) / 0.6)
        pulse = 0.5 + 0.5 * math.sin(self.notice_age * 7)
        rect = pygame.Rect((PANEL_X - 450) // 2, TOP + 52 - int((1 - slide) ** 3 * 110), 450, 96)
        color = notice["color"]
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (18, 28, 44, 245), layer.get_rect(), border_radius=16)
        pygame.draw.rect(layer, (*mix(color, WHITE, pulse * 0.5), 255), layer.get_rect(), 3, border_radius=16)
        pygame.draw.polygon(layer, color, [(36, 22), (62, 66), (10, 66)])
        label = self.f_big.render("!", True, (14, 24, 34))
        layer.blit(label, label.get_rect(center=(36, 50)))
        layer.blit(self.f_value.render(notice["title"], True, color), (80, 12))
        layer.blit(self.f_small.render(notice["desc"], True, WHITE), (80, 42))
        layer.blit(self.f_small.render(notice["tip"], True, GOLD), (80, 64))
        layer.set_alpha(int(255 * fade))
        self.screen.blit(layer, rect)

    def draw_incident(self):
        inc = self.sim.incident
        self.call_button.enabled = False
        if not inc or inc["car"].state != "crashed":
            return
        card = pygame.Rect(PANEL_X - 436, 590, 424, 88)
        blink = int(self.time * 3) % 2 == 0
        called = inc["called"]
        pygame.draw.rect(self.screen, (18, 28, 44), card, border_radius=16)
        pygame.draw.rect(self.screen, CYAN if called else (RED if blink else (255, 150, 150)), card, 3, border_radius=16)
        if called:
            draw_text(self.screen, self.f_bold, "Bantuan menuju lokasi...", (card.x + 16, card.y + 12), CYAN)
            draw_text(self.screen, self.f_small, f"Derek tiba dalam {max(0, inc['eta']):.0f} detik", (card.x + 16, card.y + 40), WHITE)
            bar = pygame.Rect(card.x + 16, card.y + 66, card.w - 32, 8)
            pygame.draw.rect(self.screen, (52, 66, 84), bar, border_radius=4)
            pygame.draw.rect(self.screen, CYAN, (bar.x, bar.y, int(bar.w * (1 - max(0.0, inc["eta"]) / TOW_TIME)), bar.h), border_radius=4)
            return
        draw_text(self.screen, self.f_bold, f"KECELAKAAN! Pompa {inc['pump'].index + 1} rusak", (card.x + 16, card.y + 12), RED)
        draw_text(self.screen, self.f_small, "SPBU berhenti. Telepon bantuan!", (card.x + 16, card.y + 40), WHITE)
        draw_text(self.screen, self.f_tiny, "Antrean kesal, reputasi turun.", (card.x + 16, card.y + 62), MUTED)
        self.call_button.rect = pygame.Rect(card.right - 150, card.y + 18, 134, 52)
        self.call_button.enabled = True
        self.call_button.sub = f"C • {short_rp(CALL_COST)}"
        self.call_button.draw_action(self.screen, self.f_small, self.f_tiny, active=blink)

    def draw_overlays(self):
        sim = self.sim
        if self.banner and self.banner_age < 6:
            fade = min(1.0, (6 - self.banner_age) / 0.8)
            label = self.f_big.render(self.banner, True, (14, 24, 34))
            rect = label.get_rect(center=(PANEL_X // 2, TOP + 80)).inflate(60, 28)
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(layer, (*GOLD, 255), layer.get_rect(), border_radius=20)
            layer.blit(label, label.get_rect(center=layer.get_rect().center))
            layer.set_alpha(int(255 * fade))
            self.screen.blit(layer, rect)
        if self.flash > 0:
            veil = pygame.Surface((PANEL_X, BOTTOM - TOP), pygame.SRCALPHA)
            veil.fill((255, 255, 255, int(150 * self.flash)))
            self.screen.blit(veil, (0, TOP))
        if sim.game_over:
            veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            veil.fill((6, 10, 18, 200))
            self.screen.blit(veil, (0, 0))
            draw_text(self.screen, font(54, True), "SPBU BANGKRUT", (WIDTH // 2, 320), RED, "center")
            draw_text(self.screen, self.f_body, f"Bertahan {sim.day} hari  •  {sim.total_served} kendaraan dilayani",
                      (WIDTH // 2, 380), WHITE, "center")
            draw_text(self.screen, self.f_bold, "Tekan R untuk mulai ulang  •  ESC untuk kembali", (WIDTH // 2, 420), CYAN, "center")

    # ---------- efek ----------
    def handle_events(self):
        for event in self.sim.pop_events():
            kind = event["type"]
            if kind == "sale":
                pos = P(event["x"], event["y"], 46)
                self.particles.float_text(pos[0], pos[1], "+" + short_rp(event["amount"]), GOLD, self.f_bold)
                self.particles.burst(pos[0], pos[1] + 20, GOLD, count=10, speed=130, life=0.7, size=4, gravity=300)
            elif kind == "lost":
                pos = P(event["x"], event["y"], 40)
                self.particles.float_text(pos[0], pos[1], event["reason"], RED, self.f_small)
            elif kind == "restock":
                self.particles.float_text(PANEL_X - 120, 640, f"+{event['liters']:,} L {event['fuel']}".replace(",", "."), GREEN, self.f_bold)
            elif kind == "pump_added":
                pump = self.sim.pumps[event["pump"]]
                pos = P(pump.x, 9.0, 40)
                self.particles.burst(pos[0], pos[1], CYAN, count=36, speed=260, life=1.0, size=5, gravity=120)
            elif kind == "day_report":
                self.report, self.report_age = event["report"], 0.0
            elif kind == "event":
                e = event["event"]
                color = RED if e["cost"] > 1 else GREEN if e["traffic"] > 1 else (110, 170, 240)
                self.set_notice(e["name"].upper(), e["desc"], e["tip"], color)
                self.particles.burst(PANEL_X // 2, TOP + 24, color, count=18, speed=200, life=0.8, size=4, gravity=120)
            elif kind == "crash":
                self.set_notice(f"KECELAKAAN DI POMPA {event['pump'] + 1}!", "Mobil menabrak pompa, SPBU berhenti.",
                                "Telepon bantuan (C) agar bisa jalan lagi.", RED)
                self.flash = 1.0
                pos = P(event["x"], event["y"], 20)
                self.particles.burst(pos[0], pos[1], (255, 170, 60), count=40, speed=320, life=0.9, size=5, gravity=380)
            elif kind == "cleared":
                pos = P(event["x"], event["y"], 20)
                self.particles.burst(pos[0], pos[1], GREEN, count=24, speed=200, life=0.9, size=4, gravity=200)
            elif kind == "goal":
                self.banner, self.banner_age = "TARGET TERCAPAI!", 0.0
                for _ in range(6):
                    self.particles.burst(random.uniform(150, 760), random.uniform(200, 380), random.choice((GOLD, CYAN, GREEN)),
                                         count=30, speed=380, life=1.4, size=5, gravity=420)

    def draw_rain(self, dt):
        for drop in self.rain:
            drop[1] += 520 * drop[2] * dt
            drop[0] -= 90 * drop[2] * dt
            if drop[1] > BOTTOM or drop[0] < 0:
                drop[0], drop[1] = random.uniform(0, PANEL_X + 100), TOP
            pygame.draw.line(self.screen, (170, 200, 230), (drop[0], drop[1]), (drop[0] - 3, drop[1] + 12), 1)

    def draw_scene(self, dt):
        sim = self.sim
        self.screen.blit(self.sky, (0, 0))
        self.screen.blit(self.static, (0, 0))
        lights = []
        drawables = []
        for pump in sim.pumps:
            drawables.append((pump.x + PUMP_Y, "pump", pump))
            drawables.append((pump.x + 1.5 + 7.9, "pillar", pump.x + 1.5))
        drawables.append((sim.pumps[0].x - 1.5 + 7.9, "pillar", sim.pumps[0].x - 1.5))
        for vehicle in sim.vehicles:
            drawables.append((vehicle.x + vehicle.y, "vehicle", vehicle))
        drawables.append((1.2 + 13.3, "pylon", None))
        drawables.sort(key=lambda item: item[0])
        pylon_center = None
        for _, kind, item in drawables:
            if kind == "pump":
                self.draw_pump(item)
                if item.queue and item.queue[0].state == "service":
                    self.draw_hose(item, item.queue[0])
            elif kind == "pillar":
                self.draw_pillar(item)
            elif kind == "vehicle":
                self.draw_vehicle(item, lights)
            else:
                pylon_center = self.draw_pylon()
        canopy_lights = []
        self.draw_canopy(canopy_lights)

        dark = darkness(sim.hour)
        if dark > 0.01:
            self.night.set_alpha(int(255 * dark))
            self.screen.blit(self.night, (0, TOP))
            strength = dark / 0.6
            for quad in self.windows:
                pygame.draw.polygon(self.screen, mix((60, 70, 90), (255, 214, 120), strength), quad)
            for lamp in self.lamps:
                glow(self.screen, lamp, 70, (255, 226, 150), int(110 * strength))
            for _, pos in canopy_lights:
                glow(self.screen, pos, 60, (180, 240, 255), int(130 * strength))
            if pylon_center:
                glow(self.screen, pylon_center, 90, (120, 220, 240), int(80 * strength))
            for front, rear in lights:
                glow(self.screen, front, 40, (255, 238, 170), int(150 * strength))
                glow(self.screen, rear, 22, (255, 70, 70), int(110 * strength))
        if sim.event and sim.event["name"] == "Hujan Deras":
            self.draw_rain(dt)
        self.particles.draw(self.screen)

    # ---------- loop ----------
    def restart(self):
        self.sim = SPBUSim()
        self.particles = ParticleSystem()
        self.report = None
        self.banner = None
        self.notice = None
        self.flash = 0.0

    def click(self, pos):
        sim = self.sim
        if sim.game_over:
            return
        for index, button in enumerate(self.speed_buttons):
            if button.click(pos):
                sim.toggle_pause() if index == 0 else sim.set_speed((1, 2, 4)[index - 1])
        for index in range(len(FUEL_TYPES)):
            minus, plus = self.price_buttons(index)
            if minus.collidepoint(pos) or plus.collidepoint(pos):
                sim.select(index)
                sim.change_price(-100 if minus.collidepoint(pos) else 100)
            elif self.card_rect(index).collidepoint(pos):
                sim.select(index)
        if self.call_button.click(pos):
            sim.call_emergency()
        for key, button in self.actions.items():
            if button.click(pos):
                {"buy": sim.buy_stock, "tank": sim.upgrade_tank, "pump": sim.add_pump, "auto": sim.toggle_auto}[key]()

    def key(self, key):
        sim = self.sim
        if key == pygame.K_ESCAPE:
            self.running = False
        elif key == pygame.K_r and sim.game_over:
            self.restart()
        elif sim.game_over:
            return
        elif key == pygame.K_SPACE:
            sim.toggle_pause()
        elif key == pygame.K_1:
            sim.set_speed(1)
        elif key == pygame.K_2:
            sim.set_speed(2)
        elif key == pygame.K_4:
            sim.set_speed(4)
        elif key in (pygame.K_UP, pygame.K_LEFT):
            sim.select(sim.selected - 1)
        elif key in (pygame.K_DOWN, pygame.K_RIGHT, pygame.K_TAB):
            sim.select(sim.selected + 1)
        elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            sim.change_price(100)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            sim.change_price(-100)
        elif key == pygame.K_b:
            sim.buy_stock()
        elif key == pygame.K_t:
            sim.upgrade_tank()
        elif key in (pygame.K_p, pygame.K_k):
            sim.add_pump()
        elif key == pygame.K_a:
            sim.toggle_auto()
        elif key == pygame.K_c:
            sim.call_emergency()

    def run(self):
        while self.running:
            dt = min(self.clock.tick(60) / 1000, 0.05)
            self.time += dt
            mouse = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    self.key(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(event.pos)
            self.sim.update(dt)
            self.handle_events()
            self.particles.update(dt)
            self.report_age += dt
            self.banner_age += dt
            self.notice_age += dt
            self.flash = max(0.0, self.flash - dt * 2.5)
            inc = self.sim.incident
            if inc and inc["car"].state == "crashed" and not self.sim.paused and random.random() < 0.5:
                pos = P(inc["car"].x, inc["car"].y, 18)
                self.particles.burst(pos[0], pos[1], (170, 176, 184), count=1, speed=25, life=1.6, size=9, gravity=-45)
            for button in (*self.speed_buttons, *self.actions.values(), self.call_button):
                button.update(dt, mouse)
            self.draw_scene(dt)
            self.draw_panel_bg()
            self.draw_top()
            self.draw_fuel_cards(mouse)
            self.draw_actions()
            self.draw_chart()
            self.draw_bottom(mouse)
            self.draw_event_banner()
            self.draw_report()
            self.draw_incident()
            self.draw_notice()
            self.draw_overlays()
            pygame.display.flip()
        pygame.quit()


if __name__ == "__main__":
    SPBUTycoon().run()
