// frontend/src/components/workshop/LogTerminal.tsx
import React, { useEffect, useRef, useState, useMemo, useCallback } from "react";
import { usePersistentState } from "@/hooks/usePersistentState";
import { Copy, Check, Minimize2, Maximize2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Tooltip } from "../Tooltip";
import type { LogEntry, RunConfig } from "@/hooks/useMetricsSocket";

// ─────────────────────────────────────────────────────────────────────────────
// STABLE UI COMPONENTS (Defined outside to prevent unmounting on re-render)
// ─────────────────────────────────────────────────────────────────────────────

const Sep = () => (
  <div style={{ width: 1, height: 12, background: "var(--border2)", flexShrink: 0 }} />
);

const Toggle = ({
  label, on, onClick, tip,
}: { label: string; on: boolean; onClick: () => void; tip: string }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
    <span style={{ fontSize: 9, color: "var(--text3)", textTransform: "uppercase" }}>{label}</span>
    <Tooltip text={tip}>
      <button
        className={cn("toggle-switch", on && "toggle-switch--on")}
        onClick={onClick}
      >
        <span className="toggle-knob" />
      </button>
    </Tooltip>
  </div>
);

function SummaryPills({ message }: { message: string }) {
  const cleaned = message.replace(/^-+\s*/, "").replace(/\s*-+$/, "").trim();
  if (!cleaned.includes("|") && !cleaned.includes(":")) {
    return (
      <div className="log-summary-row">
        <span className="log-pill log-pill--accent">
          <span className="log-pill-value">{cleaned || message}</span>
        </span>
      </div>
    );
  }
  const parts = cleaned.split("|").map(p => p.trim()).filter(Boolean);
  return (
    <div className="log-summary-row">
      {parts.map((part, i) => {
        const partKey = `${i}:${part}`;
        const colon = part.indexOf(":");
        if (colon === -1) {
          return <span key={partKey} className="log-pill log-pill--accent"><span className="log-pill-value">{part}</span></span>;
        }
        const label = part.slice(0, colon).trim();
        const val = part.slice(colon + 1).trim();
        const ll = label.toLowerCase();
        let pillClass = "log-pill--default";
        if (ll.includes("avg") || ll.includes("max") || ll.includes("score")) pillClass = "log-pill--score";
        else if (ll.includes("loss")) pillClass = "log-pill--loss";
        else if (ll.includes("death") || ll.includes("\u03b5") || ll.includes("steps/s")) pillClass = "log-pill--meta";
        else if (ll.startsWith("eps ") || ll.startsWith("ep ")) pillClass = "log-pill--accent";
        return (
          <span key={partKey} className={cn("log-pill", pillClass)}>
            <span className="log-pill-label">{label}:</span>
            <span className="log-pill-value">{val}</span>
          </span>
        );
      })}
    </div>
  );
}

const LogLine = React.memo(({ l }: { l: any }) => (
  <div className={cn('log-line', `log-line--${l.kind}`)}>
    <span className='log-ts'>{l.ts}</span>
    {l.kind === "summary" ? <SummaryPills message={l.message} /> : <span className="log-text">{l.message}</span>}
  </div>
));

// ─────────────────────────────────────────────────────────────────────────────
// INTERVAL CONTROL
// ─────────────────────────────────────────────────────────────────────────────
const INTERVAL_MIN = 10, INTERVAL_MAX = 10000, INTERVAL_STEP = 50;

function IntervalControl({ initialValue, isRunning }: { initialValue: number; isRunning: boolean }) {
  const [value, setValue] = useState(String(initialValue));
  const [sent, setSent] = useState(false);
  const [sending, setSending] = useState(false);
  const debounceRef = useRef<any>();
  const prevInit = useRef(initialValue);

  useEffect(() => {
    if (initialValue !== prevInit.current) {
      prevInit.current = initialValue;
      setValue(String(initialValue));
    }
  }, [initialValue]);

  const send = useCallback(async (raw: string) => {
    const n = parseInt(raw, 10);
    if (!Number.isFinite(n)) return;
    const clamped = Math.min(INTERVAL_MAX, Math.max(INTERVAL_MIN, n));
    setSending(true);
    try {
      await fetch("/api/train/tune", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target: "summary_log_interval_episodes", value: clamped }),
      });
      setSent(true);
      setTimeout(() => setSent(false), 1500);
    } finally { setSending(false); }
  }, []);

  const adjust = (dir: number) => {
    const base = Math.min(INTERVAL_MAX, Math.max(INTERVAL_MIN, parseInt(value, 10) || initialValue));
    const next = String(Math.min(INTERVAL_MAX, Math.max(INTERVAL_MIN, base + dir * INTERVAL_STEP)));
    setValue(next);
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => send(next), 400);
  };

  return (
    <div className="tuning-input-wrap">
      <button className="tune-btn" onClick={() => adjust(-1)} disabled={!isRunning}>−</button>
      <input
        className={cn("tuning-input", sent && "tuning-input--sent", sending && "tuning-input--sending")}
        style={{ width: 42 }} type="number" value={value} disabled={!isRunning}
        onChange={e => { setValue(e.target.value); clearTimeout(debounceRef.current); debounceRef.current = setTimeout(() => send(e.target.value), 600); }}
      />
      <button className="tune-btn" onClick={() => adjust(1)} disabled={!isRunning}>+</button>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// MAIN COMPONENT
// ─────────────────────────────────────────────────────────────────────────────

export function LogTerminal({
  wsConnected, collapsed, onToggleCollapse, externalLogs, isRunning = false, runConfig = null,
}: any) {
  const [showSystem, setShowSystem] = usePersistentState("rldeck_log_sys", false);
  const [showRaw, setShowRaw] = usePersistentState("rldeck_log_raw", true);
  const [showSummaries, setShowSummaries] = usePersistentState("rldeck_log_sum", true);
  const [autoScroll, setAutoScroll] = usePersistentState("rldeck_log_scr", true);
  const [copied, setCopied] = useState(false);

  const bottomRef = useRef<HTMLDivElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  const isProgrammaticScroll = useRef(false);

  const initialInterval = (runConfig as any)?.training?.summary_log_interval_episodes ?? 100;

  const visibleLines = useMemo(() => {
    const logs = externalLogs ?? [];
    return logs.filter(l => {
      if (l.kind === "error" || l.kind === "warn") return true;
      if (l.kind === "system") return showSystem;
      if (l.kind === "episode") return showRaw;
      if (l.kind === "summary") return showSummaries;
      return true;
    });
  }, [externalLogs, showSystem, showRaw, showSummaries]);

  // ── Auto-scroll Logic ──
  // Rules:
  //   DISABLE  → user wheels UP inside the log body
  //   RE-ENABLE → user wheels DOWN and lands at/near bottom,
  //               OR user drags the scrollbar all the way to the bottom
  //   Programmatic scrolls (from autoscroll itself) → never affect state
  //   Mouse leaving the panel → no effect

  const NEAR_BOTTOM = 40; // px threshold for "close enough to bottom"

  // Scroll to bottom whenever new lines arrive and autoscroll is on
  useEffect(() => {
    if (collapsed || !autoScroll || !bodyRef.current) return;
    const el = bodyRef.current;
    isProgrammaticScroll.current = true;
    // Use direct property assignment — faster than scrollIntoView and
    // doesn't trigger layout thrashing in long lists
    el.scrollTop = el.scrollHeight;
    // Release the guard on the next animation frame so that the resulting
    // scroll event (which fires asynchronously) is still blocked
    requestAnimationFrame(() => {
      isProgrammaticScroll.current = false;
    });
  }, [visibleLines, collapsed, autoScroll]);

  // Wheel handler: the ONLY place autoscroll gets disabled or re-enabled
  // by user input. Attached as non-passive so we can call preventDefault
  // if we ever need to (we don't here, but the infrastructure is correct).
  useEffect(() => {
    const el = bodyRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (e.deltaY < 0) {
        // Scrolling UP → user is reading history, disable autoscroll
        setAutoScroll(false);
      } else if (e.deltaY > 0) {
        // Scrolling DOWN → re-enable if we land near the bottom
        // We read the position after the browser processes the scroll,
        // hence requestAnimationFrame
        requestAnimationFrame(() => {
          if (!el) return;
          const dist = el.scrollHeight - el.scrollTop - el.clientHeight;
          if (dist <= NEAR_BOTTOM) {
            setAutoScroll(true);
          }
        });
      }
    };
    el.addEventListener("wheel", onWheel, { passive: true });
    return () => el.removeEventListener("wheel", onWheel);
  }, [setAutoScroll]); // setAutoScroll is stable (from usePersistentState)

  // onScroll: only handles the scrollbar-drag-to-bottom case.
  // Does NOT disable autoscroll — only wheel-up does that.
  const handleScroll = useCallback(() => {
    if (isProgrammaticScroll.current || !bodyRef.current) return;
    const el = bodyRef.current;
    const dist = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (dist <= NEAR_BOTTOM && !autoScroll) {
      // User dragged the scrollbar all the way down → re-enable
      setAutoScroll(true);
    }
    // Intentionally NOT disabling autoscroll here — that's wheel-up's job
  }, [autoScroll, setAutoScroll]);

  const toggleAutoScroll = () => {
    const next = !autoScroll;
    setAutoScroll(next);
    if (next && bodyRef.current) {
      // Manual re-enable via the toolbar button → jump to bottom immediately
      isProgrammaticScroll.current = true;
      bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
      requestAnimationFrame(() => {
        isProgrammaticScroll.current = false;
      });
    }
  };

  const handleCopy = () => {
    const text = visibleLines.map(l => `[${l.ts}] ${l.message}`).join("\n");
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className={cn("log-terminal", collapsed && "log-terminal--collapsed")}
         style={collapsed ? undefined : { display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}>
      <div className="log-header">
        <span className="panel-title">Log</span>
        <div className={cn("ws-dot-sm", wsConnected ? "ws-dot--on" : "ws-dot--off")} />
        <span style={{ fontSize: 9, color: "var(--text3)", marginLeft: 4 }}>{visibleLines.length}</span>

        <div style={{ display: "flex", gap: 6, marginLeft: "auto", alignItems: "center" }}>
          <Toggle label="Scroll" on={autoScroll} onClick={toggleAutoScroll} tip="Toggle Autoscroll" />
          <Sep />
          <Toggle label="Raw Eps" on={showRaw} onClick={() => setShowRaw(!showRaw)} tip="Show individual episodes" />
          <Sep />
          <Toggle label="Summaries" on={showSummaries} onClick={() => setShowSummaries(!showSummaries)} tip="Show interval summaries" />
          <IntervalControl initialValue={initialInterval} isRunning={isRunning} />
          <Sep />
          <Toggle label="System" on={showSystem} onClick={() => setShowSystem(!showSystem)} tip="Show system messages" />
          <Sep />
          <button className="icon-btn" onClick={onToggleCollapse}>
            {collapsed ? <Maximize2 size={11} /> : <Minimize2 size={11} />}
          </button>
          <button className="icon-btn" onClick={handleCopy}>
            {copied ? <Check size={11} /> : <Copy size={11} />}
          </button>
        </div>
      </div>

      {!collapsed && (
        <div className="log-body" ref={bodyRef} onScroll={handleScroll}>
          {visibleLines.length === 0 && (
            <div style={{ padding: "12px 8px", color: "var(--text3)", fontSize: 10 }}>
              Waiting for training logs...
            </div>
          )}
          {visibleLines.slice(-100).map(l => <LogLine key={l.id} l={l} />)}
          <div ref={bottomRef} />
        </div>
      )}
    </div>
  );
}
