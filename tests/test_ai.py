import tempfile
import unittest
from pathlib import Path

from ai import QAgent, minimax_move
from game import TicTacToe


class AITests(unittest.TestCase):
    def test_minimax_takes_immediate_win(self):
        game = TicTacToe()
        game.board = ["X", "X", " ", "O", "O", " ", " ", " ", " "]
        game.current_player = "X"
        self.assertEqual(minimax_move(game), 2)

    def test_minimax_blocks_forced_loss(self):
        game = TicTacToe()
        game.board = ["O", "O", " ", "X", " ", " ", "X", " ", " "]
        game.current_player = "X"
        self.assertEqual(minimax_move(game), 2)

    def test_minimax_never_loses_against_every_reply(self):
        def play_out(game):
            if game.game_over():
                return game.winner()
            if game.current_player == "X":
                game.make_move(minimax_move(game))
                return play_out(game)
            outcomes = set()
            for move in game.legal_moves():
                game.make_move(move)
                outcomes.add(play_out(game))
                game.board[move] = " "
                game.current_player = "O"
            return "X" if "X" in outcomes else "O" if "O" in outcomes else None

        self.assertNotEqual(play_out(TicTacToe()), "O")

    def test_q_table_save_and_load(self):
        agent = QAgent()
        agent.q_table = {"X--------": {"0": 0.75}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "table.json"
            agent.save(path)
            loaded = QAgent()
            self.assertTrue(loaded.load(path))
            self.assertEqual(loaded.q_table, agent.q_table)


if __name__ == "__main__":
    unittest.main()
