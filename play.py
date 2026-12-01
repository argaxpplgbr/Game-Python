"""Main Tic Tac Toe melawan AI di terminal."""

from ai import QAgent, choose_move
from game import TicTacToe


def play():
    agent = QAgent(exploration=0)
    agent.load("models/medium.json")
    score = {"AI": 0, "Kamu": 0, "Seri": 0}
    difficulty = "Hard"

    while True:
        game = TicTacToe()
        while not game.game_over():
            game.display()
            if game.current_player == "X":
                move = choose_move(game, difficulty, agent)
                print(f"AI ({difficulty}) memilih {move + 1}")
            else:
                try:
                    move = int(input("Langkah kamu (1-9): ")) - 1
                except ValueError:
                    print("Masukkan angka 1 sampai 9.")
                    continue
                if move not in game.legal_moves():
                    print("Kotak itu tidak tersedia.")
                    continue
            game.make_move(move)

        game.display()
        winner = game.winner()
        if winner == "X":
            print("AI menang.")
            score["AI"] += 1
        elif winner == "O":
            print("Kamu menang.")
            score["Kamu"] += 1
        else:
            print("Permainan seri.")
            score["Seri"] += 1
        print("Skor:", score)
        selected = input("Level Easy / Medium / Hard (Enter untuk tetap), atau q untuk keluar: ").strip().lower()
        if selected == "q":
            break
        if selected in {"easy", "medium", "hard"}:
            difficulty = selected.title()


if __name__ == "__main__":
    play()
