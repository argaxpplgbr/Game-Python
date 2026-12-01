"""Dashboard pemilihan game: Tic Tac Toe atau SPBU Tycoon."""

import math
import random
import subprocess
import sys
from pathlib import Path

import pygame

from ui import draw_text, ease_out_cubic, font, glow, mix, shadowed_rect, vertical_gradient

WIDTH, HEIGHT = 1100, 720
BG_TOP, BG_BOTTOM = (10, 14, 28), (22, 30, 56)
PANEL = (24, 34, 54)
WHITE = (239, 245, 255)
MUTED = (153, 169, 194)
CYAN = (71, 207, 220)
GOLD = (255, 195, 91)
PINK = (255, 112, 143)


def draw_ttt_thumbnail(surface, rect, t=0.0):
    x, y, w, h = rect
    pygame.draw.rect(surface, (26, 38, 61), rect, border_radius=18)
    glow(surface, (x + w // 2, y + h // 2), 120, (255, 103, 133), 40)
    cell, gap = 54, 8
    bx = x + (w - (cell * 3 + gap * 2)) // 2
    by = y + (h - (cell * 3 + gap * 2)) // 2
    for row in range(3):
        for col in range(3):
            cx, cy = bx + col * (cell + gap), by + row * (cell + gap)
            pygame.draw.rect(surface, (39, 54, 82), (cx, cy, cell, cell), border_radius=10)

    def center(row, col):
        return bx + col * (cell + gap) + cell // 2, by + row * (cell + gap) + cell // 2

    def cross(row, col):
        cx, cy = center(row, col)
        d = 15
        pygame.draw.line(surface, PINK, (cx - d, cy - d), (cx + d, cy + d), 7)
        pygame.draw.line(surface, PINK, (cx + d, cy - d), (cx - d, cy + d), 7)

    def circle(row, col):
        pygame.draw.circle(surface, (78, 202, 255), center(row, col), 17, 6)

    cross(0, 0)
    circle(1, 1)
    cross(2, 2)
    circle(0, 2)
    cross(1, 0)
    # garis kemenangan berdenyut
    pulse = 0.5 + 0.5 * math.sin(t * 3)
    start, end = center(0, 0), center(2, 2)
    pygame.draw.line(surface, mix((255, 200, 120), (255, 255, 255), pulse),
                     (start[0] - 20, start[1] - 20), (end[0] + 20, end[1] + 20), 3)


def draw_spbu_thumbnail(surface, rect, t=0.0):
    x, y, w, h = rect
    pygame.draw.rect(surface, (20, 52, 59), rect, border_radius=18)
    glow(surface, (x + w - 60, y + 50), 90, (255, 214, 140), 55)
    sx, sy = x + (w - 330) // 2, y + 5
    ground = [(sx + 22, sy + 142), (sx + 166, sy + 76), (sx + 330, sy + 144), (sx + 183, sy + 213)]
    pygame.draw.polygon(surface, (49, 103, 91), ground)
    pygame.draw.polygon(surface, (53, 65, 79), [(sx + 25, sy + 150), (sx + 160, sy + 89), (sx + 185, sy + 100), (sx + 50, sy + 162)])
    pygame.draw.polygon(surface, (231, 238, 242), [(sx + 105, sy + 78), (sx + 181, sy + 42), (sx + 267, sy + 80), (sx + 189, sy + 117)])
    pygame.draw.polygon(surface, (47, 176, 190), [(sx + 105, sy + 78), (sx + 189, sy + 117), (sx + 189, sy + 131), (sx + 105, sy + 93)])
    pygame.draw.polygon(surface, (22, 119, 144), [(sx + 189, sy + 117), (sx + 267, sy + 80), (sx + 267, sy + 94), (sx + 189, sy + 131)])
    for px, py in [(135, 98), (190, 123), (235, 103)]:
        pygame.draw.line(surface, (224, 231, 239), (sx + px, sy + py), (sx + px, sy + py + 49), 7)
        pygame.draw.rect(surface, (255, 194, 83), (sx + px - 8, sy + py + 14, 16, 23), border_radius=3)
    # kendaraan bergerak di jalan
    for index, color in enumerate([(255, 196, 91), (91, 179, 255)]):
        progress = (t * 0.12 + index * 0.5) % 1.0
        vx = sx + 20 + progress * 290
        vy = sy + 150 - progress * 6
        pygame.draw.polygon(surface, color, [(vx, vy), (vx + 28, vy - 12), (vx + 54, vy), (vx + 27, vy + 13)])
        pygame.draw.polygon(surface, (30, 42, 54), [(vx + 12, vy - 5), (vx + 29, vy - 12), (vx + 40, vy - 5)])
        pygame.draw.circle(surface, (20, 26, 36), (int(vx + 13), int(vy + 9)), 5)
        pygame.draw.circle(surface, (20, 26, 36), (int(vx + 42), int(vy + 7)), 5)


class Launcher:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Game Hub")
        self.clock = pygame.time.Clock()
        self.f_small = font(15)
        self.f_body = font(21)
        self.f_title = font(46, True)
        self.f_head = font(26, True)
        self.bg = vertical_gradient((WIDTH, HEIGHT), BG_TOP, BG_BOTTOM)
        self.stars = [[random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.uniform(8, 28),
                       random.uniform(1, 3), random.uniform(0, math.tau)] for _ in range(70)]
        self.cards = [
            {"rect": pygame.Rect(92, 250, 430, 372), "name": "TIC TAC TOE",
             "desc": "Main strategi melawan AI dengan 3 tingkat kesulitan.",
             "tag": "PUZZLE  •  AI  •  Q-LEARNING", "color": PINK, "script": "play_gui.py", "lift": 0.0, "enter": 0.0},
            {"rect": pygame.Rect(578, 250, 430, 372), "name": "SPBU TYCOON",
             "desc": "Kelola SPBU, layani kendaraan, atur stok dan harga BBM.",
             "tag": "SIMULATION  •  MANAGEMENT  •  AI", "color": CYAN, "script": "spbu_game.py", "lift": 0.0, "enter": 0.0},
        ]
        self.focus = 0
        self.time = 0.0
        self.running = True

    def launch(self, card):
        subprocess.Popen([sys.executable, str(Path(__file__).with_name(card["script"]))],
                         cwd=str(Path(__file__).parent))
        self.running = False

    def draw_background(self, dt):
        self.screen.blit(self.bg, (0, 0))
        glow(self.screen, (1000, 80), 190, (46, 140, 170), 70)
        glow(self.screen, (120, 640), 220, (150, 60, 120), 40)
        for star in self.stars:
            star[1] -= star[2] * dt
            if star[1] < -5:
                star[0], star[1] = random.uniform(0, WIDTH), HEIGHT + 5
            twinkle = 0.5 + 0.5 * math.sin(self.time * 1.6 + star[4])
            color = mix(BG_BOTTOM, (190, 215, 255), 0.25 + 0.5 * twinkle)
            pygame.draw.circle(self.screen, color, (int(star[0]), int(star[1])), int(star[3]))

    def draw(self, dt, mouse):
        self.draw_background(dt)
        draw_text(self.screen, self.f_small, "PYTHON GAME COLLECTION", (96, 62), CYAN)
        pygame.draw.line(self.screen, CYAN, (96, 84), (96 + 56, 84), 3)
        draw_text(self.screen, self.f_title, "Pilih permainan", (92, 98), WHITE)
        draw_text(self.screen, self.f_body, "Satu launcher untuk semua game dalam project ini.", (96, 166), MUTED)

        for index, card in enumerate(self.cards):
            hovered = card["rect"].collidepoint(mouse) or self.focus == index
            card["enter"] = min(1.0, card["enter"] + dt * 2.2)
            appear = ease_out_cubic(max(0.0, card["enter"] - index * 0.12) / (1 - index * 0.12))
            card["lift"] += ((1.0 if hovered else 0.0) - card["lift"]) * min(1, dt * 12)
            rect = card["rect"].move(0, int(-10 * card["lift"] + (1 - appear) * 40))
            color = card["color"]
            if hovered:
                glow(self.screen, rect.center, 260, color, 28)
            shadowed_rect(self.screen, rect, mix(PANEL, (38, 52, 78), card["lift"]), 24, 10,
                          border=mix((40, 54, 80), color, card["lift"]), border_width=2)
            thumb = pygame.Rect(rect.x + 18, rect.y + 18, rect.w - 36, 218)
            if card["script"] == "play_gui.py":
                draw_ttt_thumbnail(self.screen, thumb, self.time)
            else:
                draw_spbu_thumbnail(self.screen, thumb, self.time)
            draw_text(self.screen, self.f_head, card["name"], (rect.x + 28, rect.y + 250), WHITE)
            draw_text(self.screen, self.f_small, card["tag"], (rect.x + 28, rect.y + 288), color)
            draw_text(self.screen, self.f_small, card["desc"], (rect.x + 28, rect.y + 312), MUTED)
            button = pygame.Rect(rect.x + 28, rect.bottom - 56, rect.w - 56, 40)
            pygame.draw.rect(self.screen, mix((47, 66, 91), color, card["lift"]), button, border_radius=12)
            arrow = int(6 * math.sin(self.time * 5) * card["lift"])
            draw_text(self.screen, self.f_small, "BUKA GAME  →", (button.centerx + arrow, button.centery),
                      mix(WHITE, BG_TOP, card["lift"]), "center")
        draw_text(self.screen, self.f_small, "ESC keluar  •  Klik kartu atau gunakan ← → lalu ENTER",
                  (96, 672), MUTED)
        pygame.display.flip()

    def run(self):
        while self.running:
            dt = min(self.clock.tick(60) / 1000, 0.05)
            self.time += dt
            mouse = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        self.focus = 0
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        self.focus = 1
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        self.launch(self.cards[self.focus])
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for card in self.cards:
                        if card["rect"].collidepoint(event.pos):
                            self.launch(card)
                            break
                elif event.type == pygame.MOUSEMOTION:
                    for index, card in enumerate(self.cards):
                        if card["rect"].collidepoint(event.pos):
                            self.focus = index
            self.draw(dt, mouse)
        pygame.quit()


def main():
    Launcher().run()


if __name__ == "__main__":
    main()
