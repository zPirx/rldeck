#!/usr/bin/env python3
"""dump_weights - a Keras .weights.h5 checkpoint -> a readable dump of every tensor in it.

Writes into a folder beside the checkpoint (or --out):
  summary.md      one row per tensor: path, shape, dtype, count, min, max, mean, std, zero share;
                  short enough to paste into a chat
  values/*.txt    every tensor printed whole, one file each
  weights.npz     every tensor as a numpy array, keyed by its path

usage:
  python3 dump_weights.py <file.weights.h5> [--out DIR] [--optimizer] [--precision N]
"""
import argparse
import re
import sys
from pathlib import Path

import h5py
import numpy as np


def tensors(h5, with_optimizer):
    """an open h5 file -> (path, array) for each dataset, in file order; optimizer state only when asked."""
    found = []

    def visit(name, obj):
        if isinstance(obj, h5py.Dataset):
            if name.startswith("optimizer") and not with_optimizer:
                return
            found.append((name, obj[()]))

    h5.visititems(visit)
    return found


def stats_row(name, a):
    """a tensor -> one markdown table row of its shape and statistics."""
    a = np.asarray(a)
    if a.size == 0 or not np.issubdtype(a.dtype, np.number):
        return "| `%s` | %s | %s | %d | - | - | - | - | - |" % (name, tuple(a.shape), a.dtype, a.size)
    f = a.astype(np.float64)
    return "| `%s` | %s | %s | %d | %.4g | %.4g | %.4g | %.4g | %.1f%% |" % (
        name, tuple(a.shape), a.dtype, a.size, f.min(), f.max(), f.mean(), f.std(), 100.0 * np.mean(f == 0))


def attrs_lines(h5):
    """an open h5 file -> one line per attribute on the file or any group, as Keras keeps its metadata there."""
    lines = []

    def visit(name, obj):
        for k, v in obj.attrs.items():
            lines.append("- `%s` %s = %s" % (name or "/", k, v))

    for k, v in h5.attrs.items():
        lines.append("- `/` %s = %s" % (k, v))
    h5.visititems(visit)
    return lines


def main(argv):
    ap = argparse.ArgumentParser(description="dump a Keras .weights.h5 checkpoint")
    ap.add_argument("file", type=Path, help="the .weights.h5 file")
    ap.add_argument("--out", type=Path, default=None, help="dump folder; default weights_dump beside the file")
    ap.add_argument("--optimizer", action="store_true", help="include the optimizer state")
    ap.add_argument("--precision", type=int, default=5, help="digits printed in values/*.txt")
    a = ap.parse_args(argv)

    out = a.out or a.file.parent / "weights_dump"
    (out / "values").mkdir(parents=True, exist_ok=True)
    with h5py.File(a.file, "r") as h5:
        found = tensors(h5, a.optimizer)
        attrs = attrs_lines(h5)

    total = sum(int(np.asarray(t).size) for _, t in found)
    rows = ["# weights of " + str(a.file), "",
            "%d tensor(s), %d value(s)%s" % (len(found), total, "" if a.optimizer else ", optimizer state left out"), "",
            "| path | shape | dtype | count | min | max | mean | std | zero |",
            "|---|---|---|---|---|---|---|---|---|"]
    rows += [stats_row(n, t) for n, t in found]
    if attrs:
        rows += ["", "## attributes", ""] + attrs
    (out / "summary.md").write_text("\n".join(rows) + "\n", encoding="utf-8")

    np.set_printoptions(threshold=sys.maxsize, linewidth=160, precision=a.precision, suppress=True)
    for n, t in found:
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "__", n)
        (out / "values" / (safe + ".txt")).write_text(
            "%s  shape %s  dtype %s\n%s\n" % (n, tuple(np.asarray(t).shape), np.asarray(t).dtype, np.array2string(np.asarray(t))),
            encoding="utf-8")
    np.savez(out / "weights.npz", **{n: np.asarray(t) for n, t in found})

    print("\n".join(rows))
    print("\nwrote %s, %d file(s) in %s, and %s" % (out / "summary.md", len(found), out / "values", out / "weights.npz"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
