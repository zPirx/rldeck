// frontend/src/components/workshop/AutopilotPanel.tsx
//
// Full autopilot UI replacing the old placeholder.
// Features:
//   - SSE streaming chat with the backend agentic loop
//   - Collapsible tool call frames in the conversation (inline)
//   - Dual-mode tool activity panel: collapsed=live indicator, expanded=event log
//   - Session save/load
//   - Inference parameter overrides (temp, top-p, max-tokens, thinking mode)
//   - Confirmation dialog for destructive tool calls
//   - Enable/disable with AbortController to cancel in-flight SSE streams
//   - Server status bar with model name and uptime

import React, {
  useState, useEffect, useRef, useCallback, useReducer,
} from "react";
// marked loaded from CDN via index.html script tag (window.marked)
declare const marked: { parse: (md: string) => string };
import {
  ChevronRight, ChevronLeft, Zap, Send, Save, FolderOpen,
  Trash2, Copy, Check, ChevronDown, ChevronUp,
  Wifi, WifiOff, AlertTriangle, Settings, RotateCcw,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { usePersistentState } from "@/hooks/usePersistentState";
import { Tooltip } from "../Tooltip";
import { AutopilotServerLog } from "./AutopilotServerLog";

// ── Constants ─────────────────────────────────────────────────────────────────
const COLLAPSED_W   = 36;
const AP_BASE       = "/api/autopilot";

// ── Types ─────────────────────────────────────────────────────────────────────

interface ServerStatus {
  running:  boolean;
  pid:      number | null;
  uptime_s: number | null;
  error?:   string;
}

type MsgRole = "user" | "assistant" | "tool" | "system" | "compaction";

interface ToolCallFrame {
  id:          string;
  name:        string;
  args:        Record<string, any>;
  summary:     string;
  result?:     Record<string, any>;
  durationMs?: number;
  status:      "running" | "done" | "error" | "confirm";
  expanded:    boolean;
}

interface Message {
  id:       string;
  role:     MsgRole;
  content:  string;
  toolCall?: ToolCallFrame; // present when role === "tool"
  thinking?: boolean;       // streaming indicator
  coversFrom?: number;      // compaction: folded seq range start
  coversTo?:   number;      // compaction: folded seq range end
  summaryTokens?: number;
  foldedTokens?:  number;
  compTitle?:     string;
  eventId?:   number;   // real store event_id (kebab key, 152)
  state?:     string;   // live|evicted|folded (152)
  pinned?:    boolean;  // 152
  seq?:       number;   // 161
  tokenCount?: number;  // 161
}

interface ToolActivity {
  ts:          string;
  name:        string;
  summary:     string;
  durationMs?: number;
  status:      "done" | "error" | "confirm";
}

interface PendingConfirm {
  id:     string;
  name:   string;
  action: string;
  detail: Record<string, any>;
}

interface InferenceOpts {
  temperature:    number;
  top_p:          number;
  max_tokens:     number;
  enable_thinking: boolean;
  thinking_budget: number;
  input_rows:     number;
  include_tools:  boolean;
  include_thinking: boolean;
  compact_threshold: number;
  hard_context_floor: number;
  chat_font_size: number;
}

interface SoundSettings {
  enabled:      boolean;
  startFile:    string;
  finishFile:   string;
  alertFile:    string;
  confirmDelete: boolean;  // require confirmation before destructive tool calls
}

const DEFAULT_SOUND_SETTINGS: SoundSettings = {
  enabled:       false,
  startFile:     "",
  finishFile:    "",
  alertFile:     "",
  confirmDelete: true,
};

function playSound(filePath: string) {
  if (!filePath) return;
  try {
    const audio = new Audio(filePath);
    audio.play().catch(() => {});
  } catch {}
}

interface Props {
  isRunning:  boolean;
  width:      number;
  onCollapse: () => void;
  onExpand:   () => void;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function uid(): string {
  return Math.random().toString(36).slice(2, 10);
}

function fmtUptime(s: number | null): string {
  if (!s) return "";
  if (s < 60)   return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
}

function nowStr(): string {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

// ── Sub-components ────────────────────────────────────────────────────────────

// Server status bar at top of panel
function ServerStatusBar({ endpoint }: { endpoint: string }) {
  const [status, setStatus] = useState<ServerStatus>({ running: false, pid: null, uptime_s: null });

  useEffect(() => {
    const poll = async () => {
      try {
        const d = await fetch("/api/llm/server/status").then(r => r.json());
        setStatus(d);
      } catch { setStatus(s => ({ ...s, running: false })); }
    };
    poll();
    const id = setInterval(poll, 5000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="ap-server-bar">
      <span className={cn("ap-server-dot", status.running ? "ap-server-dot--on" : "ap-server-dot--off")} />
      <span className="ap-server-label">
        {status.running
          ? `Online${status.uptime_s ? ` · ${fmtUptime(status.uptime_s)}` : ""}`
          : status.error ? "Error" : "Offline"}
      </span>
      {!status.running && (
        <button className="ap-server-launch" title="Go to LLM Server tab to start server">
          {status.error ? <AlertTriangle size={10} /> : <Wifi size={10} />}
          {status.error ? "Error" : "Offline"}
        </button>
      )}
    </div>
  );
}

// Token counter
function TokenCounter({ refreshKey }: { refreshKey: number }) {
  const [tokens, setTokens] = useState({ system_prompt: 0, conversation: 0, total: 0 });

  useEffect(() => {
    const load = () => fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setTokens(d.tokens)).catch(() => {});
    load();
    const _id = window.setInterval(load, 5000);
    return () => window.clearInterval(_id);
  }, [refreshKey]);

  return (
    <div className="ap-token-counter" title={`System: ${tokens.system_prompt} · Chat: ${tokens.conversation}`}>
      {tokens.total.toLocaleString()} tokens
    </div>
  );
}

function BudgetGauge({ refreshKey }: { refreshKey: number }) {
  const [used, setUsed] = useState(0);
  const [nctx, setNctx] = useState(0);
  const [threshold, setThreshold] = useState(24000);
  useEffect(() => {
    const load = () => {
      fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setUsed(Number(d.tokens?.total) || 0)).catch(() => {});
      fetch(`/api/llm/server/props`).then(r => r.json()).then(d => setNctx(Number(d.n_ctx) || 0)).catch(() => setNctx(0));
      fetch("/api/settings").then(r => r.json()).then(d => setThreshold(Number((d.rldeck_ap_inference || {}).compact_threshold) || 24000)).catch(() => {});
    };
    load();
    const _id = window.setInterval(load, 5000);
    return () => window.clearInterval(_id);
  }, [refreshKey]);
  if (!nctx) return null;
  const frac = Math.min(1, used / nctx);
  const tickPct = Math.min(100, (threshold / nctx) * 100);
  const color = frac > 0.9 ? "var(--danger, #e5484d)" : frac > threshold / nctx ? "#e0a13a" : "#3fb950";
  return (
    <div title={`${used.toLocaleString()} / ${nctx.toLocaleString()} tokens (${Math.round(frac * 100)}% of max) | compaction @ ${threshold.toLocaleString()}`}
         style={{ position: "relative", width: 64, height: 6, borderRadius: 3, background: "rgba(255,255,255,0.08)", flexShrink: 0, marginLeft: 8 }}>
      <div style={{ height: "100%", width: `${frac * 100}%`, background: color, borderRadius: 3 }} />
      <div style={{ position: "absolute", top: 0, bottom: 0, width: 2, left: `${tickPct}%`, background: "#e0a13a" }} />
    </div>
  );
}

function CompactButton({ onCompacted }: { onCompacted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [flash, setFlash] = useState<null | "done" | "none">(null);
  const click = () => {
    setBusy(true); setFlash(null);
    fetch(`${AP_BASE}/compact`, { method: "POST" })
      .then(r => r.json())
      .then(d => { setFlash(d.compacted ? "done" : "none"); onCompacted(); })
      .catch(() => setFlash("none"))
      .finally(() => { setBusy(false); window.setTimeout(() => setFlash(null), 2000); });
  };
  const title = busy ? "Compacting..." : flash === "done" ? "Compacted" : flash === "none" ? "Already compact - nothing to fold" : "Compact context now";
  return (
    <button className="ap-session-btn" title={title} disabled={busy} onClick={click} style={{ marginLeft: 4 }}>
      {busy ? <span className="ap-send-spinner">⟳</span> : flash === "done" ? <Check size={11} /> : "⤓"}
    </button>
  );
}

// Inline tool call frame in conversation
// One EVICTED tag - centered text, used by tool frames + chat bubbles
function EvictedTag() {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", justifyContent: "center",
                   fontSize: 8, lineHeight: 1, color: "var(--text3)",
                   border: "1px solid var(--text3)", borderRadius: 3, padding: "2px 4px",
                   letterSpacing: 0.5, flex: "0 0 auto", boxSizing: "border-box", verticalAlign: "middle" }}>EVICTED</span>
  );
}
function ToolFrame({ frame, onToggle, evicted }: { frame: ToolCallFrame; onToggle: () => void; evicted?: boolean }) {
  const statusIcon = frame.status === "running"  ? "⟳"
                   : frame.status === "error"    ? "✗"
                   : frame.status === "confirm"  ? "⚠"
                   : "✓";
  const statusColor =
    frame.status === "running" ? "var(--text3)"
    : frame.status === "error" ? "var(--danger)"
    : frame.status === "confirm" ? "#fbbf24"
    : "var(--accent)";

  return (
    <div className={cn("ap-tool-frame", frame.status === "running" && "ap-tool-frame--running")} style={{ border: "1px solid rgba(245, 200, 66, 0.18)" }}>
      <div className="ap-tool-frame-header" onClick={onToggle}>
        <span className="ap-tool-status-icon" style={{ color: statusColor }}>{statusIcon}</span>
        <span className="ap-tool-name">{frame.name}</span>
        {evicted && <EvictedTag />}
        {frame.summary && <span className="ap-tool-summary">{frame.summary}</span>}
        {frame.durationMs && <span className="ap-tool-duration">{frame.durationMs}ms</span>}
        <span className="ap-tool-chevron">{frame.expanded ? <ChevronUp size={10} /> : <ChevronDown size={10} />}</span>
      </div>
      {frame.expanded && (
        <div className="ap-tool-frame-body">
          <div className="ap-tool-section-label">Args</div>
          <pre className="ap-tool-json">{JSON.stringify(frame.args, null, 2)}</pre>
          {frame.result && (
            <>
              <div className="ap-tool-section-label">Result</div>
              <pre className="ap-tool-json">{JSON.stringify(frame.result, null, 2)}</pre>
            </>
          )}
        </div>
      )}
    </div>
  );
}

// Confirmation dialog (inline in conversation)
function ConfirmDialog({ pending, onConfirm, onCancel }: {
  pending: PendingConfirm;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const action = pending.action;
  const detail = pending.detail;
  const label  = action === "delete_run"
    ? `Delete run: ${detail.run_id?.slice(-8) ?? detail.run_id}`
    : `Delete preset: ${detail.preset_name}`;

  return (
    <div className="ap-confirm-dialog">
      <div className="ap-confirm-icon">⚠</div>
      <div className="ap-confirm-title">{label}</div>
      {detail.reason && <div className="ap-confirm-reason">Reason: {detail.reason}</div>}
      <div className="ap-confirm-warning">This action cannot be undone.</div>
      <div className="ap-confirm-actions">
        <button className="ap-confirm-btn ap-confirm-btn--cancel" onClick={onCancel}>Cancel</button>
        <button className="ap-confirm-btn ap-confirm-btn--danger" onClick={onConfirm}>Delete</button>
      </div>
    </div>
  );
}

function CompactionContainer({ msg }: { msg: Message }) {  // data-fold-from set on wrapper below
  const [open, setOpen] = useState(false);
  const [folded, setFolded] = useState<{ seq: number; role: string; content: string }[] | null>(null);
  const [loading, setLoading] = useState(false);
  const fmtK = (n?: number) => n == null ? "?" : n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + "k" : String(n);
  const showOriginal = () => {
    if (folded) { setFolded(null); return; }
    setLoading(true);
    fetch(`${AP_BASE}/folded_range?from_seq=${msg.coversFrom}&to_seq=${msg.coversTo}`)
      .then(r => r.json()).then(d => setFolded(d.items ?? [])).catch(() => setFolded([])).finally(() => setLoading(false));
  };
  const summaryHtml = React.useMemo(() => {
    try { if (typeof marked !== "undefined") return { __html: marked.parse(msg.content || "") }; } catch {}
    return null;
  }, [msg.content]);
  return (
    <div className="ap-msg" data-fold-from={msg.coversFrom ?? undefined} style={{ padding: "2px 10px" }}>
      <div style={{ border: "1px solid var(--accent)", borderRadius: 8, overflow: "hidden", background: "rgba(255,255,255,0.02)" }}>
        <div onClick={() => setOpen(o => !o)}
             style={{ position: "sticky", top: 0, zIndex: 3, cursor: "pointer", userSelect: "none",
                      display: "flex", alignItems: "center", gap: 8, padding: "6px 10px",
                      background: "var(--bg2, #15171a)", color: "var(--accent)", borderBottom: open ? "1px solid rgba(255,255,255,0.08)" : "none" }}>
          <span style={{ width: 10 }}>{open ? "\u25be" : "\u25b8"}</span>
          <span style={{ fontWeight: 600 }}>{msg.compTitle || "Compacted"}</span>
          <span style={{ opacity: 0.6 }}>seq {msg.coversFrom}{"\u2013"}{msg.coversTo}</span>
          <span style={{ marginLeft: "auto", opacity: 0.85 }}>{fmtK(msg.foldedTokens)} {"\u2192"} {fmtK(msg.summaryTokens)} tok</span>
        </div>
        {open && (
          <div style={{ maxHeight: 340, overflowY: "auto", position: "relative" }}>
            {summaryHtml
              ? <div className="ap-markdown" style={{ padding: "8px 12px" }} dangerouslySetInnerHTML={summaryHtml} />
              : <div style={{ padding: "8px 12px", whiteSpace: "pre-wrap" }}>{msg.content}</div>}
            {folded && folded.map((t, k) => (
              <div key={k} style={{ margin: "4px 12px", paddingLeft: 8, borderLeft: "2px solid rgba(255,255,255,0.12)", opacity: 0.75 }}>
                <span style={{ color: "var(--accent)" }}>{t.role}</span>: {t.content}
              </div>
            ))}
            <div style={{ position: "sticky", bottom: 0, background: "var(--bg2, #15171a)", padding: "6px 10px", borderTop: "1px solid rgba(255,255,255,0.1)" }}>
              <button onClick={showOriginal} className="ap-session-btn" style={{ width: "100%", whiteSpace: "nowrap", fontSize: 11 }}>
                {loading ? "loading\u2026" : folded ? "hide original turns" : `show original (seq ${msg.coversFrom}\u2013${msg.coversTo})`}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// A single chat message bubble
function MessageBubble({ msg, onToolToggle, onAction, menuOpen, onMenuToggle }: {
  msg: Message;
  onToolToggle?: (msgId: string) => void;
  onAction?: (eventId: number, action: "pin" | "unpin" | "restore" | "evict") => void;
  menuOpen?: boolean;                       // 156: lifted to parent (one-at-a-time)
  onMenuToggle?: (id: string) => void;      // 156
}) {
  const toolRef = useRef<HTMLDivElement>(null);
  const toolExpanded = msg.role === "tool" && !!msg.toolCall?.expanded;
  useEffect(() => {
    if (toolExpanded) toolRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [toolExpanded]);

  const renderedContent = React.useMemo(() => {
    if (msg.role !== "assistant" || !msg.content) return null;
    let dc = msg.content.replace(/<think>[\s\S]*?<\/think>/g, "");
    const _us = dc.lastIndexOf("<think>");
    if (_us !== -1) dc = dc.substring(0, _us);
    dc = dc.trim();
    if (!dc) return null;
    try { if (typeof marked !== "undefined") return { __html: marked.parse(dc) }; } catch {}
    return null;
  }, [msg.role, msg.content]);
  const kebab = (msg.eventId != null && onAction) ? (
    <span style={{ position: "absolute", top: 6, right: 8, zIndex: 21 }}>
      <button onMouseDown={(e) => e.stopPropagation()}
              onClick={(e) => { e.stopPropagation(); onMenuToggle?.(msg.id); }} title="turn actions"
              style={{ background: "none", border: "none", color: "var(--text2)", cursor: "pointer",
                       fontSize: 13, lineHeight: 1, padding: "0 2px", opacity: msg.pinned ? 1 : 0.75 }}>
        {msg.pinned ? "\u2605" : "\u22ee"}
      </button>
      {menuOpen && (
        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "#23272f",
                      border: "1px solid #3a3f4b", borderRadius: 4, fontSize: 11, minWidth: 110,
                      boxShadow: "0 4px 14px rgba(0,0,0,0.6)" }}>
          <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)",
                        borderBottom: "1px solid #3a3f4b", fontFamily: "var(--font-mono)" }}>
            seq {msg.seq ?? "?"} | {msg.tokenCount ?? 0} tok
          </div>
          {(msg.pinned ? [["unpin", "Unpin"]] : [["pin", "Pin"]])
            .concat(msg.state === "evicted" ? [["restore", "Restore"]] : [])
            .concat(msg.state === "live" && !msg.pinned ? [["evict", "Evict"]] : [])
            .map(([act, label]) => (
            <div key={act} onMouseDown={(e) => e.stopPropagation()}
                 onClick={(e) => { e.stopPropagation(); onAction(msg.eventId as number, act as any); onMenuToggle?.(msg.id); }}
                 style={{ padding: "5px 10px", cursor: "pointer", color: "var(--text)" }}
                 onMouseEnter={e => (e.currentTarget.style.background = "#313742")}
                 onMouseLeave={e => (e.currentTarget.style.background = "transparent")}>
              {label}
            </div>
          ))}

        </div>
      )}
    </span>
  ) : null;
  if (msg.role === "tool" && msg.toolCall) {
    return (
      <div ref={toolRef} className="ap-msg ap-msg--tool"
           style={{ position: "relative", paddingRight: 26, width: "100%",
                    display: "flex", flexDirection: "row", alignItems: "flex-start", gap: 4,
                    zIndex: menuOpen ? 30 : "auto" }}>
        {kebab}
        <span className="ap-msg-prefix" style={{ color: "#f59e0b", marginTop: 7 }}>{"<"}</span>
        <div style={{ opacity: msg.state === "evicted" ? 0.5 : 1, flex: "1 1 0%", minWidth: 0, width: "100%" }}>
          <ToolFrame frame={msg.toolCall} evicted={msg.state === "evicted"} onToggle={() => onToolToggle?.(msg.id)} />
        </div>
      </div>
    );
  }

  if (msg.role === "compaction") {
    return <CompactionContainer msg={msg} />;
  }

  if (msg.role === "system") {
    return (
      <div className="ap-msg ap-msg--system"
           style={{ fontSize: 9, color: "var(--text3)", fontFamily: "var(--font-mono)", padding: "2px 10px", opacity: 0.85 }}>
        {msg.content}
      </div>
    );
  }


  const isUser      = msg.role === "user";
  const isThinking  = msg.thinking;

  let displayContent = msg.content;
  let thinkingText = null;

  if (msg.role === "user") {
    // Hide the system prompt injection from the UI
    displayContent = displayContent.replace(/\n\n\(Please reason step-by-step\. You MUST wrap your reasoning entirely inside <think> and <\/think> tags before providing your final answer\.\)/g, "").trim();
  } else if (msg.role === "assistant") {
    const thinkRegex = /<think>([\s\S]*?)<\/think>/g;
    const thoughts: string[] =[];

    // Extract all closed thoughts
    displayContent = displayContent.replace(thinkRegex, (match, p1) => {
        thoughts.push(p1.trim());
        return "";
    });

    // Extract any streaming/unclosed thought
    const unclosedStart = displayContent.lastIndexOf("<think>");
    if (unclosedStart !== -1) {
        thoughts.push(displayContent.substring(unclosedStart + 7).trim());
        displayContent = displayContent.substring(0, unclosedStart);
    }

    if (thoughts.length > 0) {
        thinkingText = thoughts.join("\n\n");
    }
    displayContent = displayContent.trim();
  }

  // renderedContent is computed at the top (all hooks run before any early return)

  return (
    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 26, width: "100%", zIndex: menuOpen ? 30 : "auto" }}>
      {kebab}
      {!isUser && (
        <span className="ap-msg-prefix" style={{ color: isThinking ? "var(--text3)" : "var(--accent)" }}>
          {isThinking ? "⟳" : "<"}
        </span>
      )}
      <div className={cn("ap-msg-bubble", isUser && "ap-msg-bubble--user")}
           style={{ opacity: msg.state === "evicted" ? 0.5 : 1,
                    display: msg.state === "evicted" ? "flex" : undefined,
                    alignItems: msg.state === "evicted" ? "center" : undefined,
                    gap: msg.state === "evicted" ? 6 : undefined }}>
        {msg.state === "evicted" && <EvictedTag />}
        {msg.state === "evicted" ? (
          <span style={{ color: "var(--text3)" }}>{displayContent}</span>
        ) : (<>
        {thinkingText && (
          <details className="ap-think-block" open={isThinking || !displayContent}>
            <summary>Thinking Process</summary>
            <div className="ap-think-content">{thinkingText}</div>
          </details>
        )}
        {isThinking && !thinkingText && !displayContent
          ? <span style={{ color: "var(--text3)" }}>Thinking…</span>
          : renderedContent
            ? <div className="ap-markdown" dangerouslySetInnerHTML={renderedContent} />
            : displayContent
        }
        </>)}
      </div>
      {isUser && <span className="ap-msg-prefix" style={{ color: "var(--blue)" }}>{">"}</span>}
    </div>
  );
}

// Tool activity panel — collapsed=live indicator, expanded=scrollable log
function ToolActivityPanel({
  activities,
  liveActivity,
}: {
  activities: ToolActivity[];
  liveActivity: ToolActivity | null;
}) {
  const [expanded, setExpanded] = useState(false);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (expanded && logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [activities, expanded]);

  const statusColor = (s: ToolActivity["status"]) =>
    s === "error" ? "var(--danger)" : s === "confirm" ? "#fbbf24" : "var(--accent)";

  if (!expanded) {
    // Collapsed: single line showing live or last activity
    const show = liveActivity ?? activities[activities.length - 1];
    return (
      <div className="ap-activity-bar ap-activity-bar--collapsed" onClick={() => setExpanded(true)}>
        {show ? (
          <>
            <span className="ap-activity-dot" style={{ background: statusColor(show.status) }} />
            <span className="ap-activity-name">{show.name}</span>
            {show.summary && <span className="ap-activity-summary">· {show.summary}</span>}
            {show.durationMs && <span className="ap-activity-dur">{show.durationMs}ms</span>}
          </>
        ) : (
          <span style={{ color: "var(--text3)", fontSize: 9 }}>No tool activity yet</span>
        )}
        <ChevronUp size={10} style={{ marginLeft: "auto", color: "var(--text3)", flexShrink: 0 }} />
      </div>
    );
  }

  // Expanded: full log
  return (
    <div className="ap-activity-panel">
      <div className="ap-activity-header" onClick={() => setExpanded(false)} style={{ cursor: "pointer" }}>
        <span className="ap-activity-title">Tool Activity</span>
        <span className="ap-activity-count">{activities.length}</span>
        <button className="ap-activity-collapse" onClick={(e) => { e.stopPropagation(); setExpanded(false); }}>
          <ChevronDown size={10} />
        </button>
      </div>
      <div className="ap-activity-log" ref={logRef}>
        {activities.length === 0 && (
          <div className="ap-activity-empty">No tool calls yet this session.</div>
        )}
        {activities.map((a, i) => (
          <div key={i} className="ap-activity-entry">
            <span className="ap-activity-ts">{a.ts}</span>
            <span className="ap-activity-dot" style={{ background: statusColor(a.status) }} />
            <span className="ap-activity-name">{a.name}</span>
            {a.summary && <span className="ap-activity-summary">· {a.summary}</span>}
            {a.durationMs && <span className="ap-activity-dur">{a.durationMs}ms</span>}
          </div>
        ))}
        {liveActivity && (
          <div className="ap-activity-entry ap-activity-entry--live">
            <span className="ap-activity-ts">{liveActivity.ts}</span>
            <span className="ap-activity-dot" style={{ background: "var(--accent)", animation: "pulse 1s infinite" }} />
            <span className="ap-activity-name">{liveActivity.name}</span>
            {liveActivity.summary && <span className="ap-activity-summary">· {liveActivity.summary}</span>}
            <span className="ap-activity-dur">running…</span>
          </div>
        )}
      </div>
    </div>
  );
}

// Settings / Inference controls
function SettingsControls({
  opts,
  onChange,
  collapsed,
}: {
  opts: InferenceOpts;
  onChange: (o: Partial<InferenceOpts>) => void;
  collapsed: boolean;
}) {
  const [open, setOpen] = usePersistentState("rldeck_ap_settings_open", true);
  const [logRows, setLogRows] = usePersistentState("rldeck_serverlog_rows", 8);  // 139: moved from LLMServerTab
  const [logFont, setLogFont] = usePersistentState("rldeck_serverlog_font", 9);
  const [uiOpen, setUiOpen] = usePersistentState("rldeck_ap_ui_open", true);  // 140
  const [guardOpen, setGuardOpen] = usePersistentState("rldeck_ap_guard_open", false);  // 141
  if (collapsed) return null;

  if (!open) {
    return (
      <div className="ap-inference-bar" onClick={() => setOpen(true)} style={{ cursor: "pointer" }}>
        <Settings size={10} />
        <span style={{ fontWeight: 600 }}>Settings</span>
        <ChevronUp size={11} style={{ marginLeft: "auto" }} />
      </div>
    );
  }

  return (
    <div className="ap-inference-panel">
      {/* Header — clicking collapses, arrow points DOWN when open */}
      <div className="ap-inference-header" onClick={() => setOpen(false)} style={{ cursor: "pointer" }}>
        <Settings size={10} />
        <span>Settings</span>
        <button
          className="ap-session-btn"
          style={{ marginLeft: "auto", fontSize: 8, padding: "0 4px" }}
          title="Restore default settings"
          onClick={(e) => { e.stopPropagation(); onChange(DEFAULT_INFERENCE); }}
        >
          Reset
        </button>
        <ChevronDown size={11} style={{ marginLeft: 6 }} />
      </div>

      <div className="ap-inference-rows">

        {/* Thinking mode */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Enable Thinking</span>
          <button
            className={cn("toggle-switch", opts.enable_thinking && "toggle-switch--on")}
            style={{ transform: "scale(0.85)", transformOrigin: "right" }}
            onClick={() => onChange({ enable_thinking: !opts.enable_thinking })}
          >
            <span className="toggle-knob" />
          </button>
        </div>

        {/* Thinking budget (rightmost notch = unlimited) */}
        <div className="ap-inference-row" style={{
          opacity: opts.enable_thinking ? 1 : 0.4,
          pointerEvents: opts.enable_thinking ? "auto" : "none",
          transition: "opacity 0.2s ease",
        }}>
          <span className="ap-inference-label" style={{ width: 80, fontSize: 8 }}>Thinking Budget</span>
          <input type="range" min={256} max={16384} step={256}
            value={opts.thinking_budget === -1 ? 16384 : opts.thinking_budget}
            className="ap-inference-slider"
            onChange={e => { const v = parseInt(e.target.value); onChange({ thinking_budget: v >= 16384 ? -1 : v }); }}
          />
          <span className="ap-inference-val">{opts.thinking_budget === -1 ? "∞" : opts.thinking_budget}</span>
        </div>

        {/* Inference parameters */}
        {[
          { label: "Compact at", key: "compact_threshold" as const, min: 2000, max: 60000, step: 1000 },
          { label: "Hard floor", key: "hard_context_floor" as const, min: 8000, max: 60000, step: 1000 },
          { label: "Max Tokens",  key: "max_tokens"  as const, min: 256, max: 16384, step: 256  },
          { label: "Temperature", key: "temperature" as const, min: 0,   max: 2,     step: 0.05 },
        ].map(p => (
          <div key={p.key} className="ap-inference-row">
            <span className="ap-inference-label">{p.label}</span>
            <input
              type="range" min={p.min} max={p.max} step={p.step}
              value={opts[p.key] as number}
              className="ap-inference-slider"
              onChange={e => onChange({ [p.key]: parseFloat(e.target.value) })}
            />
            <span className="ap-inference-val">{opts[p.key]}</span>
          </div>
        ))}


        {/* ── Include in export ── */}
        <div style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase",
            letterSpacing: "0.07em", borderTop: "1px solid var(--border)", marginTop: 6 }}>
          Include in clipboard
        </div>
        <div style={{ display: "flex", gap: 16, padding: "4px 8px 8px", alignItems: "center" }}>
          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 9, color: "var(--text2)", cursor: "pointer" }}>
            Tool Calls
            <button className={cn("toggle-switch", opts.include_tools && "toggle-switch--on")}
              style={{ transform: "scale(0.85)", margin: 0 }}
              onClick={() => onChange({ include_tools: !opts.include_tools })}>
              <span className="toggle-knob" />
            </button>
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 9, color: "var(--text2)", cursor: "pointer" }}>
            Thinking Tokens
            <button className={cn("toggle-switch", opts.include_thinking && "toggle-switch--on")}
              style={{ transform: "scale(0.85)", margin: 0 }}
              onClick={() => onChange({ include_thinking: !opts.include_thinking })}>
              <span className="toggle-knob" />
            </button>
          </label>
        </div>

        {/* UI container (patch 140) - persisted open-state */}
        <div className="ap-ui-compact" style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>
          <div onClick={() => setUiOpen(!uiOpen)} style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase", letterSpacing: "0.07em", cursor: "pointer", display: "flex", alignItems: "center" }}>
            <span>🎛 UI</span>
            {uiOpen ? <ChevronDown size={11} style={{ marginLeft: "auto" }} /> : <ChevronUp size={11} style={{ marginLeft: "auto" }} />}
          </div>
          {uiOpen && (<>
            <div className="ap-inference-row">
              <span className="ap-inference-label">Input Rows</span>
              <input type="range" min={1} max={15} step={1}
                value={opts.input_rows}
                className="ap-inference-slider"
                onChange={e => onChange({ input_rows: parseInt(e.target.value) })}
              />
              <span className="ap-inference-val">{opts.input_rows}</span>
            </div>
            <div className="ap-inference-row">
              <span className="ap-inference-label">Chat Font</span>
              <input type="range" min={9} max={20} step={1}
                value={opts.chat_font_size}
                className="ap-inference-slider"
                onChange={e => onChange({ chat_font_size: parseInt(e.target.value) })}
              />
              <span className="ap-inference-val">{opts.chat_font_size}</span>
            </div>
            <div className="ap-inference-row">
              <span className="ap-inference-label">Log Rows</span>
              <input type="range" min={3} max={10} step={1}
                value={logRows}
                className="ap-inference-slider"
                onChange={e => setLogRows(parseInt(e.target.value))}
              />
              <span className="ap-inference-val">{logRows}</span>
            </div>
            <div className="ap-inference-row">
              <span className="ap-inference-label">Log Font</span>
              <input type="range" min={7} max={16} step={1}
                value={logFont}
                className="ap-inference-slider"
                onChange={e => setLogFont(parseInt(e.target.value))}
              />
              <span className="ap-inference-val">{logFont}</span>
            </div>
          </>)}
        </div>


        {/* ── Guardrails ── */}
        <div style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>
          <div onClick={() => setGuardOpen(!guardOpen)} style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase", letterSpacing: "0.07em", cursor: "pointer", display: "flex", alignItems: "center" }}>
            <span>🛡 Guardrails</span>
            {guardOpen ? <ChevronDown size={11} style={{ marginLeft: "auto" }} /> : <ChevronUp size={11} style={{ marginLeft: "auto" }} />}
          </div>
          {guardOpen && (<>

        {/* 2-column boolean grid */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "4px 8px", padding: "2px 8px 8px" }}>
          {([
            { key: "require_confirmation_for_delete", label: "Confirm delete",  title: "Ask before deleting runs or presets" },
            { key: "require_confirmation_for_start",  label: "Confirm start",   title: "Ask before autonomously starting a run" },
            { key: "require_confirmation_for_stop",   label: "Confirm stop",    title: "Ask before autonomously stopping a run" },
            { key: "require_confirmation_for_edit",   label: "Confirm edit",    title: "Ask before editing a preset parameter" },
          ] as const).map(g => (
            <div key={g.key} style={{ display: "flex", alignItems: "center", justifyContent: "space-between",
                gap: 4, padding: "3px 4px", background: "var(--surface3)", borderRadius: 3 }}>
              <span style={{ fontSize: 9, color: "var(--text2)" }} title={g.title}>{g.label}</span>
              <button
                className={cn("toggle-switch",
                  ((opts as any).guardrails?.[g.key] ?? (g.key === "require_confirmation_for_delete")) && "toggle-switch--on"
                )}
                style={{ transform: "scale(0.75)", flexShrink: 0 }}
                onClick={() => {
                  const cur = (opts as any).guardrails ?? {};
                  const def = g.key === "require_confirmation_for_delete";
                  onChange({ guardrails: { ...cur, [g.key]: !(cur[g.key] ?? def) } } as any);
                }}
              >
                <span className="toggle-knob" />
              </button>
            </div>
          ))}
        </div>

        {/* Number guardrails */}
        {([
          { key: "max_tool_rounds",      label: "Max tool rounds",    min: 1, max: 30,  title: "Max tool calls per message before stopping" },
          { key: "max_consecutive_runs", label: "Max auto-runs",      min: 1, max: 20,  title: "Max consecutive runs the agent can start autonomously" },
        ] as const).map(g => {
          const cur = (opts as any).guardrails ?? {};
          const defaults: Record<string, number> = { max_tool_rounds: 10, max_consecutive_runs: 5 };
          const val = cur[g.key] ?? defaults[g.key];
          return (
            <div key={g.key} className="ap-inference-row" title={g.title}>
              <span className="ap-inference-label" style={{ fontSize: 9 }}>{g.label}</span>
              <input type="range" min={g.min} max={g.max} step={1}
                value={val} className="ap-inference-slider"
                onChange={e => onChange({ guardrails: { ...cur, [g.key]: parseInt(e.target.value) } } as any)}
              />
              <span className="ap-inference-val">{val}</span>
            </div>
          );
        })}
        </>)}
        </div>

      </div>
    </div>
  );
}


// ── Main AutopilotPanel ───────────────────────────────────────────────────────

const DEFAULT_INFERENCE: InferenceOpts = {
  temperature: 0.6, top_p: 0.95, max_tokens: 4096, enable_thinking: false, thinking_budget: -1,
  input_rows: 2, include_tools: true, include_thinking: true,
  compact_threshold: 24000,
  hard_context_floor: 28000,
  chat_font_size: 10,
};

function AutopilotPanelBase({ isRunning, width, onCollapse, onExpand }: Props) {
  const collapsed = width <= COLLAPSED_W + 10;

  // ── Core state ──────────────────────────────────────────────────────────────
  const [enabled,       setEnabled]       = useState(true);  // patch026: always-on
  const [messages,      setMessages]      = useState<Message[]>([]);
  const [activities,    setActivities]    = useState<ToolActivity[]>([]);
  const [liveActivity,  setLiveActivity]  = useState<ToolActivity | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<PendingConfirm | null>(null);
  const [input,         setInput]         = useState("");
  const [streaming,     setStreaming]      = useState(false);
  const [sessions,      setSessions]      = useState<{name: string; modified: string}[]>([]);
  const [showSessions,  setShowSessions]  = useState(false);
  const [curSession,    setCurSession]    = useState("default");
  const [agentName] = usePersistentState("agent_name", "Alice");
  const [renaming,      setRenaming]      = useState(false);
  const [renameVal,     setRenameVal]     = useState("");
  const [tokenRefresh,  setTokenRefresh]  = useState(0);
  const [copyDone,      setCopyDone]      = useState(false);
  const [inferenceOpts, setInferenceOpts] = usePersistentState<InferenceOpts>("rldeck_ap_inference", DEFAULT_INFERENCE);
  const [soundSettings, setSoundSettings] = useState<SoundSettings>(() => {
    try {
      const saved = localStorage.getItem("rldeck_ap_sound");
      return saved ? { ...DEFAULT_SOUND_SETTINGS, ...JSON.parse(saved) } : DEFAULT_SOUND_SETTINGS;
    } catch { return DEFAULT_SOUND_SETTINGS; }
  });

  // Persist sound settings
  useEffect(() => {
    try { localStorage.setItem("rldeck_ap_sound", JSON.stringify(soundSettings)); } catch {}
  }, [soundSettings]);

  // patch098: inference settings now persist via usePersistentState (server-backed)

  const updateSound = useCallback((patch: Partial<SoundSettings>) => {
    setSoundSettings(prev => ({ ...prev, ...patch }));
  }, []);

  const abortRef     = useRef<AbortController | null>(null);
  const chatEndRef   = useRef<HTMLDivElement>(null);
  const inputRef     = useRef<HTMLTextAreaElement>(null);

  // ── Auto-scroll conversation ───────────────────────────────────────────────
  const convRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const onJump = (e: Event) => {
      const seq = (e as CustomEvent).detail;
      let node = convRef.current?.querySelector(`[data-seq="${seq}"]`) as HTMLElement | null;
      if (!node) node = convRef.current?.querySelector(`[data-fold-from="${seq}"]`) as HTMLElement | null;
      if (!node) return;  // truly absent -> no-op
      node.scrollIntoView({ block: "center", behavior: "smooth" });
      node.style.transition = "background 0.15s"; node.style.background = "rgba(59,167,118,0.18)";
      setTimeout(() => { node.style.background = ""; }, 900);
    };
    window.addEventListener("ap-jump-to-seq", onJump);
    return () => window.removeEventListener("ap-jump-to-seq", onJump);
  }, []);
  const restoredRef = useRef(false);
  const atBottomRef = useRef(sessionStorage.getItem("ap_at_bottom") !== "0");
  const lastMsgLen = messages.length ? (messages[messages.length - 1].content?.length ?? 0) : 0;
  useEffect(() => {
const el = convRef.current;
    if (el && !restoredRef.current) {
      if (messages.length === 0) return;            // wait for /history to render
      restoredRef.current = true;
      requestAnimationFrame(() => {
        const saved = Number(sessionStorage.getItem("ap_scroll") || 0);
        el.scrollTop = saved > 0 ? Math.min(saved, el.scrollHeight) : el.scrollHeight;
      });
      return;
    }
    if (atBottomRef.current) chatEndRef.current?.scrollIntoView({ behavior: streaming ? "auto" : "smooth" });
  }, [messages.length, lastMsgLen, streaming]);  // patch029: not on in-place tool toggles

  // ── Keep focus on input — restore after streaming ends ──────────────────────
  useEffect(() => {
    if (!streaming && enabled) {
      // Small timeout lets React flush state before focusing
      const t = setTimeout(() => inputRef.current?.focus(), 50);
      return () => clearTimeout(t);
    }
  }, [streaming, enabled]);

  // ── Load sessions on mount ─────────────────────────────────────────────────
  const loadSessionList = useCallback(async () => {
    const d = await fetch(`${AP_BASE}/session`).then(r => r.json()).catch(() => ({ sessions: [] }));
    setSessions(d.sessions ?? []);
    if (d.current) setCurSession(d.current);
  }, []);

  useEffect(() => { loadSessionList(); }, [loadSessionList]);

  const commitRename = useCallback(async () => {
    const name = renameVal.trim();
    setRenaming(false);
    if (!name || name === curSession) return;
    await fetch(`${AP_BASE}/session/save`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }).catch(() => {});
    setCurSession(name);
    loadSessionList();
  }, [renameVal, curSession, loadSessionList]);

  // patch029: restore durable conversation on mount, INCLUDING tool frames
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);  // 156: one kebab open at a time
  useEffect(() => {
    if (openMenuId == null) return;
    const close = () => setOpenMenuId(null);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [openMenuId]);
  const reloadHistoryRef = useRef<null | (() => void)>(null);
  const handleBubbleAction = useCallback((eventId: number, action: "pin" | "unpin" | "restore" | "evict") => {
    const ep = action === "pin" ? "/pin" : action === "unpin" ? "/unpin" : action === "evict" ? "/evict" : "/restore";
    fetch(`${AP_BASE}${ep}`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turn_ids: [String(eventId)] }) })
      .then(() => { window.dispatchEvent(new Event("autopilot-activity")); reloadHistoryRef.current?.(); })
      .catch(() => {});
  }, []);
  const reloadHistory = useCallback(() => {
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
          const meta = { eventId: it.event_id, state: it.state, pinned: !!it.pinned, seq: it.seq, tokenCount: it.token_count };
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
  }, []);

  useEffect(() => { reloadHistoryRef.current = reloadHistory; }, [reloadHistory]);
  useEffect(() => { reloadHistory(); }, [reloadHistory]);
  useEffect(() => {
    const onActivity = () => { if (!streaming) reloadHistory(); };
    window.addEventListener("autopilot-activity", onActivity);
    return () => window.removeEventListener("autopilot-activity", onActivity);
  }, [reloadHistory, streaming]);

  // ── Auto-enable when LLM server comes online ────────────────────────────────

  // ── Sync inference opts to backend ─────────────────────────────────────────
  const pushInferenceOpts = useCallback(async (opts: InferenceOpts) => {
    const backendOpts = {
      temperature: opts.temperature,
      top_p: opts.top_p,
      max_tokens: opts.max_tokens,
      enable_thinking: opts.enable_thinking,
      thinking_budget: opts.thinking_budget,
    };
    await fetch(`${AP_BASE}/inference`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ options: backendOpts }),
    }).catch(() => {});
  }, []);

  // ── Sync guardrails to backend when they change ───────────────────────────
  const pushGuardrails = useCallback(async (guardrails: Record<string, any>) => {
    for (const [key, value] of Object.entries(guardrails)) {
      await fetch(`${AP_BASE}/guardrails`, {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ key, value }),
      }).catch(() => {});
    }
  }, []);

  const handleInferenceChange = useCallback((patch: Partial<InferenceOpts>) => {
    setInferenceOpts(prev => {
      const next = { ...prev, ...patch };
      pushInferenceOpts(next);
      // If guardrails changed, sync those too
      if ("guardrails" in patch && patch.guardrails) {
        pushGuardrails(patch.guardrails as Record<string, any>);
      }
      return next;
    });
  }, [pushInferenceOpts, pushGuardrails]);

  // ── Enable/disable ─────────────────────────────────────────────────────────
  const handleToggleEnabled = useCallback(() => {
    if (enabled) {
      // Disable: abort any in-flight stream
      abortRef.current?.abort();
      abortRef.current = null;
      setStreaming(false);
    }
    setEnabled(e => !e);
  }, [enabled]);

  // ── Toggle tool frame expand ───────────────────────────────────────────────
  const handleToolToggle = useCallback((msgId: string) => {
    setMessages(prev => prev.map(m =>
      m.id === msgId && m.toolCall
        ? { ...m, toolCall: { ...m.toolCall, expanded: !m.toolCall.expanded } }
        : m
    ));
  }, []);

  // ── Update a tool frame's result ───────────────────────────────────────────
  const updateToolFrame = useCallback((callId: string, patch: Partial<ToolCallFrame>) => {
    setMessages(prev => prev.map(m =>
      m.toolCall?.id === callId
        ? { ...m, toolCall: { ...m.toolCall!, ...patch } }
        : m
    ));
  }, []);

  // ── Main send function ─────────────────────────────────────────────────────
  const handleSend = useCallback(async (overrideMessage?: string) => {
    let text = (overrideMessage ?? input).trim();
    if (inferenceOpts.enable_thinking && !overrideMessage) {
      text += "\n\n(Please reason step-by-step. You MUST wrap your reasoning entirely inside <think> and </think> tags before providing your final answer.)";
    }
    if (!text || streaming) return;

    setInput("");
    setStreaming(true);

    // Play start sound when sending a message that triggers a run (heuristic)
    if (soundSettings.enabled && soundSettings.startFile &&
        /start|launch|run|begin|train/i.test(text)) {
      playSound(soundSettings.startFile);
    }

    // Add user message
    const userMsgId = uid();
    setMessages(prev => [...prev, { id: userMsgId, role: "user", content: text }]);

    // Placeholder assistant message (streaming)
    let currentAssistantMsgId = uid();
    setMessages(prev => [...prev, { id: currentAssistantMsgId, role: "assistant", content: "", thinking: true }]);
    let expectNewAssistantMsg = false;

    // Create abort controller for this stream
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const response = await fetch(`${AP_BASE}/chat`, {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ message: text, inference_options: inferenceOpts }),
        signal:  controller.signal,
      });

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }

      const reader  = response.body.getReader();
      const decoder = new TextDecoder();
      let   buffer  = "";

      // Remove thinking indicator once first content arrives
      let firstToken = true;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        let event = "";
        for (const line of lines) {
          if (line.startsWith("event: ")) {
            event = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            const data = JSON.parse(line.slice(6));

            if (event === "token" && expectNewAssistantMsg) {
              currentAssistantMsgId = uid();
              setMessages(prev => [...prev, { id: currentAssistantMsgId, role: "assistant", content: "", thinking: true }]);
              expectNewAssistantMsg = false;
            }

            await handleSSEEvent(event, data, currentAssistantMsgId, firstToken);

            if (event === "token") {
              firstToken = false;
            } else if (event === "tool_result" || event === "tool_confirm") {
              expectNewAssistantMsg = true;
              firstToken = true;
            }
          }
        }
      }

    } catch (err: any) {
      if (err.name !== "AbortError") {
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId
            ? { ...m, content: `Error: ${err.message}`, thinking: false }
            : m
        ));
      }
    } finally {
      setStreaming(false);
      setLiveActivity(null);
      setTokenRefresh(n => n + 1);
      // Focus is restored via useEffect watching streaming (below)
    }
  }, [input, streaming, inferenceOpts]);

  // ── SSE event handler ──────────────────────────────────────────────────────
  const handleSSEEvent = useCallback(async (
    event: string,
    data:  any,
    assistantMsgId: string,
    isFirstToken: boolean,
  ) => {
    switch (event) {

      case "token": {
        setMessages(prev => prev.map(m => {
          if (m.id === assistantMsgId) {
            let appendText = data.content || "";
            // If backend natively streams reasoning_content, inject <think> tags so the UI parses it
            if (data.reasoning_content) {
               if (!m.content.includes("<think>")) appendText = "<think>\n" + data.reasoning_content;
               else appendText = data.reasoning_content;
            }
            return { ...m, content: m.content + appendText, thinking: false };
          }
          return m;
        }));
        break;
      }

      case "tool_start": {
        const frame: ToolCallFrame = {
          id:       data.id,
          name:     data.name,
          args:     data.args,
          summary:  data.summary,
          status:   "running",
          expanded: false,
        };
        // Insert tool message after the current assistant message
        setMessages(prev => {
          // Remove thinking state from assistant message
          const updated = prev.map(m =>
            m.id === assistantMsgId ? { ...m, thinking: false } : m
          );
          return [...updated, { id: uid(), role: "tool" as MsgRole, content: "", toolCall: frame }];
        });
        setLiveActivity({
          ts:     nowStr(),
          name:   data.name,
          summary: data.summary,
          status: "done",
        });
        break;
      }

      case "tool_result": {
        updateToolFrame(data.id, {
          result:     data.result,
          durationMs: data.duration_ms,
          status:     data.result?.error ? "error" : "done",
        });
        const activity: ToolActivity = {
          ts:          nowStr(),
          name:        data.name,
          summary:     data.summary,
          durationMs:  data.duration_ms,
          status:      data.result?.error ? "error" : "done",
        };
        setActivities(prev => [...prev, activity]);
        setLiveActivity(null);
        break;
      }

      case "tool_confirm": {
        updateToolFrame(data.id, { status: "confirm" });
        setPendingConfirm({
          id:     data.id,
          name:   data.name,
          action: data.action,
          detail: data.detail,
        });
        const activity: ToolActivity = {
          ts:     nowStr(),
          name:   data.name,
          summary: "⚠ awaiting confirmation",
          status: "confirm",
        };
        setActivities(prev => [...prev, activity]);
        setLiveActivity(null);
        break;
      }

      case "system": {
        setMessages(prev => [...prev, { id: uid(), role: "system" as MsgRole, content: data.content || "" }]);
        break;
      }

      case "error": {
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId
            ? { ...m, content: m.content + `\n\n⚠ ${data.message}`, thinking: false }
            : m
        ));
        if (soundSettings.enabled && soundSettings.alertFile) {
          playSound(soundSettings.alertFile);
        }
        break;
      }

      case "done": {
        setTimeout(() => reloadHistory(), 0);  // 093: resync chat with spine (evict/restore/pin/compaction)
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId ? { ...m, thinking: false } : m
        ));
        if (soundSettings.enabled && soundSettings.finishFile) {
          playSound(soundSettings.finishFile);
        }
        break;
      }
    }
  }, [updateToolFrame]);

  // ── Confirmation resolution ────────────────────────────────────────────────
  const handleConfirm = useCallback(async (confirmed: boolean) => {
    if (!pendingConfirm) return;
    const action = pendingConfirm.action;
    setPendingConfirm(null);

    await fetch(`${AP_BASE}/confirm`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ action, confirmed }),
    }).catch(() => {});

    // Continue the agent loop with a follow-up
    const followUp = confirmed
      ? `The user confirmed the ${action}. Please continue.`
      : `The user cancelled the ${action}. Do not retry this deletion.`;

    await handleSend(followUp);
  }, [pendingConfirm, handleSend]);

  // ── Session management ─────────────────────────────────────────────────────
  const handleSaveSession = useCallback(async () => {
    const name = `session_${new Date().toISOString().slice(0, 16).replace("T", "_").replace(":", "-")}`;
    await fetch(`${AP_BASE}/session/save`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({
        name,
        include_tools: inferenceOpts.include_tools,
        include_thinking: inferenceOpts.include_thinking
      }),
    }).catch(() => {});
    loadSessionList();
  }, [loadSessionList, inferenceOpts.include_tools, inferenceOpts.include_thinking]);

  const handleLoadSession = useCallback(async (name: string) => {
    const d = await fetch(`${AP_BASE}/session/load`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ name }),
    }).then(r => r.json()).catch(() => null);
    if (d?.ok) {
      setShowSessions(false);
      // Reload history from backend context
      const ctx = await fetch(`${AP_BASE}/context`).then(r => r.json()).catch(() => null);
      setMessages([{
        id:      uid(),
        role:    "system",
        content: `Session "${name}" loaded (${d.message_count} messages).`,
      }]);
      setTokenRefresh(n => n + 1);
    }
  }, []);

  const handleClearHistory = useCallback(async () => {
    await fetch(`${AP_BASE}/session`, { method: "DELETE" }).catch(() => {});
    setMessages([]);
    setActivities([]);
    setTokenRefresh(n => n + 1);
  }, []);

  const handleCopyChat = useCallback(() => {
    const text = messages
      .map(m => {
        if (m.role === "tool" && m.toolCall) {
          return inferenceOpts.include_tools ? `[TOOL CALL: ${m.toolCall.name}]\nArgs: ${JSON.stringify(m.toolCall.args, null, 2)}\nResult: ${JSON.stringify(m.toolCall.result, null, 2)}` : null;
        }
        let c = m.content;
        if (!inferenceOpts.include_thinking) {
          c = c.replace(/<think>[\s\S]*?(?:<\/think>|$)/g, '').trim();
        }
        return c ? `[${m.role.toUpperCase()}] ${c}` : null;
      })
      .filter(Boolean)
      .join("\n\n");
    navigator.clipboard.writeText(text);
    setCopyDone(true);
    setTimeout(() => setCopyDone(false), 1500);
  }, [messages, inferenceOpts.include_tools, inferenceOpts.include_thinking]);

  // ── Input key handler ──────────────────────────────────────────────────────
  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }, [handleSend]);


  const copyTooltip = `Copy conversation${inferenceOpts.include_tools || inferenceOpts.include_thinking ? ` (with ${[inferenceOpts.include_tools && "tools", inferenceOpts.include_thinking && "thinking"].filter(Boolean).join(" & ")})` : ""}`;
  const saveTooltip = `Save session${inferenceOpts.include_tools || inferenceOpts.include_thinking ? ` (with ${[inferenceOpts.include_tools && "tools", inferenceOpts.include_thinking && "thinking"].filter(Boolean).join(" & ")})` : ""}`;

  // ── Collapsed sidebar ──────────────────────────────────────────────────────
  if (collapsed) {
    return (
      <div className="autopilot-panel autopilot-panel--collapsed" style={{ width: COLLAPSED_W, flexShrink: 0 }}>
        <div className="autopilot-header">
          <div className="autopilot-title">
            <Zap size={12} className={cn("autopilot-icon", enabled && "autopilot-icon--active")} />
          </div>
          <button className="icon-btn" onClick={onExpand} title="Expand autopilot">
            <ChevronLeft size={12} />
          </button>
        </div>
      </div>
    );
  }

  // ── Full panel ─────────────────────────────────────────────────────────────
  return (
    <div className="autopilot-panel" style={{ width, flexShrink: 0, display: "flex", flexDirection: "column" }}>

      {/* Header */}
      <div className="autopilot-header">
        <div className="autopilot-title">
          <Zap size={12} className={cn("autopilot-icon", enabled && "autopilot-icon--active")} />
          <span>{agentName}</span>
          <span style={{ opacity: 0.4, margin: "0 3px" }}>/</span>
          {renaming ? (
            <input className="ap-session-btn" autoFocus value={renameVal}
              style={{ fontSize: 11, width: Math.max(8, renameVal.length + 1) + "ch" }}
              onChange={e => setRenameVal(e.target.value)}
              onBlur={commitRename}
              onKeyDown={e => { if (e.key === "Enter") commitRename(); if (e.key === "Escape") setRenaming(false); }}
            />
          ) : (
            <Tooltip text="Click to rename session" position="top" align="left">
              <button className="ap-session-btn" style={{ padding: "0 4px", width: "auto", height: "auto" }}
                onClick={() => { setRenameVal(curSession); setRenaming(true); }}>
                <span style={{ fontSize: 11, whiteSpace: "nowrap" }}>{curSession}</span>
              </button>
            </Tooltip>
          )}
        </div>
        <div style={{ display: "flex", gap: 3, alignItems: "center" }}>
          {/* Sound toggle */}
          <button
            className={cn("icon-btn", soundSettings.enabled && "icon-btn--active")}
            style={{ fontSize: 12, padding: "0 3px" }}
            title={soundSettings.enabled ? "Sounds ON — click to mute" : "Sounds OFF — click to enable"}
            onClick={() => updateSound({ enabled: !soundSettings.enabled })}
          >
            {soundSettings.enabled ? "🔊" : "🔇"}
          </button>
          <button className="icon-btn" onClick={onCollapse} title="Collapse autopilot">
            <ChevronRight size={12} />
          </button>
        </div>
      </div>

      {/* Server status */}
      <ServerStatusBar endpoint="http://127.0.0.1:8080" />

      {/* Conversation — flex: 1, scrollable */}
      <div className="ap-conversation" ref={convRef} style={{ fontSize: inferenceOpts.chat_font_size }} onScroll={(e) => { const el = e.target as HTMLDivElement; const ab = el.scrollHeight - el.scrollTop - el.clientHeight < 16; atBottomRef.current = ab; sessionStorage.setItem("ap_scroll", String(el.scrollTop)); sessionStorage.setItem("ap_at_bottom", ab ? "1" : "0"); }}>
        {messages.length === 0 && (
          <div className="ap-empty">
            <Zap size={20} style={{ opacity: 0.2 }} />
            <span>Send a message to start</span>
          </div>
        )}

        {messages.map(msg => (
          <div key={msg.id} data-seq={msg.seq ?? undefined}>
            <MessageBubble msg={msg} onToolToggle={handleToolToggle} onAction={handleBubbleAction}
              menuOpen={openMenuId === msg.id} onMenuToggle={(id) => setOpenMenuId(cur => cur === id ? null : id)} />
          </div>
        ))}

        {/* Confirmation dialog inline at bottom of conversation */}
        {pendingConfirm && (
          <ConfirmDialog
            pending={pendingConfirm}
            onConfirm={() => handleConfirm(true)}
            onCancel={() => handleConfirm(false)}
          />
        )}

        <div ref={chatEndRef} />
      </div>

      {/* Input area */}
      <div className="ap-input-area">
        <textarea
          ref={inputRef}
          className="ap-input"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={enabled ? "Ask or instruct… (Enter to send)" : "Enable autopilot to chat"}
          disabled={!enabled}
          rows={inferenceOpts.input_rows}
        />
        <button
          className={cn("ap-send-btn", (streaming || !input.trim() || !enabled) && "ap-send-btn--disabled")}
          onClick={() => handleSend()}
          disabled={streaming || !input.trim() || !enabled || !!pendingConfirm}
          title="Send (Enter)"
        >
          {streaming
            ? <span className="ap-send-spinner">⟳</span>
            : <Send size={12} />}
        </button>
      </div>

{/* Session toolbar */}
      <div className="ap-session-bar">
        <TokenCounter refreshKey={tokenRefresh} />
        <BudgetGauge refreshKey={tokenRefresh} />
        <CompactButton onCompacted={() => { setTokenRefresh(n => n + 1); window.dispatchEvent(new Event("autopilot-activity")); reloadHistory(); }} />
        <div style={{ flex: 1 }} />
        <Tooltip text={copyTooltip} position="top" align="right">
          <button className="ap-session-btn" onClick={handleCopyChat}>
            {copyDone ? <Check size={11} /> : <Copy size={11} />}
          </button>
        </Tooltip>
        <Tooltip text={saveTooltip} position="top" align="right">
          <button className="ap-session-btn" onClick={handleSaveSession}>
            <Save size={11} />
          </button>
        </Tooltip>
        <Tooltip text="Load session" position="top" align="right">
          <button
            className={cn("ap-session-btn", showSessions && "ap-session-btn--active")}
            onClick={() => setShowSessions(s => !s)}
          >
            <FolderOpen size={11} />
          </button>
        </Tooltip>
        <Tooltip text="Clear conversation" position="top" align="right">
          <button className="ap-session-btn" onClick={handleClearHistory}>
            <RotateCcw size={11} />
          </button>
        </Tooltip>
      </div>

      {/* Session picker dropdown */}
      {showSessions && (
        <div className="ap-session-list">
          {sessions.length === 0 && <div className="ap-session-empty">No saved sessions</div>}
          {sessions.map(s => (
            <div key={s.name} className="ap-session-item" onClick={() => handleLoadSession(s.name)}>
              <span className="ap-session-name">{s.name}</span>
              <span className="ap-session-date">{s.modified.slice(0, 16)}</span>
            </div>
          ))}
        </div>
      )}

      {/* Inference controls */}
      <SettingsControls opts={inferenceOpts} onChange={handleInferenceChange} collapsed={collapsed} />

      {/* Tool activity panel */}
      <ToolActivityPanel activities={activities} liveActivity={liveActivity} />
      <AutopilotServerLog />

          </div>
  );
}

export const AutopilotPanel = React.memo(AutopilotPanelBase);
