"""Writes the policies as weights.
   python3 write_weights.py                              -> claude_snake_basic.npz, claude_snake_tail.npz
   python3 write_weights.py --into path/online_model.weights.h5
                                                         -> also claude_snake_tail.weights.h5 (Keras layout)"""
import argparse
from snake_env import FEAT
from snake_weight_writer import write_from_scratch, save_npz, save_into_checkpoint

L, S, R = 0, 1, 2


def vote(a, v):
    out = [0, 0, 0]
    out[a] = v
    return out


# danger + food: 7 rules
BASIC = []
for a, n in enumerate("lsr"):
    BASIC.append({"w": {f"danger_{n}": 1}, "votes": vote(a, -20)})            # never hit wall/body
BASIC += [{"w": {"food_ahead": 1}, "votes": vote(S, 1)},
          {"w": {"food_left": 1}, "votes": vote(L, 1)},
          {"w": {"food_right": 1}, "votes": vote(R, 1)},
          {"w": {"food_behind": 1}, "votes": [0.4, 0, 0.4]}]                  # food behind: turn

# + keep a path to the own tail: 3 rules
TAIL = [{"w": {f"tail_{n}": 1}, "votes": vote(a, 4)} for a, n in enumerate("lsr")]

POLICIES = {"basic": BASIC, "tail": BASIC + TAIL}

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
        save_into_checkpoint(write_from_scratch(POLICIES["tail"], FEAT), args.into, "claude_snake_tail.weights.h5")
        print("wrote claude_snake_tail.weights.h5 (Keras layout, copied from", args.into + ")")
