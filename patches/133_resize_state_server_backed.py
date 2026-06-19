#!/usr/bin/env python3
"""133: persist Context-panel section resize heights server-side too (usePersistentState),
live drag stays local, one debounced PUT on mouseup. Completes 132's layout persistence."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
BAK    = ROOT / "docs/.bak" / "ContextPanel.tsx.pre133.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

OLD = '''function useResizable(initial: number, key: string) {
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

NEW = '''function useResizable(initial: number, key: string) {
  const [stored, setStored] = usePersistentState<number>(`rldeck_cm_resize_${key}`, initial);
  const [h, setH] = useState<number>(stored);
  const hRef = useRef(h);
  hRef.current = h;
  useEffect(() => { setH(stored); }, [stored]);  // adopt the server value once it loads
  const onDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = hRef.current;
    const move = (ev: MouseEvent) => setH(Math.max(90, startH + (ev.clientY - startY)));
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
      setStored(hRef.current);  // persist final height only (one debounced PUT)
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  }, [setStored]);
  return { h, onDown };
}'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{CHECK} REVERTED {TARGET.name}")
        else:
            print(f"{CROSS} ABORT (nothing written): no .pre133 .bak")
        return
    src = TARGET.read_text(encoding="utf-8")
    c = src.count(OLD)
    if c != 1:
        print(f"{CROSS} ABORT (nothing written): useResizable anchor count {c} != 1")
        return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - useResizable -> server-backed (local drag, persist on mouseup)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TARGET.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")
    print(f"{CHECK} APPLIED 133 - {TARGET.name}: resize heights server-persisted; .bak -> {BAK.name}")

main()
