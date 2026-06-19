#!/usr/bin/env python3
"""103: stop LLM model boot-clobber; restore saved model via [models,lastModelName] effect (async hydrate race)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "LLMServerTab.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "LLMServerTab.tsx.pre103.bak"

OLD_FETCH = """      setModels(list);
      if (list.length > 0 && !config) {
        const saved = list.find(m => m.model_name === lastModelName);
        if (saved) applyModel(saved);
        else { applyModel(list[0]); setLastModelName(list[0].model_name); }
      }
    } finally { setLoadingModels(false); }
  }, [config]);"""

NEW_FETCH = """      setModels(list);
    } finally { setLoadingModels(false); }
  }, []);"""

OLD_APPLY = """      p[k] = String(v.default ?? "");
    }
    setParams(p);
  };"""

NEW_APPLY = """      p[k] = String(v.default ?? "");
    }
    setParams(p);
  };
  // Restore the persisted model once BOTH the list and the saved name are present.
  // lastModelName hydrates async (server-backed) AFTER mount, so a [] effect races it.
  // Never persist a default here (that was the boot-clobber bug, patch 103).
  useEffect(() => {
    if (!models.length) return;
    const saved = models.find(m => m.model_name === lastModelName);
    if (saved) { if (saved.model_name !== config?.model_name) applyModel(saved); }
    else if (!config) applyModel(models[0]);
  }, [models, lastModelName]);"""

EDITS = [(OLD_FETCH, NEW_FETCH), (OLD_APPLY, NEW_APPLY)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED LLMServerTab.tsx from %s" % BAK.name); return

    src = TGT.read_text(encoding="utf-8")
    out = src
    for i, (old, new) in enumerate(EDITS, 1):
        n = out.count(old)
        if n != 1:
            print("\u274c ABORT (nothing written): edit %d anchor count=%d (expected 1)" % (i, n)); return
        out = out.replace(old, new, 1)

    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; clobber removed + restore effect (+%d lines)" % delta); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED LLMServerTab.tsx: 2 edits | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
