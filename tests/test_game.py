import unittest

from game import TicTacToe


class GameTests(unittest.TestCase):
    def test_move_switches_player_and_rejects_occupied_cell(self):
        game = TicTacToe()
        self.assertTrue(game.make_move(0))
        self.assertEqual(game.current_player, "O")
        self.assertFalse(game.make_move(0))

    def test_detects_winner_and_stops_game(self):
        game = TicTacToe()
        for move in (0, 3, 1, 4, 2):
            game.make_move(move)
        self.assertEqual(game.winner(), "X")
        self.assertTrue(game.game_over())
        self.assertFalse(game.make_move(5))

    def test_detects_draw(self):
        game = TicTacToe()
        for move in (0, 1, 2, 4, 3, 5, 7, 6, 8):
            game.make_move(move)
        self.assertTrue(game.is_draw())


if __name__ == "__main__":
    unittest.main()
