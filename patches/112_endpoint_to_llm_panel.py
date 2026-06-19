#!/usr/bin/env python3
"""112: move llm_endpoint control from SettingsTab into the LLMServerTab topbar (hook-owned flat key)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LLM = ROOT / "frontend" / "src" / "components" / "LLMServerTab.tsx"
SET = ROOT / "frontend" / "src" / "components" / "SettingsTab.tsx"
BAKDIR = ROOT / "docs" / ".bak"

LLM_OLD_DECL = '  const [apLogFont, setApLogFont] = usePersistentState("rldeck_serverlog_font", 9);'
LLM_NEW_DECL = ('  const [apLogFont, setApLogFont] = usePersistentState("rldeck_serverlog_font", 9);\n'
                '  const [llmEndpoint, setLlmEndpoint] = usePersistentState("llm_endpoint", "http://127.0.0.1:8080");')

LLM_OLD_BAR = '''          <RefreshCw size={13} className={loadingModels ? "spin" : ""} />
        </button>

        <div className="llm-topbar-divider" />'''
LLM_NEW_BAR = '''          <RefreshCw size={13} className={loadingModels ? "spin" : ""} />
        </button>

        <span className="llm-topbar-label" style={{ marginLeft: 8 }}>Endpoint</span>
        <input
          className="llm-model-select"
          style={{ minWidth: 170, fontSize: 11 }}
          value={llmEndpoint}
          onChange={e => setLlmEndpoint(e.target.value)}
          placeholder="http://127.0.0.1:8080"
          title="Autopilot LLM endpoint URL"
        />
        <div className="llm-topbar-divider" />'''

SET_OLD_ROW = '''          <Row label="LLM Autopilot Endpoint" hint="The URL for the local inference server (e.g. llama.cpp or vLLM)" search={q}>
            <input
              className="st-input"
              style={{ minWidth: 200 }}
              value={s.llm_endpoint || ""}
              onChange={e => set({ llm_endpoint: e.target.value })}
              placeholder="http://127.0.0.1:8080"
            />
          </Row>
'''
SET_NEW_ROW = ''

PLAN = [
    (LLM, [(LLM_OLD_DECL, LLM_NEW_DECL), (LLM_OLD_BAR, LLM_NEW_BAR)], "LLMServerTab.tsx.pre112.bak"),
    (SET, [(SET_OLD_ROW, SET_NEW_ROW)], "SettingsTab.tsx.pre112.bak"),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        ok = True
        for tgt, _, bname in PLAN:
            bak = BAKDIR / bname
            if bak.exists():
                tgt.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
            else:
                ok = False; print("\u274c missing .bak %s" % bak)
        if ok: print("\u2705 REVERTED LLMServerTab.tsx + SettingsTab.tsx")
        return

    staged = []
    for tgt, edits, bname in PLAN:
        src = tgt.read_text(encoding="utf-8")
        out = src
        for i, (old, new) in enumerate(edits, 1):
            n = out.count(old)
            if n != 1:
                print("\u274c ABORT (nothing written): %s edit %d count=%d (expected 1)" % (tgt.name, i, n)); return
            out = out.replace(old, new, 1)
        staged.append((tgt, src, out, bname))

    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: LLMServerTab 2/2 + SettingsTab 1/1 anchors matched; endpoint moves to LLM panel"); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    for tgt, src, out, bname in staged:
        (BAKDIR / bname).write_text(src, encoding="utf-8")
        tgt.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED: endpoint -> LLMServerTab topbar; removed from SettingsTab | 2 .baks in docs/.bak/")

if __name__ == "__main__":
    main()
