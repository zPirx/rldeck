#!/usr/bin/env python3
"""152: reloadHistory builds chat from /history_ui (real event_id keys, tool turns paired in-payload, compaction direct). Data-plumbing only - NO kebab UI. Message gains eventId/state/pinned (carried, unrendered)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre152.bak"

# 1) widen Message type (additive fields, unrendered this patch)
TYPE_OLD = """  summaryTokens?: number;
  foldedTokens?:  number;
  compTitle?:     string;
}"""
TYPE_NEW = """  summaryTokens?: number;
  foldedTokens?:  number;
  compTitle?:     string;
  eventId?:   number;   // real store event_id (kebab key, 152)
  state?:     string;   // live|evicted|folded (152)
  pinned?:    boolean;  // 152
}"""

# 2) replace the reloadHistory body (verbatim current, fetched /history-based)
OLD_BODY = '''  const reloadHistory = useCallback(() => {
    Promise.all([
      fetch(`${AP_BASE}/history`).then(r => r.json()).catch(() => ({ history: [] })),
      fetch(`${AP_BASE}/history_ui`).then(r => r.json()).catch(() => ({ items: [] })),
    ])
      .then(([d, hui]: any[]) => {
        const comps = (hui.items ?? []).filter((it: any) => it.kind === "compaction");
        let ci = 0;
        const hist: Message[] = [];
        const calls: Record<string, { name: string; args: any }> = {};
        let i = 0;
        for (const m of (d.history ?? [])) {
          if (m.role === "user" && (m.content ?? "").startsWith("[Continuation of prior session")) {
            continue;
          } else if (m.role === "user" && (m.content ?? "").startsWith("[System: Summary of earlier conversation]")) {
            const _c = comps[ci++] || {};
            hist.push({ id: `h${i++}`, role: "compaction", content: _c.content ?? "",
              coversFrom: _c.covers_from_seq, coversTo: _c.covers_to_seq,
              summaryTokens: _c.summary_tokens, foldedTokens: _c.folded_tokens,
              compTitle: _c.title });
          } else if (m.role === "user" && (m.content ?? "").trim()) {
            hist.push({ id: `h${i++}`, role: "user", content: m.content });
          } else if (m.role === "assistant") {
            if ((m.content ?? "").trim()) hist.push({ id: `h${i++}`, role: "assistant", content: m.content });
            for (const tc of (m.tool_calls ?? [])) {
              const fn = tc.function ?? {};
              let args: any = {};
              try { args = fn.arguments ? JSON.parse(fn.arguments) : {}; } catch {}
              calls[tc.id] = { name: fn.name, args };
            }
          } else if (m.role === "tool") {
            const c = calls[m.tool_call_id] ?? { name: "tool", args: {} };
            let result: any = undefined;
            try { result = m.content ? JSON.parse(m.content) : undefined; } catch { result = { output: m.content }; }
            hist.push({ id: `h${i++}`, role: "tool", content: "",
              toolCall: { id: m.tool_call_id, name: c.name, args: c.args, summary: "",
                          result, status: result && result.error ? "error" : "done", expanded: false } });
          }
        }
        if (hist.length) setMessages(hist);
        else setMessages([{ id: uid(), role: "system", content: "Connected - autopilot ready." }]);
      })
      .catch(() => {});
  }, []);'''

NEW_BODY = '''  const reloadHistory = useCallback(() => {
    // 152: single source = /history_ui (turns + tool frames + compaction, real event_id).
    fetch(`${AP_BASE}/history_ui`).then(r => r.json()).catch(() => ({ items: [] }))
      .then((hui: any) => {
        const items = (hui.items ?? []);
        const hist: Message[] = [];
        const calls: Record<string, { name: string; args: any }> = {};
        const seen: Record<string, number> = {};
        const keyFor = (eid: any, fallback: number) => {
          const base = (eid != null) ? `e${eid}` : `h${fallback}`;
          const n = (seen[base] = (seen[base] ?? 0) + 1);
          return n === 1 ? base : `${base}_${n}`;
        };
        let i = 0;
        for (const it of items) {
          if (it.kind === "compaction") {
            hist.push({ id: keyFor(null, i++), role: "compaction", content: it.content ?? "",
              coversFrom: it.covers_from_seq, coversTo: it.covers_to_seq,
              summaryTokens: it.summary_tokens, foldedTokens: it.folded_tokens,
              compTitle: it.title, state: "folded" });
            continue;
          }
          const role = it.role;
          const meta = { eventId: it.event_id, state: it.state, pinned: !!it.pinned };
          if (role === "user") {
            const c = it.content ?? "";
            if (c.startsWith("[Continuation of prior session")) continue;
            if (!c.trim()) continue;
            hist.push({ id: keyFor(it.event_id, i++), role: "user", content: c, ...meta });
          } else if (role === "assistant") {
            for (const tc of (it.tool_calls ?? [])) calls[tc.id] = { name: tc.name, args: tc.args ?? {} };
            if ((it.content ?? "").trim())
              hist.push({ id: keyFor(it.event_id, i++), role: "assistant", content: it.content, ...meta });
          } else if (role === "tool_result") {
            const c = calls[it.tool_call_id] ?? { name: "tool", args: {} };
            let result: any = undefined;
            try { result = it.content ? JSON.parse(it.content) : undefined; } catch { result = { output: it.content }; }
            hist.push({ id: keyFor(it.event_id, i++), role: "tool", content: "", ...meta,
              toolCall: { id: it.tool_call_id, name: c.name, args: c.args, summary: "",
                          result, status: it.is_error || (result && result.error) ? "error" : "done", expanded: false } });
          }
        }
        if (hist.length) setMessages(hist);
        else setMessages([{ id: uid(), role: "system", content: "Connected - autopilot ready." }]);
      })
      .catch(() => {});
  }, []);'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    for label, a in (("type", TYPE_OLD), ("body", OLD_BODY)):
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} anchor matched {src.count(a)}x (want 1)"); return
    out = src.replace(TYPE_OLD, TYPE_NEW).replace(OLD_BODY, NEW_BODY)
    if DRY:
        print("DRY RUN OK (check): Message +3 fields, reloadHistory -> /history_ui single-source (2 anchors 1x). TS validated post-apply by Vite.")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): AutopilotPanel.tsx reloadHistory now /history_ui single-source; Message carries eventId/state/pinned (.bak written)")

main()
