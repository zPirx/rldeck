// frontend/src/components/workshop/TuningPanel.tsx
import React, { useState, useRef, useCallback, useEffect } from "react";
import { usePersistentState } from "@/hooks/usePersistentState";
import { cn } from "@/lib/utils";
import { GripVertical, Plus, RotateCcw, Save } from "lucide-react";
import { AddParamsOverlay } from "./AddParamsOverlay";
import { ALL_TUNABLE_PARAMS } from "@/lib/params";
import { Tooltip } from "../Tooltip";
import type { MetricPayload, RunConfig } from "@/hooks/useMetricsSocket";

function getPlaceholder(row: any, metrics: MetricPayload | null, runConfig: RunConfig | null): string {
  if (row.metricKey && metrics) {
    const v = (metrics as any)[row.metricKey];
    if (v !== null && v !== undefined) {
      return typeof v === "number" ? (row.decimals > 0 ? v.toFixed(row.decimals) : String(Math.round(v))) : String(v);
    }
  }
  if (row.path && runConfig) {
    // Navigate dot-notation paths safely
    const v = row.path.split('.').reduce((o: any, i: string) => (o ? o[i] : undefined), runConfig);
    if (v !== null && v !== undefined) {
      return typeof v === "number" ? (row.decimals > 0 ? v.toFixed(row.decimals) : String(Math.round(v))) : String(v);
    }
  }
  return "";
}

function TuningInputRow({ row, isRunning, placeholder, dragProps }: any) {
  const [value,   setValue]   = useState("");
  const[sending, setSending] = useState(false);
  const [sent,    setSent]    = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>();

  const prevPlaceholder = useRef(placeholder);
  useEffect(() => {
    if (placeholder !== prevPlaceholder.current) {
      prevPlaceholder.current = placeholder;
      setValue("");
    }
  }, [placeholder]);

  const isBool = row.type === "boolean";

  const send = useCallback(async (val: string) => {
    const num = isBool ? (val === "true" ? 1 : 0) : parseFloat(val);
    if (!isBool && isNaN(num)) return;
    setSending(true);
    try {
      await fetch("/api/train/tune", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ target: row.ipcKey || row.path.split(".").pop(), value: num }),
      });
      setSent(true);
      window.dispatchEvent(new CustomEvent("app-event", { detail: `Updated ${row.label} to ${num}` }));
      setTimeout(() => setSent(false), 1500);
    } finally { setSending(false); }
  }, [row.path, row.label]);

  const adjust = useCallback((dir: number) => {
    const base = parseFloat(value || placeholder || "0") || 0;
    const next = base + dir * row.step;
    const clamped = row.min !== undefined ? Math.max(row.min, next) : next;
    const str = row.decimals === 0 ? String(Math.round(clamped)) : clamped.toFixed(row.decimals).replace(/\.?0+$/, "");
    setValue(str);
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => send(str), 600);
  },[value, placeholder, row, send]);

  const boolOn = isBool && (value === "true" || (!value && placeholder === "true"));

  return (
    <div className="tuning-row" {...dragProps.container}>
      <div {...dragProps.handle} style={{ cursor: "grab", paddingRight: 4, color: "var(--text3)", display: "flex", alignItems: "center" }} title="Drag to reorder">
        <GripVertical size={10} />
      </div>
      <label className="tuning-label" title={row.tooltip}>{row.label}</label>
      <div className="tuning-input-wrap">
        {isBool ? (
          <button
            className={cn("toggle-switch", boolOn && "toggle-switch--on")}
            disabled={!isRunning}
            onClick={() => { const next = boolOn ? "false" : "true"; setValue(next); send(next); }}
          >
            <span className="toggle-knob" />
          </button>
        ) : (
          <>
            <button className="tune-btn" onClick={() => adjust(-1)} disabled={!isRunning}>−</button>
            <input
              className={cn("tuning-input", sent && "tuning-input--sent", sending && "tuning-input--sending")}
              type="text"
              value={value}
              placeholder={placeholder || "—"}
              disabled={!isRunning}
              onChange={e => setValue(e.target.value)}
              onKeyDown={e => {
                if (e.key === "ArrowUp")   { e.preventDefault(); adjust(1);   }
                if (e.key === "ArrowDown") { e.preventDefault(); adjust(-1);  }
                if (e.key === "Enter")     { send(value); }
              }}
              onWheel={e => { e.preventDefault(); adjust(e.deltaY < 0 ? 1 : -1); }}
            />
            <button className="tune-btn" onClick={() => adjust(1)} disabled={!isRunning}>+</button>
          </>
        )}
      </div>
    </div>
  );
}

function TuningPanelBase({ metrics, runConfig, isRunning, pinnedPaths, onPinnedPathsChange, activeGame }: any) {
  const [collapsed, setCollapsed] = usePersistentState("rldeck_tune_col", false);
  const [showAddParams, setShowAddParams] = useState(false);
  const [interimEnabled, setInterimEnabled] = usePersistentState("rldeck_interim_en", false);

  const [draggedIdx, setDraggedIdx] = useState<number | null>(null);
  const [dragOverIdx, setDragOverIdx] = useState<number | null>(null);

  const epCurrent = metrics?.episode_current;
  const epTotal   = metrics?.episode_total ?? runConfig?.num_episodes;
  const runConfigKey = runConfig?.preset_name ?? runConfig?.algorithm ?? "no-run";

  const handleDragStart = (e: React.DragEvent, index: number) => {
    setDraggedIdx(index);
    e.dataTransfer.effectAllowed = "move";
  };
  const handleDragEnter = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    if (draggedIdx !== null && draggedIdx !== index) setDragOverIdx(index);
  };
  const handleDrop = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    if (draggedIdx !== null && draggedIdx !== index) {
      const newPaths = [...pinnedPaths];
      const [removed] = newPaths.splice(draggedIdx, 1);
      newPaths.splice(index, 0, removed);
      onPinnedPathsChange(newPaths);
    }
    setDraggedIdx(null);
    setDragOverIdx(null);
  };

  const handleRestoreRewards = () => {
    const rs = runConfig?.game_setup?.ruleset_settings || runConfig?.game_setup?.ruleset_params;
    if (!rs) return;
    const keys =["reward_food", "reward_death", "reward_step", "reward_closer", "reward_further", "max_steps_food_factor"];
    keys.forEach(k => {
      if (rs[k] !== undefined) {
        fetch("/api/train/tune", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target: k, value: Number(rs[k]) })
        });
      }
    });
    window.dispatchEvent(new CustomEvent("app-event", { detail: "Restored preset rewards via IPC" }));
  };

  const handleSaveSummary = () => {
    fetch("/api/train/tune", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: "request_save_summary", value: 1 })
    });
    window.dispatchEvent(new CustomEvent("app-event", { detail: "Requested Interim Summary via IPC" }));
  };

  const toggleInterim = () => {
    const next = !interimEnabled;
    setInterimEnabled(next);
    fetch("/api/train/tune", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: "save_interim_outputs", value: next ? 1 : 0 })
    });
  };

  useEffect(() => {
    if (isRunning) {
      fetch("/api/train/tune", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target: "save_interim_outputs", value: interimEnabled ? 1 : 0 })
      });
    }
  }, [isRunning, interimEnabled]);

  return (
    <div className={cn("tuning-panel", collapsed && "tuning-panel--collapsed")} style={{ maxHeight: "none", flex: 1, minHeight: 0 }}>
      {showAddParams && (
        <AddParamsOverlay
          catalog={ALL_TUNABLE_PARAMS.filter(p => p.games.includes("*") || p.games.includes(activeGame))}
          pinnedPaths={pinnedPaths}
          onSave={onPinnedPathsChange}
          onClose={() => setShowAddParams(false)}
        />
      )}

      <div className="panel-toolbar">
        <span className="panel-title">Live Tuning</span>
        <button className="preset-action-btn" style={{ padding: "2px 6px", fontSize: 9, marginLeft: 4 }}
          onClick={() => setShowAddParams(true)} title="Add or remove live tuning parameters">
          <Plus size={10} /> Add
        </button>
        <div style={{ flex: 1 }} />
        <button className="pill" onClick={() => setCollapsed(c => !c)}>
          {collapsed ? "Show" : "Hide"}
        </button>
      </div>

      {!collapsed && (
        <div style={{ display: "flex", flexDirection: "column", flex: 1, minHeight: 0 }}>

          <div style={{ display: "flex", gap: 6, padding: "6px 8px", borderBottom: "1px solid var(--border)", flexShrink: 0, alignItems: "center" }}>
             <button className="action-btn action-btn--ghost" onClick={handleRestoreRewards} disabled={!isRunning} title="Restore original reward params" style={{ padding: "3px 6px", fontSize: 9}}>
               <RotateCcw size={10} /> Restore Rew.
             </button>
             <button className="action-btn action-btn--secondary" onClick={handleSaveSummary} disabled={!isRunning} title="Generate summary JSON instantly" style={{ padding: "3px 6px", fontSize: 9}}>
               <Save size={10} /> Summary
             </button>
             <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
               <Tooltip text="Toggle periodic interim summaries" align="right" position="bottom">
                 <span style={{ fontSize: 9, color: "var(--text3)", cursor: "help", whiteSpace: "nowrap" }}>Interims</span>
               </Tooltip>
               <button
                 className={cn("toggle-switch", interimEnabled && "toggle-switch--on")}
                 onClick={toggleInterim}
                 disabled={!isRunning}
               >
                 <span className="toggle-knob" />
               </button>
             </div>
          </div>

          <div className="tuning-rows">
            {!isRunning && <div className="tuning-disabled-notice">Start a run to enable live tuning</div>}
            {pinnedPaths.length === 0 && <div className="qp-empty">Click + Add to pin parameters</div>}

            {pinnedPaths.map((path, index) => {
              const rowDef = ALL_TUNABLE_PARAMS.find(p => p.path === path);
              if (!rowDef) return null;

              const dragProps = {
                container: {
                  draggable: true,
                  onDragStart: (e: any) => handleDragStart(e, index),
                  onDragEnter: (e: any) => handleDragEnter(e, index),
                  onDragOver: (e: any) => e.preventDefault(),
                  onDrop: (e: any) => handleDrop(e, index),
                  onDragEnd: () => { setDraggedIdx(null); setDragOverIdx(null); },
                  style: {
                    opacity: draggedIdx === index ? 0.4 : 1,
                    borderTop: dragOverIdx === index && draggedIdx !== null && draggedIdx > index ? "2px solid var(--accent)" : undefined,
                    borderBottom: dragOverIdx === index && draggedIdx !== null && draggedIdx < index ? "2px solid var(--accent)" : "1px solid var(--border)",
                  }
                },
                handle: {}
              };

              return (
                <TuningInputRow
                  key={`${runConfigKey}-${path}`}
                  row={rowDef}
                  isRunning={isRunning}
                  placeholder={getPlaceholder(rowDef, metrics, runConfig)}
                  dragProps={dragProps}
                />
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export const TuningPanel = React.memo(TuningPanelBase);
