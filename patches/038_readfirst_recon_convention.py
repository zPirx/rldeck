#!/usr/bin/env python3
"""patch038: pin the recon-over-stdin convention in READ_FIRST (s1 rule + s14 scar); anchors re-cut for on-disk line wrap."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs/READ_FIRST_CLAUDE.md"
BAK = ROOT / "docs/.bak/READ_FIRST_CLAUDE.md.pre038.bak"

H1 = "### 1.1 Single-clipboard heredoc (HARD)"
NEW_BULLET = ("- **Recon/probe blocks run via `bash <<'EOF' ... EOF`** (stdin, single paste), "
              "NEVER `cat > /tmp/x.sh` then `bash /tmp/x.sh` - a written-then-run scratch script "
              "breaks auto-send/auto-copy terminals and orphans a file. Only `patches/NN.py` is "
              "ever written to disk.")

A2 = "the always-on toggle removal sat planned for several turns until called out)."
NEW_SCAR = ("- A two-step write-temp-then-run recon script breaks auto-send terminal input - feed "
            "recon to `bash` over stdin as ONE heredoc; never a `/tmp/*.sh` scratch file.")

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return

    src = TARGET.read_text()
    edits = [(H1, NEW_BULLET + "\n\n" + H1, "s1 recon bullet (before 1.1 header)"),
             (A2, A2 + "\n" + NEW_SCAR, "s14 scar")]
    for anchor, _, label in edits:
        n = src.count(anchor)
        if n != 1:
            print("\u274c ABORT (nothing written): anchor [%s] found %d times (want 1)" % (label, n))
            return

    out = src
    for anchor, repl, _ in edits:
        out = out.replace(anchor, repl, 1)

    if mode == "--dry-run":
        print("\U0001f50d 2 anchors matched x1; +%d lines" % (out.count("\n") - src.count("\n")))
        print("\u2705 DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(out)
    print("\u2705 APPLIED: READ_FIRST_CLAUDE.md (s1 bullet + s14 scar); .bak -> %s" % BAK.name)

main(sys.argv)
