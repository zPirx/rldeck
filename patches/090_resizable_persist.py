#!/usr/bin/env python3
"""090: persist useResizable container heights to localStorage (ContextPanel Instructions/Chat)."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"

OLD_FN = '''function useResizable(initial: number) {
  const [h, setH] = useState(initial);
  const hRef = useRef(h);
  hRef.current = h;
  const onDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = hRef.current;
    const move = (ev: MouseEvent) => setH(Math.max(90, startH + (ev.clientY - startY)));
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  }, []);
  return { h, onDown };
}'''
NEW_FN = '''function useResizable(initial: number, key: string) {
  const _k = `cm_resize_${key}`;
  const [h, setH] = useState<number>(() => {
    const v = localStorage.getItem(_k); const n = v ? Number(v) : NaN;
    return Number.isFinite(n) ? n : initial;
  });
  const hRef = useRef(h);
  hRef.current = h;
  const onDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = hRef.current;
    const move = (ev: MouseEvent) => setH(Math.max(90, startH + (ev.clientY - startY)));
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
      try { localStorage.setItem(_k, String(hRef.current)); } catch {}
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  }, []);
  return { h, onDown };
}'''

EDITS = [
    (OLD_FN, NEW_FN),
    ("  const instr = useResizable(200);", '  const instr = useResizable(200, "instr");'),
    ("  const chat = useResizable(320);", '  const chat = useResizable(320, "chat");'),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    b = BAK / (F.name + ".pre090.bak")
    if mode == "--revert":
        if b.exists():
            shutil.copy2(b, F); print("\u2705 REVERTED: ContextPanel.tsx from docs/.bak/")
        return
    src = F.read_text()
    for old, _ in EDITS:
        if src.count(old) != 1:
            print(f"\u274c ABORT (nothing written): anchor matched {src.count(old)}x (expected 1): {old[:48]!r}")
            sys.exit(1)
    out = src
    for old, new in EDITS:
        out = out.replace(old, new, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 3 anchors matched (1 each) [TS validated by Vite on save]")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, b)
    F.write_text(out)
    print("\u2705 APPLIED: ContextPanel.tsx <- useResizable persists height (3 anchors, .bak saved)")

main()
