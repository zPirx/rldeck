// frontend/src/components/workshop/AutopilotServerLog.tsx
// patch036: foldable LLM-server log strip. Uses the shared useServerLog buffer
// (survives tab switches). Foldable like ToolActivityPanel; whole expanded
// header is clickable to collapse; no drag handle. Rows/font from shared keys
// written by the LLM server panel.
import React, { useEffect, useRef, useCallback } from "react";
import { usePersistentState } from "@/hooks/usePersistentState";
import { useServerLog } from "@/hooks/useServerLog";
import { ChevronUp, ChevronDown } from "lucide-react";

const NEAR_BOTTOM = 40;

export function AutopilotServerLog() {
  const [collapsed, setCollapsed]   = usePersistentState("rldeck_serverlog_collapsed", false);
  const [rows]                      = usePersistentState("rldeck_serverlog_rows", 8);
  const [fontSize]                  = usePersistentState("rldeck_serverlog_font", 9);
  const [autoScroll, setAutoScroll] = usePersistentState("rldeck_serverlog_scroll", true);
  const [lines]                     = useServerLog();

  const bodyRef = useRef<HTMLDivElement>(null);
  const isProgrammaticScroll = useRef(false);

  useEffect(() => {
    if (collapsed || !autoScroll || !bodyRef.current) return;
    const el = bodyRef.current;
    isProgrammaticScroll.current = true;
    el.scrollTop = el.scrollHeight;
    requestAnimationFrame(() => { isProgrammaticScroll.current = false; });
  }, [lines, collapsed, autoScroll]);

  useEffect(() => {
    const el = bodyRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (e.deltaY < 0) setAutoScroll(false);
      else if (e.deltaY > 0) requestAnimationFrame(() => {
        if (!el) return;
        const dist = el.scrollHeight - el.scrollTop - el.clientHeight;
        if (dist <= NEAR_BOTTOM) setAutoScroll(true);
      });
    };
    el.addEventListener("wheel", onWheel, { passive: true });
    return () => el.removeEventListener("wheel", onWheel);
  }, [setAutoScroll, collapsed]);

  const handleScroll = useCallback(() => {
    if (isProgrammaticScroll.current || !bodyRef.current) return;
    const el = bodyRef.current;
    const dist = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (dist <= NEAR_BOTTOM && !autoScroll) setAutoScroll(true);
  }, [autoScroll, setAutoScroll]);

  const lastLine = lines.length ? lines[lines.length - 1] : "no server output";
  const lineHeight = Math.round(fontSize * 1.5);
  const barBase: React.CSSProperties = {
    display: "flex", alignItems: "center", gap: 6, padding: "2px 8px",
    borderTop: "1px solid var(--border)", fontSize, fontFamily: "var(--font-mono)", color: "var(--text3)",
  };

  if (collapsed) {
    return (
      <div style={{ ...barBase, cursor: "pointer" }} onClick={() => setCollapsed(false)} title="Expand LLM server log">
        <span style={{ fontWeight: 600, flexShrink: 0 }}>LLM</span>
        <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", flex: 1 }}>{lastLine}</span>
        <ChevronUp size={10} style={{ flexShrink: 0 }} />
      </div>
    );
  }

  return (
    <div style={{ borderTop: "1px solid var(--border)", display: "flex", flexDirection: "column" }}>
      <div style={{ ...barBase, borderTop: "none", cursor: "pointer" }} onClick={() => setCollapsed(true)} title="Collapse">
        <span style={{ fontWeight: 600, flexShrink: 0 }}>LLM SERVER</span>
        <span>{lines.length}</span>
        <button
          onClick={(e) => { e.stopPropagation(); setAutoScroll(!autoScroll); }}
          title="Autoscroll (pauses on wheel-up, resumes at bottom)"
          style={{ marginLeft: "auto", background: "none", border: "none", cursor: "pointer",
                   color: autoScroll ? "var(--accent)" : "var(--text3)", fontSize, padding: 0, fontFamily: "var(--font-mono)" }}
        >scroll</button>
        <ChevronDown size={10} style={{ flexShrink: 0 }} />
      </div>
      <div
        ref={bodyRef}
        onScroll={handleScroll}
        style={{ height: rows * lineHeight, overflowY: "auto", padding: "2px 8px",
                 fontFamily: "var(--font-mono)", fontSize, lineHeight: `${lineHeight}px`, color: "var(--text2)" }}
      >
        {lines.length === 0
          ? <div style={{ color: "var(--text3)", opacity: 0.6 }}>no server output yet</div>
          : lines.map((l, i) => <div key={i} style={{ whiteSpace: "pre-wrap", wordBreak: "break-all" }}>{l}</div>)}
      </div>
    </div>
  );
}
