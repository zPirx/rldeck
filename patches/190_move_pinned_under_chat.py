#!/usr/bin/env python3
"""Reorder: move the Pinned <Section> block to directly below Chat (Chat -> Pinned -> Compactions). Pure block move. (v2: blank-line boundaries, real \\n\\n between sections.)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "ContextPanel.tsx"
BAK = ROOT / "docs" / ".bak" / "ContextPanel.tsx.pre190.bak"

CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"

PINNED_OPEN = '      <Section title="Pinned" indent defaultOpen={pinnedRows.length > 0}'
CHAT_OPEN   = '      <Section title="Chat" defaultOpen'
COMP_OPEN   = '      <Section title="Compactions" indent defaultOpen={summaries.length > 0}'


def main():
    dry = "--dry-run" in sys.argv
    revert = "--revert" in sys.argv
    if revert:
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print(f"REVERTED {CHECK}"); return

    src = TGT.read_text()

    for label, needle in (("PINNED_OPEN", PINNED_OPEN), ("CHAT_OPEN", CHAT_OPEN), ("COMP_OPEN", COMP_OPEN)):
        if src.count(needle) != 1:
            print(f"{CROSS} ABORT (nothing written): {label} x{src.count(needle)}"); return

    # Pinned block = from PINNED_OPEN up to (not including) CHAT_OPEN.
    # This captures the block + whatever blank line(s) separate it from Chat.
    i = src.find(PINNED_OPEN)
    j = src.find(CHAT_OPEN)
    if not (i < j):
        print(f"{CROSS} ABORT (nothing written): Pinned not before Chat (i={i}, j={j})"); return
    pinned_block = src[i:j]  # ends with </Section>\n\n (blank-line separator preserved)
    if "</Section>" not in pinned_block:
        print(f"{CROSS} ABORT (nothing written): no </Section> in captured Pinned block"); return

    # Remove Pinned from its old spot. Chat now directly follows Pinned's predecessor.
    without = src[:i] + src[j:]

    # Insert Pinned immediately before Compactions (which directly follows Chat's close).
    if without.count(COMP_OPEN) != 1:
        print(f"{CROSS} ABORT (nothing written): COMP_OPEN x{without.count(COMP_OPEN)} after removal"); return
    out = without.replace(COMP_OPEN, pinned_block + COMP_OPEN, 1)

    # Invariants
    for label, needle in (("Pinned", PINNED_OPEN), ("Chat", CHAT_OPEN), ("Compactions", COMP_OPEN)):
        if out.count(needle) != 1:
            print(f"{CROSS} ABORT (nothing written): post-move {label} x{out.count(needle)}"); return
    if len(out) != len(src):
        print(f"{CROSS} ABORT (nothing written): length drift {len(out)-len(src)} (move must be byte-neutral)"); return
    if not (out.find(CHAT_OPEN) < out.find(PINNED_OPEN) < out.find(COMP_OPEN)):
        print(f"{CROSS} ABORT (nothing written): order not Chat<Pinned<Compactions"); return

    if dry:
        print(f"{GLASS} DRY RUN OK {CHECK}  Pinned ({len(pinned_block)} chars incl. separator) -> below Chat; order Chat<Pinned<Compactions; byte-neutral")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TGT.write_text(out)
    print(f"APPLIED {CHECK}  Pinned moved below Chat -> ContextPanel.tsx; .bak written (byte-neutral)")


if __name__ == "__main__":
    main()
