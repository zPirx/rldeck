// Context Management - unified headers, per-turn token column (sortable), pinned
// tokens shown grey (subset of Chat, not summed), compaction folded->summary tokens.
import { Fragment, useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { usePersistentState } from "../../hooks/usePersistentState";

const AP_BASE = "/api/autopilot";

type Tokens = { system_prompt: number; conversation: number; tools?: number; total: number; source: string };
type Ctx = { tokens: Tokens | null; message_count: number };
type ManifestItem = {
  event_id: string; seq: number; role: string;
  state: "active" | "evicted" | "folded"; pinned: boolean;
  preview: string; is_duplicate_of: string | null; token_count: number;
};
type Summary = {
  event_id: string; level: number;
  covers_from_seq: number; covers_to_seq: number; preview: string; length: number;
  folded_tokens: number; summary_tokens: number;
};

const STATE_COLOR: Record<string, string> = { active: "#3ba776", evicted: "#a86b3b", folded: "#6b6b8a" };
const fmt = (n: number) => n.toLocaleString();

function apMutate(path: string, id: string, after: () => void) {
  fetch(`${AP_BASE}/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ turn_ids: [id] }) })
    .then(() => { after(); window.dispatchEvent(new Event("autopilot-activity")); })
    .catch(() => {});
}

// Unified right-aligned header metric: total tokens (green) stacked over % of context.
function Meta({ tokens, pct, sub, grey }: { tokens: number; pct?: number; sub?: string; grey?: boolean }) {
  return (
    <span className="cm-meta-stack">
      <span className="cm-meta-tok" style={grey ? { color: "var(--text3, #888)" } : undefined}>{fmt(tokens)} tokens</span>
      {pct != null ? <span className="cm-meta-pct">{pct}% of context</span>
        : sub ? <span className="cm-meta-pct">{sub}</span> : null}
    </span>
  );
}

function useResizable(initial: number, key: string) {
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
}

function Section({ title, count, meta, defaultOpen, dim, indent, children }: {
  title: string; count?: ReactNode; meta?: ReactNode; defaultOpen?: boolean; dim?: boolean; indent?: boolean; children: ReactNode;
}) {
  const [open, setOpen] = usePersistentState(`rldeck_cm_open_${title}`, !!defaultOpen);
  return (
    <div className={`cm-sec${dim ? " cm-sec--dim" : ""}${indent ? " cm-sec--indent" : ""}`}>
      <div className="cm-sec-head" onClick={() => setOpen((o) => !o)}>
        <span className="cm-chev" style={{ transform: open ? "rotate(90deg)" : "none" }}>&#9656;</span>
        <span className="cm-sec-title">{title}</span>
        {count != null ? <span className="cm-sec-count">{count}</span> : null}
        {meta != null ? <span className="cm-sec-meta">{meta}</span> : null}
      </div>
      {open ? <div className="cm-sec-body">{children}</div> : null}
    </div>
  );
}

const jumpToSeq = (seq: number) => window.dispatchEvent(new CustomEvent("ap-jump-to-seq", { detail: seq }));
export function ContextPanel() {
  const [items, setItems] = useState<ManifestItem[]>([]);
  const [summaries, setSummaries] = useState<Summary[]>([]);
  const [ctx, setCtx] = useState<Ctx>({ tokens: null, message_count: 0 });
  const [nctx, setNctx] = useState(0);
  const [threshold, setThreshold] = useState(24000);
  const [sysPrompt, setSysPrompt] = useState("");
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  type SortKey = "seq" | "tokens" | "state";
  function useSort() {
    const [key, setKey] = useState<SortKey>("seq");
    const [dir, setDir] = useState(1);
    const by = (k: SortKey) => { if (k === key) setDir((d) => -d); else { setKey(k); setDir(k === "tokens" ? -1 : 1); } };
    const arr = (k: SortKey) => (
      <span style={{ display: "inline-block", width: 10, textAlign: "center", opacity: key === k ? 1 : 0 }}>
        {key === k && dir < 0 ? "\u25BC" : "\u25B2"}
      </span>
    );
    const cmp = (a: Manifest, b: Manifest) => {
      const av = key === "tokens" ? (a.token_count || 0) : key === "state" ? a.state : a.seq;
      const bv = key === "tokens" ? (b.token_count || 0) : key === "state" ? b.state : b.seq;
      const c = typeof av === "string" ? av.localeCompare(bv as string) : (av as number) - (bv as number);
      return c * dir;
    };
    return { by, arr, cmp, key, dir };
  }
  const chatSort = useSort();
  const pinSort = useSort();
  const compSort = useSort();
  const [openFold, setOpenFold] = useState<string | null>(null);
  const [foldRaw, setFoldRaw] = useState<Record<string, any[]>>({});
  const toggleFold = (s: Summary) => {
    const id = s.event_id;
    setOpenFold((cur) => (cur === id ? null : id));
    if (!foldRaw[id]) {
      fetch(`${AP_BASE}/folded_range?from_seq=${s.covers_from_seq}&to_seq=${s.covers_to_seq}`)
        .then((r) => r.json()).then((d) => setFoldRaw((m) => ({ ...m, [id]: Array.isArray(d.items) ? d.items : [] }))).catch(() => {});
    }
  };

  const instr = useResizable(200, "instr");
  const chat = useResizable(320, "chat");

  const refresh = useCallback(() => {
    fetch(`${AP_BASE}/manifest`).then((r) => r.json()).then((d) => setItems(Array.isArray(d.items) ? d.items : [])).catch(() => {});
    fetch(`${AP_BASE}/summaries`).then((r) => r.json()).then((d) => setSummaries(Array.isArray(d.items) ? d.items : [])).catch(() => {});
    fetch(`${AP_BASE}/context`).then((r) => r.json()).then((d) =>
      setCtx({ tokens: d.tokens && typeof d.tokens.total === "number" ? d.tokens : null, message_count: Number(d.message_count) || 0 })
    ).catch(() => {});
    fetch(`${AP_BASE}/system_prompt`).then((r) => r.json()).then((d) => setSysPrompt(typeof d.system_prompt === "string" ? d.system_prompt : "")).catch(() => {});
    fetch(`/api/llm/server/props`).then((r) => r.json()).then((d) => setNctx(Number(d.n_ctx) || 0)).catch(() => setNctx(0));
    fetch("/api/settings").then(r => r.json()).then(d => setThreshold(Number((d.rldeck_ap_inference || {}).compact_threshold) || 24000)).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, 6000);
    const onActivity = () => refresh();
    window.addEventListener("autopilot-activity", onActivity);
    return () => {
      window.clearInterval(id);
      window.removeEventListener("autopilot-activity", onActivity);
    };
  }, [refresh]);

  const saveSys = () => {
    setSaving(true);
    fetch(`${AP_BASE}/system_prompt`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ new_prompt: draft }) })
      .then((r) => r.json()).then(() => { setEditing(false); refresh(); }).catch(() => {}).finally(() => setSaving(false));
  };

  const [toolCount, setToolCount] = useState(0);
  useEffect(() => { fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setToolCount(Number(d.tool_count) || 0)).catch(() => {}); }, []);
  const counts = items.reduce((a, it) => {
    a[it.state] = (a[it.state] || 0) + 1;
    if (it.is_duplicate_of != null) a.dup += 1;
    return a;
  }, { active: 0, evicted: 0, folded: 0, dup: 0 } as Record<string, number>);
  const tk = ctx.tokens;
  const pct = (n: number) => (tk && tk.total ? Math.round((n / tk.total) * 100) : 0);
  const gpct = (n: number) => (nctx ? Math.min(100, (n / nctx) * 100) : 0);
  const pinnedRows = items.filter((it) => it.pinned);

  const sortedItems = [...items].sort(chatSort.cmp);
  const sortedPinned = [...pinnedRows].sort(pinSort.cmp);
  const sortedFolds = [...summaries].sort((a, b) => {
    const k = compSort.key as string;
    const av = k === "tokens" ? (a.summary_tokens || 0) : k === "state" ? a.level : a.covers_from_seq;
    const bv = k === "tokens" ? (b.summary_tokens || 0) : k === "state" ? b.level : b.covers_from_seq;
    return ((av as number) - (bv as number)) * compSort.dir;
  });

  return (
    <div className="ctxmgr">
      <style>{`
        .ctxmgr { flex: 1 1 auto; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; font-size: 12px; color: var(--text, #ddd); box-sizing: border-box; }
        .cm-header { display: flex; flex-direction: column; gap: 6px; padding-bottom: 8px; flex-shrink: 0; }
        .cm-tline { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
        .cm-tok { font-size: 19px; font-weight: 600; color: #3ba776; }
        .cm-sub { opacity: 0.55; font-size: 11px; }
        .cm-bar { position: relative; display: flex; height: 8px; border-radius: 3px; overflow: hidden; background: rgba(255,255,255,0.06); }
        .cm-mark { position: absolute; top: 0; bottom: 0; width: 2px; background: #e0a13a; z-index: 2; }
        .cm-seg { height: 100%; }
        .cm-sec { border: 1px solid rgba(255,255,255,0.07); border-radius: 8px; overflow: hidden; flex-shrink: 0; }
        .cm-sec--dim { opacity: 0.7; }
        .cm-sec-head { display: flex; align-items: center; gap: 8px; padding: 7px 10px; min-height: 32px; box-sizing: border-box; cursor: pointer; background: rgba(255,255,255,0.03); user-select: none; }
        .cm-sec-head:hover { background: rgba(255,255,255,0.06); }
        .cm-chev { display: inline-block; opacity: 0.7; transition: transform .15s; font-size: 11px; }
        .cm-sec-title { font-weight: 600; }
        .cm-sec-count { font-size: 10px; opacity: 0.55; }
        .cm-sec-meta { margin-left: auto; display: flex; align-items: center; }
        .cm-meta-stack { display: flex; flex-direction: column; align-items: flex-end; line-height: 1.25; }
        .cm-meta-tok { font-size: 12px; font-weight: 700; color: #3ba776; }
        .cm-meta-pct { font-size: 9px; opacity: 0.5; }
        .cm-scroll { overflow: auto; padding: 0 10px; }
        .cm-pending { opacity: 0.6; font-style: italic; font-size: 11px; padding: 8px 10px; }
        .cm-prose { white-space: pre-wrap; opacity: 0.88; font-size: 11px; line-height: 1.55; }
        .cm-ta { width: 100%; box-sizing: border-box; font-family: var(--mono, monospace); font-size: 11px; line-height: 1.5; background: rgba(0,0,0,0.25); color: inherit; border: 1px solid var(--border2, rgba(255,255,255,0.12)); border-radius: 6px; padding: 6px; resize: none; }
        .cm-actions { display: flex; gap: 6px; padding: 6px 10px; align-items: center; }
        .cm-btn { background: rgba(255,255,255,0.07); border: none; color: inherit; padding: 3px 11px; border-radius: 6px; cursor: pointer; font-size: 11px; }
        .cm-btn:hover { background: rgba(255,255,255,0.13); }
        .cm-mini-btn { background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.1); color: var(--text2, #bbb); font-size: 9px; padding: 1px 6px; border-radius: 4px; cursor: pointer; font-family: var(--font-mono, monospace); }
        .cm-mini-btn:hover { background: rgba(255,255,255,0.15); color: var(--text, #ddd); }
        .cm-sec--indent { margin-left: 16px; border-left: 2px solid rgba(255,255,255,0.12); }


        .cm-table { width: 100%; max-width: 100%; table-layout: fixed; border-collapse: separate; border-spacing: 0; }
        .cm-table th, .cm-table td { text-align: left; padding: 3px 6px; border-bottom: 1px solid rgba(255,255,255,0.06); white-space: nowrap; font-size: 10px; }
        .cm-table th { color: var(--text3, #888); font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; font-size: 9px; position: sticky; top: 0; z-index: 2; background: var(--surface, #0c1018); border-bottom: 1px solid rgba(255,255,255,0.12); }
        .cm-lvl1 { background: rgba(110,107,138,0.3); color: #b0aede; }
        .cm-lvl2 { background: rgba(224,161,58,0.25); color: #e0a13a; }
        .cm-detail-cell { white-space: normal; }
        .cm-foldturn { margin: 3px 0 3px 8px; padding-left: 8px; border-left: 2px solid rgba(255,255,255,0.12); opacity: 0.8; font-size: 10px; white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere; }
        .cm-jump { cursor: pointer; color: #3ba776; text-decoration: underline dotted; }
        .cm-jump:hover { color: #5fd6a0; }
        .cm-th-sort { cursor: pointer; }
        .cm-th-sort:hover { color: var(--text, #ddd); }
        .cm-num { text-align: right; font-variant-numeric: tabular-nums; }
        .cm-tok-sub { color: var(--text3, #888); }
        .cm-row { cursor: pointer; }
        .cm-row:hover td { background: rgba(255,255,255,0.04); }
        .cm-prev { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 0; width: 100%; opacity: 0.8; }
        .cm-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
        .cm-badge { padding: 0 5px; border-radius: 4px; font-size: 10px; margin-left: 3px; }
        .cm-pin { background: rgba(255,210,90,0.18); }
        .cm-dup { background: rgba(120,160,255,0.18); cursor: help; }
        .cm-detail { white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere; font-size: 11px; line-height: 1.5; opacity: 0.85; padding: 6px 8px; background: rgba(255,255,255,0.03); border-radius: 6px; }
        .cm-sumrow { padding: 5px 8px; border-bottom: 1px solid rgba(255,255,255,0.06); }
        .cm-sumhead { font-size: 11px; opacity: 0.85; }
        .cm-sumprev { font-size: 11px; opacity: 0.7; white-space: pre-wrap; }
      `}</style>

      <div className="cm-header">
        <div className="cm-tline">
          <span className="cm-tok">{tk ? `${fmt(tk.total)} tokens` : "tokens: -"}</span>
          {tk ? <span className="cm-sub">compaction {fmt(threshold)}{nctx ? ` | max ${fmt(nctx)} (${Math.round((tk.total / nctx) * 100)}% of max)` : " | LLM server not running - start it for the budget gauge"}</span> : null}
        </div>
        {tk ? (
          <div className="cm-bar" title={`instructions ${pct(tk.system_prompt)}% · chat ${pct(tk.conversation)}%`}>
            <div className="cm-seg" style={{ width: `${gpct(tk.total)}%`, background: "#3ba776" }} />
            {nctx && threshold ? <div className="cm-mark" style={{ left: `${gpct(threshold)}%` }} title={`compaction at ${fmt(threshold)}`} /> : null}
          </div>
        ) : null}
      </div>

      <Section title="Instructions" defaultOpen count="1 source"
        meta={tk ? <Meta tokens={tk.system_prompt} pct={pct(tk.system_prompt)} /> : undefined}>
        {editing ? (
          <>
            <div className="cm-scroll" style={{ height: instr.h }}>
              <textarea className="cm-ta" style={{ height: "100%" }} value={draft} onChange={(e) => setDraft(e.target.value)} />
            </div>
            <div className="drag-handle" onMouseDown={instr.onDown}><div className="drag-handle-bar" /></div>
            <div className="cm-actions">
              <button className="cm-btn" onClick={saveSys} disabled={saving}>{saving ? "saving..." : "save"}</button>
              <button className="cm-btn" onClick={() => setEditing(false)}>cancel</button>
              <span className="cm-sub">applies next turn, no restart</span>
            </div>
          </>
        ) : (
          <>
            <div className="cm-scroll cm-prose" style={{ height: instr.h }}>{sysPrompt || "(empty)"}</div>
            <div className="drag-handle" onMouseDown={instr.onDown}><div className="drag-handle-bar" /></div>
            <div className="cm-actions"><button className="cm-btn" onClick={() => { setDraft(sysPrompt); setEditing(true); }}>edit</button></div>
          </>
        )}
      </Section>

      <Section title="Tool schemas" count={`${toolCount} tools`}
        meta={tk ? <Meta tokens={tk.tools || 0} pct={pct(tk.tools || 0)} /> : undefined}>
        <div className="cm-pending">Fixed per-request cost sent every call, regardless of conversation. Part of the total, separate from chat.</div>
      </Section>

      <Section title="Files" count="0 files"
        meta={<Meta tokens={0} pct={0} />}>
        <div className="cm-pending">Pending the loaded-artifacts index (adapt of loaded_files_in_context).</div>
      </Section>

      <Section title="Skills" count="0 skills"
        meta={<Meta tokens={0} pct={0} />}>
        <div className="cm-pending">Managed in the separate Skill Store panel; context contribution lands with the skill port.</div>
      </Section>

      <Section title="Chat" defaultOpen
        count={`${items.length} turns · ${counts.evicted} evic / ${counts.folded} fold / ${counts.dup} dup`}
        meta={tk ? <Meta tokens={tk.conversation} pct={pct(tk.conversation)} /> : undefined}>
        <div className="cm-scroll" style={{ height: chat.h }}>
          <table className="cm-table">
            <thead><tr>
              <th className="cm-th-sort" onClick={() => chatSort.by("seq")}>seq{chatSort.arr("seq")}</th>
              <th>role</th><th className="cm-th-sort" onClick={() => chatSort.by("state")}>state{chatSort.arr("state")}</th><th>flags</th><th>preview</th>
              <th className="cm-th-sort cm-num" onClick={() => chatSort.by("tokens")}>tokens{chatSort.arr("tokens")}</th>
              <th></th>
            </tr></thead>
            <tbody>
              {sortedItems.map((it) => (
                <>
                  <tr key={it.event_id} className="cm-row" title={`id: ${it.event_id}`} onClick={() => setExpandedId((id) => (id === it.event_id ? null : it.event_id))}>
                    <td onClick={(e) => { e.stopPropagation(); jumpToSeq(it.seq); }} className="cm-jump" title="jump to this turn in chat">{it.seq}</td>
                    <td>{it.role}</td>
                    <td><span className="cm-dot" style={{ background: STATE_COLOR[it.state] || "#888" }} />{it.state}</td>
                    <td>
                      {it.pinned ? <span className="cm-badge cm-pin">pin</span> : null}
                      {it.is_duplicate_of != null ? <span className="cm-badge cm-dup" title={`duplicate of ${it.is_duplicate_of}`}>dup</span> : null}
                    </td>
                    <td className="cm-prev" title={it.preview}>{it.preview}</td>
                    <td className="cm-num">{fmt(it.token_count || 0)}</td>
                    <td onClick={(e) => e.stopPropagation()} style={{ whiteSpace: "nowrap" }}>
                      <button className="cm-mini-btn" title={it.pinned ? "Unpin" : "Pin (survives fold + evict)"} onClick={() => apMutate(it.pinned ? "unpin" : "pin", it.event_id, refresh)}>{it.pinned ? "unpin" : "pin"}</button>
                      {it.state === "evicted" ? <button className="cm-mini-btn" title="Restore (un-evict)" style={{ marginLeft: 4 }} onClick={() => apMutate("restore", it.event_id, refresh)}>restore</button> : null}
                    </td>
                  </tr>
                  {expandedId === it.event_id ? <tr key={`${it.event_id}-d`}><td colSpan={7}><div className="cm-detail">{it.preview || "(no stored preview)"}</div></td></tr> : null}
                </>
              ))}
              {items.length === 0 ? <tr><td colSpan={7} className="cm-pending">no turns yet</td></tr> : null}
            </tbody>
          </table>
        </div>
        <div className="drag-handle" onMouseDown={chat.onDown}><div className="drag-handle-bar" /></div>
      </Section>

      <Section title="Pinned" indent defaultOpen={pinnedRows.length > 0} count={`${pinnedRows.length} pinned`}
        meta={pinnedRows.length ? <Meta grey tokens={pinnedRows.reduce((a, it) => a + (it.token_count || 0), 0)} /> : undefined}>
        {pinnedRows.length === 0 ? (
          <div className="cm-pending">No pinned turns. Pin a turn in the Chat list below to keep it through compaction.</div>
        ) : (
          <table className="cm-table">
            <thead><tr>
              <th className="cm-th-sort" onClick={() => pinSort.by("seq")}>seq{pinSort.arr("seq")}</th>
              <th>role</th>
              <th className="cm-th-sort" onClick={() => pinSort.by("state")}>state{pinSort.arr("state")}</th>
              <th>preview</th>
              <th className="cm-th-sort cm-num" onClick={() => pinSort.by("tokens")}>tokens{pinSort.arr("tokens")}</th>
              <th></th>
            </tr></thead>
            <tbody>
              {sortedPinned.map((it) => (
                <tr key={`pin-${it.event_id}`} className="cm-row" title={`id: ${it.event_id}`}>
                  <td onClick={(e) => { e.stopPropagation(); jumpToSeq(it.seq); }} className="cm-jump" title="jump to this turn in chat">{it.seq}</td>
                  <td>{it.role}</td>
                  <td><span className="cm-dot" style={{ background: STATE_COLOR[it.state] || "#888" }} />{it.state}</td>
                  <td className="cm-prev" title={it.preview}>{it.preview}</td>
                  <td className="cm-num cm-tok-sub" title="counted within Chat - not added to the total">{fmt(it.token_count || 0)}</td>
                  <td onClick={(e) => e.stopPropagation()} style={{ whiteSpace: "nowrap" }}>
                    <button className="cm-mini-btn" title="Unpin" onClick={() => apMutate("unpin", it.event_id, refresh)}>unpin</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      <Section title="Compactions" indent defaultOpen={summaries.length > 0}
        count={summaries.length ? `${summaries.length} folds` : "0 folds"}
        meta={summaries.length ? <Meta grey tokens={summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0)} /> : undefined}>
        {summaries.length === 0 ? (
          <div className="cm-pending">No compactions yet (session under the fold threshold).</div>
        ) : (
          <table className="cm-table">
            <thead><tr>
              <th className="cm-th-sort" onClick={() => compSort.by("seq")}>range{compSort.arr("seq")}</th>
              <th className="cm-th-sort" onClick={() => compSort.by("state")}>lvl{compSort.arr("state")}</th>
              <th className="cm-num">folded</th>
              <th className="cm-th-sort cm-num" onClick={() => compSort.by("tokens")}>summary tokens{compSort.arr("tokens")}</th>
            </tr></thead>
            <tbody>
              {sortedFolds.map((s) => (
                <Fragment key={s.event_id}>
                  <tr className="cm-row" onClick={() => toggleFold(s)}>
                    <td className="cm-jump" title="jump to this compaction in chat" onClick={(e) => { e.stopPropagation(); jumpToSeq(s.covers_from_seq); }}>{s.covers_from_seq}&#8594;{s.covers_to_seq}</td>
                    <td><span className={`cm-badge cm-lvl${s.level}`}>L{s.level}</span></td>
                    <td className="cm-num cm-tok-sub" title={!s.folded_tokens ? "raw token size of folded turns unknown (fold predates token_count - s9)" : "raw token size of the folded turns"}>{s.folded_tokens ? fmt(s.folded_tokens) : "?"}</td>
                    <td className="cm-num">{fmt(s.summary_tokens || 0)}</td>
                  </tr>
                  {openFold === s.event_id ? (
                    <tr><td colSpan={4} className="cm-detail-cell">
                      <div className="cm-detail" style={{ width: "100%", boxSizing: "border-box" }}>{s.preview || "(no summary preview)"}</div>
                      <div style={{ marginTop: 6 }}>
                        {foldRaw[s.event_id] === undefined ? <span className="cm-sub">loading original turns\u2026</span>
                          : foldRaw[s.event_id].length === 0 ? <span className="cm-sub">(no raw turns returned)</span>
                          : foldRaw[s.event_id].map((t: any, k: number) => (
                              <div key={k} className="cm-foldturn"><span style={{ color: "var(--accent)" }}>{t.role}</span>: {String(t.content || "").slice(0, 200)}</div>
                            ))}
                      </div>
                    </td></tr>
                  ) : null}
                </Fragment>
              ))}
            </tbody>
          </table>
        )}
      </Section>
    </div>
  );
}
