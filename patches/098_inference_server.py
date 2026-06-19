#!/usr/bin/env python3
"""patch 098: migrate ALL rldeck_ap_inference localStorage refs (inference opts + the two threshold readers) onto the server-backed hook / /api/settings."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"

EDITS = [
  ("frontend/src/components/workshop/AutopilotPanel.tsx",
'''import { cn } from "@/lib/utils";''',
'''import { cn } from "@/lib/utils";
import { usePersistentState } from "@/hooks/usePersistentState";'''),

  ("frontend/src/components/workshop/AutopilotPanel.tsx",
'''  const [inferenceOpts, setInferenceOpts] = useState<InferenceOpts>(() => {
    try {
      const saved = localStorage.getItem("rldeck_ap_inference");
      return saved ? { ...DEFAULT_INFERENCE, ...JSON.parse(saved) } : DEFAULT_INFERENCE;
    } catch { return DEFAULT_INFERENCE; }
  });''',
'''  const [inferenceOpts, setInferenceOpts] = usePersistentState<InferenceOpts>("rldeck_ap_inference", DEFAULT_INFERENCE);'''),

  ("frontend/src/components/workshop/AutopilotPanel.tsx",
'''  // patch025: persist inference/panel settings (input rows, thinking, etc.)
  useEffect(() => {
    try { localStorage.setItem("rldeck_ap_inference", JSON.stringify(inferenceOpts)); } catch {}
  }, [inferenceOpts]);''',
'''  // patch098: inference settings now persist via usePersistentState (server-backed)'''),

  ("frontend/src/components/workshop/AutopilotPanel.tsx",
'''      try { const _inf = JSON.parse(localStorage.getItem("rldeck_ap_inference") || "{}"); setThreshold(Number(_inf.compact_threshold) || 24000); } catch {}''',
'''      fetch("/api/settings").then(r => r.json()).then(d => setThreshold(Number((d.rldeck_ap_inference || {}).compact_threshold) || 24000)).catch(() => {});'''),

  ("frontend/src/components/workshop/ContextPanel.tsx",
'''    try { const _inf = JSON.parse(localStorage.getItem("rldeck_ap_inference") || "{}"); setThreshold(Number(_inf.compact_threshold) || 24000); } catch { setThreshold(24000); }''',
'''    fetch("/api/settings").then(r => r.json()).then(d => setThreshold(Number((d.rldeck_ap_inference || {}).compact_threshold) || 24000)).catch(() => {});'''),
]

def build():
    file_src = {}
    for rel, old, new in EDITS:
        cur = file_src.get(rel)
        if cur is None:
            cur = (ROOT / rel).read_text(encoding="utf-8")
        if old not in cur:
            return None, "%s: anchor not found (already patched or drift): %r" % (Path(rel).name, old[:42])
        if cur.count(old) != 1:
            return None, "%s: anchor matched %d times (expected 1): %r" % (Path(rel).name, cur.count(old), old[:42])
        file_src[rel] = cur.replace(old, new, 1)
    return file_src, None

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"

    if mode == "--revert":
        done = []
        for rel in {e[0] for e in EDITS}:
            b = BAK_DIR / (Path(rel).name + ".pre098.bak")
            if b.exists():
                shutil.copy2(b, ROOT / rel); done.append(Path(rel).name)
        print(("✅ REVERTED: " + ", ".join(done)) if done else "❌ ABORT (nothing written): no .bak found")
        return

    file_src, err = build()
    if err:
        print("❌ ABORT (nothing written): " + err)
        return

    if mode == "--dry-run":
        print("🔍 5 anchors matched 1x | AutopilotPanel.tsx (x4: import+hook+drop-persist+threshold), ContextPanel.tsx (x1: threshold)")
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for rel in file_src:
        shutil.copy2(ROOT / rel, BAK_DIR / (Path(rel).name + ".pre098.bak"))
        (ROOT / rel).write_text(file_src[rel], encoding="utf-8")
    print("✅ APPLIED: rldeck_ap_inference fully off localStorage -> server (%d files); input rows + thinking now reboot-proof" % len(file_src))

if __name__ == "__main__":
    main()
