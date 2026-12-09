#!/usr/bin/env bash
# Creates the hand-written snake agent (game, weight writer, weights, player) and runs a check.
# Usage: bash install_claude_snake.sh [target_dir]
set -euo pipefail
DEST="${1:-/home/dave/Progs/rldeck/tests/claude_snake}"
mkdir -p "$DEST"
cd "$DEST"

# ------------------------------------------------------------------ 1. the game
cat > snake_env.py <<'EOF'
"""10x10 snake with relative actions: 0 = turn left, 1 = straight, 2 = turn right.

Rules: start length 3 at the middle-left heading east; eating grows by 1; hitting a wall or
the body ends the game (moving into the current tail cell is allowed unless eating, because
the tail moves away); more than 200 steps without food ends the game; filling the board wins.

obs() returns the 38-feature vector the written network reads:
  0-2   danger next cell (left, straight, right)        3-5   danger two cells away
  6-9   heading one-hot (N, E, S, W)                    10-13 food ahead / behind / left / right
  14-15 food offset forward / right (normalised)        16-18 free run length to obstacle (l, s, r)
  19-21 reachable free area after each move (flood fill, fraction of free cells)
  22-24 own tail still reachable after each move        25    snake length / 100
  26-33 body visible on 8 relative rays                 34-37 distance to wall N, E, S, W
"""
import numpy as np
from collections import deque

DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]  # N E S W as (row, col)
N = 10

FEAT = dict(danger_l=0, danger_s=1, danger_r=2, danger2_l=3, danger2_s=4, danger2_r=5,
            food_ahead=10, food_behind=11, food_left=12, food_right=13,
            ray_l=16, ray_s=17, ray_r=18, area_l=19, area_s=20, area_r=21,
            tail_l=22, tail_s=23, tail_r=24, length=25)


class Snake:
    def __init__(s, seed):
        s.rng = np.random.default_rng(seed)
        s.body = deque([(5, 4), (5, 3), (5, 2)])
        s.h = 1
        s.place_food()
        s.apples = 0
        s.since = 0
        s.steps = 0
        s.done = False
        s.end_reason = None

    def place_food(s):
        occ = set(s.body)
        free = [(r, c) for r in range(N) for c in range(N) if (r, c) not in occ]
        s.food = free[s.rng.integers(len(free))] if free else None

    def blocked(s, p, ignore_tail=True):
        r, c = p
        if not (0 <= r < N and 0 <= c < N):
            return True
        body = list(s.body)[:-1] if ignore_tail else list(s.body)
        return p in body

    def step(s, a):
        s.h = (s.h + (a - 1)) % 4
        hr, hc = s.body[0]
        dr, dc = DIRS[s.h]
        nh = (hr + dr, hc + dc)
        eat = nh == s.food
        s.steps += 1
        if s.blocked(nh, ignore_tail=not eat):
            s.done, s.end_reason = True, "collision"
            return
        s.body.appendleft(nh)
        if eat:
            s.apples += 1
            s.since = 0
            s.place_food()
            if s.food is None:
                s.done, s.end_reason = True, "board filled"
        else:
            s.body.pop()
            s.since += 1
        if s.since > 200:
            s.done, s.end_reason = True, "starved/looping"

    # ---------------- observation ----------------
    def _sim(s, a):
        h = (s.h + (a - 1)) % 4
        hr, hc = s.body[0]
        dr, dc = DIRS[h]
        nh = (hr + dr, hc + dc)
        eat = nh == s.food
        if s.blocked(nh, ignore_tail=not eat):
            return None
        return [nh] + list(s.body)[:(len(s.body) if eat else -1)]

    @staticmethod
    def _flood(body):
        occ = set(body[1:])
        start, tail = body[0], body[-1]
        seen, q, tail_ok = {start}, deque([start]), False
        while q:
            r, c = q.popleft()
            for dr, dc in DIRS:
                p = (r + dr, c + dc)
                if p == tail and p != start:
                    tail_ok = True
                if 0 <= p[0] < N and 0 <= p[1] < N and p not in occ and p not in seen:
                    seen.add(p)
                    q.append(p)
        return len(seen) - 1, tail_ok

    def obs(s):
        x = np.zeros(38)
        hr, hc = s.body[0]
        rel = [(s.h - 1) % 4, s.h, (s.h + 1) % 4]
        for i, d in enumerate(rel):
            dr, dc = DIRS[d]
            x[i] = s.blocked((hr + dr, hc + dc))
            x[3 + i] = s.blocked((hr + 2 * dr, hc + 2 * dc))
            k = 1
            while not s.blocked((hr + k * dr, hc + k * dc)):
                k += 1
            x[16 + i] = (k - 1) / (N - 1)
            b = s._sim(i)
            if b is not None:
                area, tail_ok = s._flood(b)
                free = N * N - len(b)
                x[19 + i] = area / max(free, 1)
                x[22 + i] = float(tail_ok or len(b) <= 3)
        x[6 + s.h] = 1
        fr, fc = s.food
        v = (fr - hr, fc - hc)
        fwd = v[0] * DIRS[s.h][0] + v[1] * DIRS[s.h][1]
        rt = v[0] * DIRS[(s.h + 1) % 4][0] + v[1] * DIRS[(s.h + 1) % 4][1]
        x[10], x[11], x[12], x[13] = fwd > 0, fwd < 0, rt < 0, rt > 0
        x[14], x[15] = fwd / (N - 1), rt / (N - 1)
        x[25] = len(s.body) / (N * N)
        for j in range(8):
            d = DIRS[(s.h + j // 2) % 4]
            e = DIRS[(s.h + j // 2 + 1) % 4] if j % 2 else (0, 0)
            dr, dc = d[0] + e[0], d[1] + e[1]
            k = 1
            while 0 <= hr + k * dr < N and 0 <= hc + k * dc < N:
                if (hr + k * dr, hc + k * dc) in s.body:
                    x[26 + j] = 1
                    break
                k += 1
        x[34:38] = [hr / (N - 1), (N - 1 - hc) / (N - 1), (N - 1 - hr) / (N - 1), hc / (N - 1)]
        return x

    def render(s):
        g = [["."] * N for _ in range(N)]
        for r, c in s.body:
            g[r][c] = "o"
        g[s.body[0][0]][s.body[0][1]] = "H"
        g[s.body[-1][0]][s.body[-1][1]] = "T"
        if s.food:
            g[s.food[0]][s.food[1]] = "*"
        return "\n".join(" ".join(row) for row in g)
EOF

# ------------------------------------------------------------------ 2. weight writer
cat > snake_weight_writer.py <<'EOF'
"""Compiles rule programs into weights for the Rainbow/C51 network
   38 -> dense 256 -> noisy 256 -> noisy 128 -> dense 128 -> dense 153 (3 actions x 51 atoms).
Rule k: h_k = relu(w_k . x + b_k), votes v_k[a]. Action score s_a = sum_k v_k[a] h_k.
Scores are carried as relu(+s), relu(-s) and written into the atom logits as beta*s_a*c_z,
so the expected return rises monotonically with s_a for any linear support."""
import numpy as np, shutil

A, Z, NIN = 3, 51, 38
C = (np.arange(Z) - (Z - 1) / 2) / ((Z - 1) / 2)
SHAPES = {
    "layers/dense/vars/0": (38, 256), "layers/dense/vars/1": (256,),
    "layers/noisy_dense/vars/0": (256, 256), "layers/noisy_dense/vars/1": (256,),
    "layers/noisy_dense/vars/2": (256, 256), "layers/noisy_dense/vars/3": (256,),
    "layers/noisy_dense_1/vars/0": (256, 128), "layers/noisy_dense_1/vars/1": (128,),
    "layers/noisy_dense_1/vars/2": (256, 128), "layers/noisy_dense_1/vars/3": (128,),
    "layers/dense_1/vars/0": (128, 128), "layers/dense_1/vars/1": (128,),
    "layers/dense_2/vars/0": (128, 153), "layers/dense_2/vars/1": (153,),
}


def compile_rules(rules, feat):
    K = len(rules)
    W1, b1, V = np.zeros((NIN, K)), np.zeros(K), np.zeros((K, A))
    for k, r in enumerate(rules):
        for name, c in r["w"].items():
            W1[feat[name], k] = c
        b1[k] = r.get("b", 0.0)
        V[k] = r["votes"]
    return W1, b1, V


def _place(W, l1, l2, l3, l4, W1c, b1c, V, beta):
    d, nd, nd1 = "layers/dense/vars/", "layers/noisy_dense/vars/", "layers/noisy_dense_1/vars/"
    d1, d2 = "layers/dense_1/vars/", "layers/dense_2/vars/"
    W[d + "0"][:, l1] = W1c
    W[d + "1"][l1] = b1c
    W[nd + "0"][l1, :] = 0; W[nd + "2"][l1, :] = 0
    W[nd + "0"][:, l2] = 0; W[nd + "2"][:, l2] = 0; W[nd + "1"][l2] = 0; W[nd + "3"][l2] = 0
    for a in range(A):
        W[nd + "0"][l1, l2[2 * a]] = V[:, a]
        W[nd + "0"][l1, l2[2 * a + 1]] = -V[:, a]
    W[nd1 + "0"][l2, :] = 0; W[nd1 + "2"][l2, :] = 0
    W[nd1 + "0"][:, l3] = 0; W[nd1 + "2"][:, l3] = 0; W[nd1 + "1"][l3] = 0; W[nd1 + "3"][l3] = 0
    W[nd1 + "0"][l2, l3] = 1.0
    W[d1 + "0"][l3, :] = 0; W[d1 + "0"][:, l4] = 0; W[d1 + "1"][l4] = 0
    W[d1 + "0"][l3, l4] = 1.0
    W[d2 + "0"][l4, :] = 0
    for a in range(A):
        W[d2 + "0"][l4[2 * a], a * Z:(a + 1) * Z] = beta * C
        W[d2 + "0"][l4[2 * a + 1], a * Z:(a + 1) * Z] = -beta * C
    return W


def write_from_scratch(rules, feat, beta=1.0):
    W = {k: np.zeros(s, dtype=np.float32) for k, s in SHAPES.items()}
    W1c, b1c, V = compile_rules(rules, feat)
    six = np.arange(6)
    return _place(W, np.arange(len(rules)), six, six, six, W1c, b1c, V, beta)


def forward(W, X, noise=False, rng=np.random.default_rng(0)):
    relu = lambda t: np.maximum(t, 0)
    f = lambda e: np.sign(e) * np.sqrt(np.abs(e))

    def noisy(h, p):
        mw, mb, sw, sb = (W[p + str(i)] for i in range(4))
        if not noise:
            return h @ mw + mb
        ei, eo = f(rng.standard_normal(mw.shape[0])), f(rng.standard_normal(mw.shape[1]))
        return h @ (mw + sw * np.outer(ei, eo)) + mb + sb * eo

    h = relu(X @ W["layers/dense/vars/0"] + W["layers/dense/vars/1"])
    h = relu(noisy(h, "layers/noisy_dense/vars/"))
    h = relu(noisy(h, "layers/noisy_dense_1/vars/"))
    h = relu(h @ W["layers/dense_1/vars/0"] + W["layers/dense_1/vars/1"])
    lg = (h @ W["layers/dense_2/vars/0"] + W["layers/dense_2/vars/1"]).reshape(-1, A, Z)
    p = np.exp(lg - lg.max(-1, keepdims=True))
    return p / p.sum(-1, keepdims=True)


def q_values(p, v_min=-10.0, v_max=10.0):
    return p @ np.linspace(v_min, v_max, Z)


def save_npz(W, path):
    np.savez(path, **{k.replace("/", "__"): v for k, v in W.items()})


def load_npz(path):
    z = np.load(path)
    return {k.replace("__", "/"): z[k] for k in z.files}


def save_into_checkpoint(W, src_h5, dst_h5):
    """Copy an existing Keras online_model.weights.h5 and overwrite its tensors."""
    import h5py
    shutil.copy(src_h5, dst_h5)
    with h5py.File(dst_h5, "r+") as f:
        for k, v in W.items():
            assert f[k].shape == v.shape, (k, f[k].shape, v.shape)
            f[k][...] = v.astype(f[k].dtype)
EOF

# ------------------------------------------------------------------ 3. the rule program -> weights
cat > write_weights.py <<'EOF'
"""Writes the two policies as weights.
   python3 write_weights.py                              -> claude_snake_basic.npz, claude_snake_space.npz
   python3 write_weights.py --into path/online_model.weights.h5
                                                         -> also claude_snake_space.weights.h5 (Keras layout)"""
import argparse
import numpy as np
from snake_env import FEAT
from snake_weight_writer import write_from_scratch, save_npz, save_into_checkpoint

L, S, R = 0, 1, 2


def vote(a, v):
    out = [0, 0, 0]
    out[a] = v
    return out


BASIC = []
for a, n in enumerate("lsr"):
    BASIC.append({"w": {f"danger_{n}": 1}, "votes": vote(a, -20)})            # never hit wall/body
BASIC += [{"w": {"food_ahead": 1}, "votes": vote(S, 1)},
          {"w": {"food_left": 1}, "votes": vote(L, 1)},
          {"w": {"food_right": 1}, "votes": vote(R, 1)},
          {"w": {"food_behind": 1}, "votes": [0.4, 0, 0.4]}]                  # food behind: turn

SPACE = []
for a, n in enumerate("lsr"):
    SPACE.append({"w": {f"tail_{n}": 1}, "votes": vote(a, 4)})                 # keep a path to own tail
    SPACE.append({"w": {f"area_{n}": 1}, "votes": vote(a, 3)})                 # prefer open space
    SPACE.append({"w": {f"area_{n}": -6, "length": 6 * 1.5}, "votes": vote(a, -3)})  # area too small
    SPACE.append({"w": {f"ray_{n}": 1}, "votes": vote(a, 0.2)})

POLICIES = {"basic": BASIC, "space": BASIC + SPACE}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--into", help="existing online_model.weights.h5 to copy and overwrite")
    args = ap.parse_args()
    for name, rules in POLICIES.items():
        W = write_from_scratch(rules, FEAT)
        save_npz(W, f"claude_snake_{name}.npz")
        nz = sum(int((v != 0).sum()) for v in W.values())
        print(f"wrote claude_snake_{name}.npz  ({len(rules)} rules, {nz} non-zero of 243609 weights)")
    if args.into:
        save_into_checkpoint(write_from_scratch(POLICIES["space"], FEAT), args.into, "claude_snake_space.weights.h5")
        print("wrote claude_snake_space.weights.h5 (Keras layout, copied from", args.into + ")")
EOF

# ------------------------------------------------------------------ 4. player / evaluator
cat > play.py <<'EOF'
"""Plays the written network (greedy on expected return, noise off).
   python3 play.py                         -> evaluate both policies over 300 seeded games
   python3 play.py --render 78             -> watch one game (seed 78) in the terminal
   python3 play.py --weights claude_snake_basic.npz --render 5 --delay 0.1"""
import argparse, time
import numpy as np
from snake_env import Snake
from snake_weight_writer import load_npz, forward, q_values


def act(W, g):
    return int(q_values(forward(W, g.obs()[None]))[0].argmax())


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
        watch(load_npz(a.weights or "claude_snake_space.npz"), a.render, a.delay)
    else:
        for path in ([a.weights] if a.weights else ["claude_snake_basic.npz", "claude_snake_space.npz"]):
            sc, reasons = evaluate(load_npz(path), a.games)
            ci = 1.96 * sc.std() / np.sqrt(len(sc))
            print(f"{path:26s} apples: mean {sc.mean():.1f} ± {ci:.1f}  median {np.median(sc):.0f}  "
                  f"max {sc.max()}  ({a.games} games)  endings {reasons}")
EOF

# ------------------------------------------------------------------ 5. build weights and check
python3 -c "import numpy" 2>/dev/null || { echo "numpy is required: pip install numpy"; exit 1; }
python3 write_weights.py
python3 play.py
echo
echo "Done. Files in $DEST"
echo "Watch the best game:   cd \"$DEST\" && python3 play.py --render 78"
