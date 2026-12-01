"""Latih Q-Table Medium melawan lawan acak dan kebijakan taktikal."""

import argparse
import random
from pathlib import Path

from ai import QAgent, easy_move, winning_move
from game import TicTacToe


def train(episodes, output):
    agent = QAgent(learning_rate=0.16, discount=0.92, exploration=0.3)
    results = {"win": 0, "draw": 0, "loss": 0}

    for episode in range(episodes):
        game = TicTacToe()
        learner = "X" if episode % 2 == 0 else "O"
        trajectory = []
        while not game.game_over():
            if game.current_player == learner:
                state = agent.state_key(game, learner)
                move = agent.choose_move(game, learner, explore=agent.exploration)
                trajectory.append((state, move))
            else:
                move = _opponent_move(game, episode)
            game.make_move(move)

        winner = game.winner()
        reward = 1.0 if winner == learner else 0.25 if winner is None else -1.0
        agent.learn_episode(trajectory, reward)
        results["win" if winner == learner else "loss" if winner else "draw"] += 1
        agent.exploration = max(0.04, 0.3 * (1 - episode / max(episodes, 1)))

    agent.save(output)
    return results, len(agent.q_table)


def _opponent_move(game, episode):
    if episode % 2 == 0:
        win = winning_move(game, game.current_player)
        if win is not None:
            return win
        block = winning_move(game, "O" if game.current_player == "X" else "X")
        if block is not None and random.random() < 0.65:
            return block
    return easy_move(game)


def main():
    parser = argparse.ArgumentParser(description="Latih Q-Learning Tic Tac Toe")
    parser.add_argument("--episodes", type=int, default=30000)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "models" / "medium.json")
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("--episodes harus lebih besar dari 0")
    results, states = train(args.episodes, args.output)
    print(f"Training selesai: {args.episodes:,} game, {states:,} state")
    print(f"Menang {results['win']:,} | Seri {results['draw']:,} | Kalah {results['loss']:,}")
    print(f"Model: {args.output}")


if __name__ == "__main__":
    main()
