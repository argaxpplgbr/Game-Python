"""Kebijakan AI: acak, Q-Learning, dan Minimax."""

import json
import random
from pathlib import Path


class QAgent:
    def __init__(self, learning_rate=0.12, discount=0.9, exploration=0.15):
        self.learning_rate = learning_rate
        self.discount = discount
        self.exploration = exploration
        self.q_table = {}

    @staticmethod
    def state_key(game, player):
        opponent = "O" if player == "X" else "X"
        return "".join("X" if cell == player else "O" if cell == opponent else "-" for cell in game.board)

    def choose_move(self, game, player=None, explore=None):
        player = player or game.current_player
        moves = game.legal_moves()
        if not moves:
            return None
        if explore is None:
            explore = self.exploration
        if random.random() < explore:
            return random.choice(moves)
        values = self.q_table.get(self.state_key(game, player), {})
        best = max(values.get(str(move), 0.0) for move in moves)
        return random.choice([move for move in moves if values.get(str(move), 0.0) == best])

    def learn_episode(self, trajectory, reward):
        for index, (state, action) in enumerate(trajectory):
            value = reward * (self.discount ** (len(trajectory) - index - 1))
            actions = self.q_table.setdefault(state, {})
            old = actions.get(str(action), 0.0)
            actions[str(action)] = old + self.learning_rate * (value - old)

    def save(self, filename):
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.q_table, indent=2), encoding="utf-8")

    def load(self, filename):
        path = Path(filename)
        if path.exists():
            self.q_table = json.loads(path.read_text(encoding="utf-8"))
            return True
        return False


def winning_move(game, player):
    for move in game.legal_moves():
        game.board[move] = player
        won = game.winner() == player
        game.board[move] = " "
        if won:
            return move
    return None


def easy_move(game):
    moves = game.legal_moves()
    win = winning_move(game, game.current_player)
    if win is not None and random.random() < 0.35:
        return win
    return random.choice(moves)


def medium_move(game, agent):
    player = game.current_player
    win = winning_move(game, player)
    if win is not None:
        return win
    block = winning_move(game, "O" if player == "X" else "X")
    if block is not None and random.random() < 0.8:
        return block
    return agent.choose_move(game, player, explore=0.04)


def minimax_move(game):
    player = game.current_player
    opponent = "O" if player == "X" else "X"

    def score(turn, depth):
        winner = game.winner()
        if winner == player:
            return 10 - depth
        if winner == opponent:
            return depth - 10
        moves = game.legal_moves()
        if not moves:
            return 0
        scores = []
        for move in moves:
            game.board[move] = turn
            scores.append(score(opponent if turn == player else player, depth + 1))
            game.board[move] = " "
        return max(scores) if turn == player else min(scores)

    moves = game.legal_moves()
    best_move = moves[0]
    best_score = float("-inf")
    for move in moves:
        game.board[move] = player
        value = score(opponent, 1)
        game.board[move] = " "
        if value > best_score:
            best_move, best_score = move, value
    return best_move


def choose_move(game, difficulty, agent):
    if difficulty == "Easy":
        return easy_move(game)
    if difficulty == "Medium":
        return medium_move(game, agent)
    return minimax_move(game)
