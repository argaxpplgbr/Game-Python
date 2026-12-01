"""GUI Pygame Tic Tac Toe dengan tiga tingkat kesulitan."""

import math
import random
import sys
from pathlib import Path

import pygame

from ai import QAgent, choose_move
from game import TicTacToe
from ui import ParticleSystem, ease_out_back, ease_out_cubic, font, glow, mix, vertical_gradient

WIDTH, HEIGHT = 440, 700
SCALE = 2
CELL, GAP = 124, 14
BOARD_X, BOARD_Y = 20, 210
AI_DELAY, ANIMATION = 650, 380
BG_TOP, BG_BOTTOM = (13, 16, 30), (24, 28, 52)
CARD, HOVER = (30, 36, 62), (46, 54, 88)
RED, BLUE, YELLOW = (255, 99, 132), (72, 202, 255), (255, 209, 102)
WHITE, GRAY = (240, 242, 255), (140, 148, 180)
LEVELS = ("Easy", "Medium", "Hard")
LEVEL_COLORS = {"Easy": (110, 220, 160), "Medium": YELLOW, "Hard": RED}
FONT_SIZES = (13, 14, 20, 30, 34)
BUTTON_Y = 640


class TicTacToeApp:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Tic Tac Toe vs AI")
        self.canvas = pygame.Surface((WIDTH * SCALE, HEIGHT * SCALE))
        self.background = vertical_gradient((WIDTH * SCALE, HEIGHT * SCALE), BG_TOP, BG_BOTTOM)
        self.clock = pygame.time.Clock()
        self.fonts = {size: font(size * SCALE, bold=True) for size in FONT_SIZES}
        self.agent = QAgent(exploration=0)
        self.agent.load(Path(__file__).parent / "models" / "medium.json")
        self.game = TicTacToe()
        self.marks = {}
        self.level = "Hard"
        self.score = {"AI": 0, "Kamu": 0, "Seri": 0}
        self.streak = 0
        self.best_streak = 0
        self.ai_time = None
        self.end_time = None
        self.shake = 0.0
        self.pulse = {"AI": 0.0, "Kamu": 0.0, "Seri": 0.0}
        self.particles = ParticleSystem()
        self.hover_cell = None
        self.running = True

    # ---------- geometri ----------
    def cell_pos(self, index):
        row, col = divmod(index, 3)
        return BOARD_X + col * (CELL + GAP), BOARD_Y + row * (CELL + GAP)

    def cell_at(self, position):
        for index in range(9):
            x, y = self.cell_pos(index)
            if x <= position[0] < x + CELL and y <= position[1] < y + CELL:
                return index
        return None

    def button_rect(self, index):
        return pygame.Rect(20 + index * 103, BUTTON_Y, 91, 40)

    def button_at(self, position):
        for index, name in enumerate((*LEVELS, "Main Lagi")):
            if self.button_rect(index).collidepoint(position):
                return name
        return None

    # ---------- logika ----------
    def restart(self):
        self.game = TicTacToe()
        self.marks.clear()
        self.ai_time = None
        self.end_time = None

    def play_move(self, move):
        player = self.game.current_player
        self.game.make_move(move)
        self.marks[move] = (player, pygame.time.get_ticks())
        x, y = self.cell_pos(move)
        self.particles.burst((x + CELL / 2) * SCALE, (y + CELL / 2) * SCALE,
                             RED if player == "X" else BLUE, count=10, speed=140, life=0.5, size=4 * SCALE, gravity=0)
        if self.game.game_over():
            self.finish()

    def finish(self):
        winner = self.game.winner()
        key = "AI" if winner == "X" else "Kamu" if winner == "O" else "Seri"
        self.score[key] += 1
        self.pulse[key] = 1.0
        self.end_time = pygame.time.get_ticks()
        if key == "Kamu":
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            for _ in range(5):
                self.particles.burst(random.uniform(60, WIDTH - 60) * SCALE, random.uniform(220, 420) * SCALE,
                                     random.choice((BLUE, YELLOW, WHITE)), count=26, speed=420,
                                     life=1.3, size=5 * SCALE, gravity=500)
        else:
            self.streak = 0
            if key == "AI":
                self.shake = 1.0

    def winning_line(self):
        return next((items for items in TicTacToe.WINNING_LINES
                     if self.game.board[items[0]] != " "
                     and self.game.board[items[0]] == self.game.board[items[1]] == self.game.board[items[2]]), None)

    # ---------- gambar ----------
    def box(self, color, x, y, width, height, radius=16, border=None):
        rect = (int(x * SCALE), int(y * SCALE), int(width * SCALE), int(height * SCALE))
        pygame.draw.rect(self.canvas, color, rect, border_radius=int(radius * SCALE))
        if border:
            pygame.draw.rect(self.canvas, border, rect, 2 * SCALE, border_radius=int(radius * SCALE))

    def text(self, message, x, y, size=20, color=WHITE):
        surface = self.fonts[size].render(message, True, color)
        self.canvas.blit(surface, surface.get_rect(center=(int(x * SCALE), int(y * SCALE))))

    def draw_x(self, center, progress, color):
        radius = 32
        cx, cy = center
        layer = self.canvas
        width = 12 * SCALE
        first = min(1.0, progress * 2)
        second = max(0.0, progress * 2 - 1)
        a = ((cx - radius) * SCALE, (cy - radius) * SCALE)
        b = (a[0] + 2 * radius * SCALE * first, a[1] + 2 * radius * SCALE * first)
        pygame.draw.line(layer, color, a, b, width)
        pygame.draw.circle(layer, color, a, width // 2)
        pygame.draw.circle(layer, color, b, width // 2)
        if second > 0:
            c = ((cx + radius) * SCALE, (cy - radius) * SCALE)
            d = (c[0] - 2 * radius * SCALE * second, c[1] + 2 * radius * SCALE * second)
            pygame.draw.line(layer, color, c, d, width)
            pygame.draw.circle(layer, color, c, width // 2)
            pygame.draw.circle(layer, color, (int(d[0]), int(d[1])), width // 2)

    def draw_o(self, center, progress, color):
        radius = 32 * SCALE
        cx, cy = int(center[0] * SCALE), int(center[1] * SCALE)
        width = 12 * SCALE
        steps = max(2, int(80 * progress))
        points = [(cx + math.cos(-math.pi / 2 + math.tau * progress * i / steps) * radius,
                   cy + math.sin(-math.pi / 2 + math.tau * progress * i / steps) * radius)
                  for i in range(steps + 1)]
        pygame.draw.lines(self.canvas, color, False, points, width)
        for point in (points[0], points[-1]):
            pygame.draw.circle(self.canvas, color, (int(point[0]), int(point[1])), width // 2)

    def draw_header(self, now):
        self.text("TIC TAC TOE", WIDTH // 2, 34, 34)
        label = f"vs AI {self.level}"
        self.text(label, WIDTH // 2, 62, 13, LEVEL_COLORS[self.level])
        cards = (("AI (X)", "AI", RED), ("SERI", "Seri", YELLOW), ("KAMU (O)", "Kamu", BLUE))
        for index, (name, key, color) in enumerate(cards):
            x = 20 + index * 138
            lift = self.pulse[key]
            self.box(mix(CARD, color, lift * 0.35), x, 80 - lift * 4, 124, 76, 16, border=mix(CARD, color, 0.25 + lift * 0.6))
            self.text(name, x + 62, 100 - lift * 4, 14, GRAY)
            self.text(str(self.score[key]), x + 62, 130 - lift * 4, 30, color)

    def draw_status(self, now):
        game = self.game
        if game.game_over():
            winner = game.winner()
            status, color = (("AI menang!", RED) if winner == "X" else ("Kamu menang!", BLUE) if winner == "O"
                             else ("Seri!", YELLOW))
        elif game.current_player == "X":
            status, color = "AI sedang berpikir" + "." * (now // 300 % 4), RED
        else:
            status, color = "Giliran kamu", BLUE
        bob = math.sin(now / 250) * 2 if not game.game_over() else 0
        self.text(status, WIDTH // 2, 183 + bob, 20, color)
        if self.streak >= 2:
            self.text(f"Streak menang: {self.streak}  •  Terbaik: {self.best_streak}", WIDTH // 2, 200, 13, YELLOW)

    def draw_board(self, now):
        game, over = self.game, self.game.game_over()
        line = self.winning_line()
        for index in range(9):
            x, y = self.cell_pos(index)
            fill = CARD
            hoverable = not over and game.current_player == "O" and game.board[index] == " "
            if hoverable and self.hover_cell == index:
                fill = HOVER
            if line and index in line:
                glow_amount = 0.5 + 0.5 * math.sin(now / 180)
                fill = mix((70, 62, 45), (110, 94, 52), glow_amount)
            self.box(fill, x, y, CELL, CELL, 20, border=(50, 58, 92))
            center = (x + CELL / 2, y + CELL / 2)
            if game.board[index] != " ":
                player, born = self.marks.get(index, (game.board[index], now - 10_000))
                progress = ease_out_cubic(min(1, (now - born) / ANIMATION))
                if player == "X":
                    self.draw_x(center, progress, RED)
                else:
                    self.draw_o(center, progress, BLUE)
            elif hoverable and self.hover_cell == index:
                self.draw_o(center, 1.0, mix(HOVER, BLUE, 0.3))
        if line:
            start, end = (self.cell_pos(line[0]), self.cell_pos(line[2]))
            sx, sy = (start[0] + CELL / 2) * SCALE, (start[1] + CELL / 2) * SCALE
            ex, ey = (end[0] + CELL / 2) * SCALE, (end[1] + CELL / 2) * SCALE
            progress = ease_out_cubic(min(1, (now - (self.end_time or now)) / 450))
            color = RED if game.board[line[0]] == "X" else BLUE
            tip = (sx + (ex - sx) * progress, sy + (ey - sy) * progress)
            glow(self.canvas, (int(tip[0]), int(tip[1])), 40 * SCALE, color, 90)
            pygame.draw.line(self.canvas, WHITE, (sx, sy), tip, 7 * SCALE)

    def draw_buttons(self, mouse):
        for index, name in enumerate((*LEVELS, "Main Lagi")):
            rect = self.button_rect(index)
            selected = name == self.level
            hover = self.button_at(mouse) == name
            if selected:
                fill, ink = LEVEL_COLORS[name], BG_TOP
            else:
                fill, ink = (HOVER if hover else CARD), WHITE
            if name == "Main Lagi" and hover:
                fill, ink = BLUE, BG_TOP
            self.box(fill, rect.x, rect.y - (2 if hover else 0), rect.w, rect.h, 20)
            self.text(name, rect.centerx, rect.centery - (2 if hover else 0), 13, ink)
        self.text("Klik kotak atau tekan 1-9  •  R: main lagi  •  ESC: keluar", WIDTH // 2, 690, 13, GRAY)

    def draw(self, mouse):
        now = pygame.time.get_ticks()
        self.canvas.blit(self.background, (0, 0))
        offset = (0, 0)
        if self.shake > 0:
            amount = self.shake * 6 * SCALE
            offset = (random.uniform(-amount, amount), random.uniform(-amount, amount))
        stage = self.canvas
        self.canvas = pygame.Surface(stage.get_size(), pygame.SRCALPHA) if offset != (0, 0) else stage
        self.draw_header(now)
        self.draw_status(now)
        self.draw_board(now)
        self.draw_buttons(mouse)
        self.particles.draw(self.canvas)
        if self.canvas is not stage:
            stage.blit(self.canvas, (int(offset[0]), int(offset[1])))
            self.canvas = stage
        pygame.transform.smoothscale(self.canvas, (WIDTH, HEIGHT), self.screen)
        pygame.display.flip()

    # ---------- loop ----------
    def handle_click(self, position):
        button = self.button_at(position)
        if button:
            if button in LEVELS:
                self.level = button
                self.streak = 0
            self.restart()
        elif not self.game.game_over() and self.game.current_player == "O":
            move = self.cell_at(position)
            if move in self.game.legal_moves():
                self.play_move(move)

    def run(self):
        while self.running:
            dt = min(self.clock.tick(60) / 1000, 0.05)
            mouse = pygame.mouse.get_pos()
            self.hover_cell = self.cell_at(mouse)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif event.key == pygame.K_r:
                        self.restart()
                    elif pygame.K_1 <= event.key <= pygame.K_9 or pygame.K_KP1 <= event.key <= pygame.K_KP9:
                        number = event.key - (pygame.K_1 if event.key <= pygame.K_9 else pygame.K_KP1)
                        # urutan keypad: 7-8-9 di atas, sama seperti tampilan papan
                        if event.key >= pygame.K_KP1:
                            number = (6 - (number // 3) * 3) + number % 3
                        if not self.game.game_over() and self.game.current_player == "O" \
                                and number in self.game.legal_moves():
                            self.play_move(number)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)

            if not self.game.game_over() and self.game.current_player == "X":
                if self.ai_time is None:
                    self.ai_time = pygame.time.get_ticks() + AI_DELAY
                elif pygame.time.get_ticks() >= self.ai_time:
                    self.play_move(choose_move(self.game, self.level, self.agent))
                    self.ai_time = None

            self.shake = max(0.0, self.shake - dt * 2.5)
            for key in self.pulse:
                self.pulse[key] = max(0.0, self.pulse[key] - dt * 1.6)
            self.particles.update(dt)
            self.draw(mouse)
        pygame.quit()
        sys.exit()


def main():
    TicTacToeApp().run()


if __name__ == "__main__":
    main()
