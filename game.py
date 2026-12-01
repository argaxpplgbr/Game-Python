"""Aturan inti untuk Tic Tac Toe."""


class TicTacToe:
    WINNING_LINES = (
        (0, 1, 2), (3, 4, 5), (6, 7, 8),
        (0, 3, 6), (1, 4, 7), (2, 5, 8),
        (0, 4, 8), (2, 4, 6),
    )

    def __init__(self):
        self.reset()

    def reset(self):
        self.board = [" "] * 9
        self.current_player = "X"
        return self.board

    def legal_moves(self):
        return [index for index, cell in enumerate(self.board) if cell == " "]

    def make_move(self, position):
        if position not in self.legal_moves() or self.game_over():
            return False
        self.board[position] = self.current_player
        self.current_player = "O" if self.current_player == "X" else "X"
        return True

    def winner(self):
        for a, b, c in self.WINNING_LINES:
            if self.board[a] != " " and self.board[a] == self.board[b] == self.board[c]:
                return self.board[a]
        return None

    def is_draw(self):
        return self.winner() is None and not self.legal_moves()

    def game_over(self):
        return self.winner() is not None or self.is_draw()

    def display(self):
        cells = [str(index + 1) if value == " " else value for index, value in enumerate(self.board)]
        print("\n {} | {} | {}\n---+---+---\n {} | {} | {}\n---+---+---\n {} | {} | {}\n".format(*cells))
