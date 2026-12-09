"""Plays the written network (greedy on expected return, noise off, ties -> lowest action index).
   python3 play.py                         -> evaluate both policies over 300 seeded games
   python3 play.py --render SEED           -> watch one game in the terminal
   python3 play.py --weights claude_snake_basic.npz --render 5 --delay 0.1"""
import argparse, time
import numpy as np
from snake_env import Snake
from snake_weight_writer import load_npz, forward, q_values


def act(W, g):
    q = q_values(forward(W, g.obs()[None]))[0]
    return int(np.flatnonzero(q >= q.max() - 1e-6)[0])  # exact ties -> lowest action index, same on every machine


def evaluate(W, games):
    sc, reasons = [], {}
    for sd in range(games):
        g = Snake(sd)
        while not g.done:
            g.step(act(W, g))
        sc.append(g.apples)
        reasons[g.end_reason] = reasons.get(g.end_reason, 0) + 1
    return np.array(sc), reasons


def watch(W, seed, delay):
    g = Snake(seed)
    while not g.done:
        print("\033[2J\033[H" + g.render() + f"\n\nseed {seed}  apples {g.apples}  steps {g.steps}")
        time.sleep(delay)
        g.step(act(W, g))
    print("\033[2J\033[H" + g.render() + f"\n\nseed {seed}  apples {g.apples}  steps {g.steps}  -> {g.end_reason}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default=None)
    ap.add_argument("--games", type=int, default=300)
    ap.add_argument("--render", type=int, default=None, metavar="SEED")
    ap.add_argument("--delay", type=float, default=0.05)
    a = ap.parse_args()
    if a.render is not None:
        watch(load_npz(a.weights or "claude_snake_tail.npz"), a.render, a.delay)
    else:
        for path in ([a.weights] if a.weights else ["claude_snake_basic.npz", "claude_snake_tail.npz"]):
            sc, reasons = evaluate(load_npz(path), a.games)
            ci = 1.96 * sc.std() / np.sqrt(len(sc))
            print(f"{path:26s} apples: mean {sc.mean():.1f} ± {ci:.1f}  median {np.median(sc):.0f}  "
                  f"max {sc.max()} (seed {int(sc.argmax())})  ({a.games} games)  endings {reasons}")
