#!/usr/bin/env python3
"""092: ContextPanel pin/unpin/restore buttons + Pinned container + hover-id (manifest rows)."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"

E1_OLD = "function useResizable(initial: number, key: string) {"
E1_NEW = '''function apMutate(path: string, id: string, after: () => void) {
  fetch(`${AP_BASE}/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ turn_ids: [id] }) })
    .then(() => { after(); window.dispatchEvent(new Event("autopilot-activity")); })
    .catch(() => {});
}

function useResizable(initial: number, key: string) {'''

E2_OLD = '            <thead><tr><th>seq</th><th>role</th><th>state</th><th>flags</th><th>preview</th></tr></thead>'
E2_NEW = '            <thead><tr><th>seq</th><th>role</th><th>state</th><th>flags</th><th>preview</th><th></th></tr></thead>'

E3_OLD = '                  <tr key={it.event_id} className="cm-row" onClick={() => setExpandedId((id) => (id === it.event_id ? null : it.event_id))}>'
E3_NEW = '                  <tr key={it.event_id} className="cm-row" title={`id: ${it.event_id}`} onClick={() => setExpandedId((id) => (id === it.event_id ? null : it.event_id))}>'

E4_OLD = '''                    <td className="cm-prev" title={it.preview}>{it.preview}</td>
                  </tr>'''
E4_NEW = '''                    <td className="cm-prev" title={it.preview}>{it.preview}</td>
                    <td onClick={(e) => e.stopPropagation()} style={{ whiteSpace: "nowrap" }}>
                      <button title={it.pinned ? "Unpin" : "Pin (survives fold + evict)"} style={{ fontSize: 9, padding: "0 4px", cursor: "pointer" }} onClick={() => apMutate(it.pinned ? "unpin" : "pin", it.event_id, refresh)}>{it.pinned ? "unpin" : "pin"}</button>
                      {it.state === "evicted" ? <button title="Restore (un-evict)" style={{ fontSize: 9, padding: "0 4px", cursor: "pointer", marginLeft: 4 }} onClick={() => apMutate("restore", it.event_id, refresh)}>restore</button> : null}
                    </td>
                  </tr>'''

E5_OLD = "colSpan={5}"
E5_NEW = "colSpan={6}"

E6_OLD = '      <Section title="Chat" defaultOpen meta={'
E6_NEW = '''      <Section title="Pinned" defaultOpen={items.some((it) => it.pinned)} meta={`${items.filter((it) => it.pinned).length} pinned`}>
        {items.filter((it) => it.pinned).length === 0 ? (
          <div className="cm-pending">No pinned turns. Pin a turn in the Chat list below to keep it through compaction.</div>
        ) : (
          <table className="cm-table">
            <tbody>
              {items.filter((it) => it.pinned).map((it) => (
                <tr key={`pin-${it.event_id}`} className="cm-row" title={`id: ${it.event_id}`}>
                  <td>{it.seq}</td>
                  <td>{it.role}</td>
                  <td className="cm-prev" title={it.preview}>{it.preview}</td>
                  <td onClick={(e) => e.stopPropagation()} style={{ whiteSpace: "nowrap" }}>
                    <button title="Unpin" style={{ fontSize: 9, padding: "0 4px", cursor: "pointer" }} onClick={() => apMutate("unpin", it.event_id, refresh)}>unpin</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>
      <Section title="Chat" defaultOpen meta={'''

EDITS = [(E1_OLD, E1_NEW, 1), (E2_OLD, E2_NEW, 1), (E3_OLD, E3_NEW, 1),
         (E4_OLD, E4_NEW, 1), (E5_OLD, E5_NEW, 2), (E6_OLD, E6_NEW, 1)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    b = BAK / (F.name + ".pre092.bak")
    if mode == "--revert":
        if b.exists():
            shutil.copy2(b, F); print("\u2705 REVERTED: ContextPanel.tsx from docs/.bak/")
        return
    src = F.read_text()
    for old, _, cnt in EDITS:
        if src.count(old) != cnt:
            print(f"\u274c ABORT (nothing written): matched {src.count(old)}x (expected {cnt}): {old[:46]!r}")
            sys.exit(1)
    out = src
    for old, new, cnt in EDITS:
        out = out.replace(old, new)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 6 edits matched (5x1 + 1x2) [TS validated by Vite on save]")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, b)
    F.write_text(out)
    print("\u2705 APPLIED: ContextPanel.tsx <- pin/unpin/restore buttons + Pinned container + hover-id")

main()
