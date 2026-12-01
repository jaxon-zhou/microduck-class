"""An optional 36-value Q table learned from actual MuJoCo greeting episodes."""

import argparse
import json
import random
from pathlib import Path
from time import perf_counter

import numpy as np

from sim.course import build_model, run

ANGLES = np.array([-0.51, -0.415, -0.325, 0.325, 0.415, 0.51])


class GreetingAgent:
    def __init__(self, table, rng=None, epsilon=0):
        self.table = table
        self.rng = rng
        self.epsilon = epsilon
        self.previous = None

    def update(self, reward, future):
        state, action, _, _ = self.previous
        self.table[state, action] += 0.35 * (
            reward + 0.8 * future - self.table[state, action]
        )

    def __call__(self, obs, params):
        state = int(np.argmin(abs(ANGLES - obs.target_angle)))
        if self.previous is not None:
            old_state, action, station, start = self.previous
            arrived = station != obs.station_number
            if not arrived and obs.time - start < 0.74 - 1e-9:
                return 0.0, float(ANGLES[action])
            if self.rng is not None:
                self.update(1.0 if arrived else -0.25, self.table[state].max())
        if self.rng is not None and self.rng.random() < self.epsilon:
            action = self.rng.randrange(len(ANGLES))
        else:
            action = int(np.argmax(self.table[state]))
        self.previous = (state, action, obs.station_number, obs.time)
        return 0.0, float(ANGLES[action])

    def finish(self, success):
        if self.rng is not None and self.previous is not None:
            self.update(1.0 if success else -0.25, 0)
        self.previous = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=60)
    parser.add_argument("--out", type=Path, default=Path("runs/q-learning"))
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("episodes must be positive")
    args.out.mkdir(exist_ok=True, parents=True)
    model = build_model()
    table = np.zeros((6, 6))
    rng = random.Random(17)
    train = []
    start = perf_counter()
    for i in range(args.episodes):
        agent = GreetingAgent(table, rng, max(0.12, 0.8 * (1 - i / args.episodes)))
        row = run(model, "welcome", i % 50, policy=agent)
        agent.finish(row["success"])
        train.append(dict(episode=i + 1, seed=i % 50, score=row["score"]))
    (args.out / "table.json").write_text(
        json.dumps(table.tolist(), indent=2), encoding="utf-8"
    )
    (args.out / "training.json").write_text(
        json.dumps(
            dict(
                wall_s=round(perf_counter() - start, 2),
                episodes=train,
                exploration_seed=17,
            ),
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved {table.size} Q values in {perf_counter()-start:.2f}s")


if __name__ == "__main__":
    main()
