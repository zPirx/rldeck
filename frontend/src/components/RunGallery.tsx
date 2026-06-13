// frontend/src/components/workshop/RunGallery.tsx
//
// Fixes:
// 1. Clicking an active/ongoing run now shows a LIVE METRICS panel instead of
//    fetching from /api/runs/__ongoing__ (which doesn't exist).
// 2. The "detail" state is cleared when clicking the ongoing row so old
//    historical data is never shown for the active run.

import { useState, useEffect, useCallback, useRef } from "react";
import { LineChart, Line, ResponsiveContainer, YAxis, Tooltip } from "recharts";
import { Trash2, Play, GitFork, FolderOpen, RefreshCw, ChevronUp, ChevronDown, Copy, Check, Radio } from "lucide-react";
import { cn } from "@/lib/utils";
import { ConfirmDialog } from "../ConfirmDialog";
import type { MetricPayload, TrainingStatus } from "@/hooks/useMetricsSocket";

interface Run {
  run_id: string; preset_name: string; algorithm: string; grid_size: string;
  max_score: number; avg_score_final: number; episode_count: number;
  duration_str: string; date_completed: string; termination_code: string;
  output_path: string; parent_run_id?: string; sparkline?: number[];
  total_env_steps?: number;
}
interface RunDetail extends Run { summary?: any; checkpoints?: string[]; sparkline: number[]; }
type SortKey = "timestamp_end" | "max_score" | "preset_name" | "run_id" | "algorithm" | "grid_size" | "termination_code";

const TERM_LABELS: Record<string, string> = {
  completed_target_episodes: "Completed",
  stop_graceful_ipc:         "Stopped",
  keyboard_interrupt:        "Interrupted",
  runtime_error:             "Error",
  crashed:                   "Crashed",
  completed:   "Completed",
  finished:    "Completed",
  interrupted: "Interrupted",
  error:       "Error",
};

function termClass(code: string): string {
  if (!code) return "unknown";
  if (code.startsWith("completed") || code === "finished") return "completed";
  if (code.startsWith("stop")) return "stop";
  if (code.startsWith("keyboard") || code === "interrupted") return "keyboard";
  if (code.startsWith("runtime") || code === "error") return "runtime";
  return "unknown";
}

const OPTIONAL_COLS = [
  { key: "algo",  label: "Algorithm" },
  { key: "grid",  label: "Grid" },
  { key: "avg",   label: "Avg" },
  { key: "eps",   label: "Episodes" },
  { key: "dur",   label: "Duration" },
  { key: "spark", label: "Curve" },
] as const;
type OptCol = typeof OPTIONAL_COLS[number]["key"];

const EVENT_LOG: string[] = [];
function pushEvent(msg: string) {
  EVENT_LOG.push(`${new Date().toLocaleTimeString()} ${msg}`);
  if (EVENT_LOG.length > 50) EVENT_LOG.shift();
}

function Sparkline({ data }: { data?: number[] }) {
  if (!data || data.length === 0) return <span style={{ color: "var(--text3)" }}>—</span>;
  return (
    <div style={{ height: 20, width: "100%" }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data.map((v, i) => ({ i, v }))}>
          <Line type="monotone" dataKey="v" stroke="#00e5a0" strokeWidth={1.2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── Live Ongoing Panel ────────────────────────────────────────────────────────
// Shown in the detail pane when the user clicks the active training row.
// Displays real-time KPIs from the WebSocket metrics stream.
function LiveMetricsPanel({
  status, metrics, runConfig, chartData, onClose,
}: {
  status: TrainingStatus;
  metrics: MetricPayload | null;
  runConfig: any | null;
  chartData: any[];
  onClose: () => void;
}) {
  const ep = metrics?.episode_current;
  const epTotal = metrics?.episode_total;
  const progress = ep && epTotal ? (ep / epTotal) * 100 : 0;
  const algo = runConfig?.agent?.algorithm ?? runConfig?.algorithm ?? "—";
  const grid = runConfig?.game_setup?.grid_size ?? runConfig?.grid_size ?? "—";

  const fmt = (v: any, d = 2) => {
    if (v === null || v === undefined) return "—";
    return typeof v === "number" ? v.toFixed(d) : String(v);
  };

  const tc = (metrics as any)?.termination_counts ?? {};
  const total = Object.values(tc as Record<string, number>).reduce((a: number, b: number) => a + b, 0) || 1;

  return (
    <div className="run-detail">
      <div className="run-detail-header">
        <div style={{ minWidth: 0, flex: 1 }}>
          <div className="detail-run-id" style={{ color: "var(--accent)", display: "flex", alignItems: "center", gap: 6 }}>
            <Radio size={11} style={{ animation: "pulse 1.5s infinite", flexShrink: 0 }} />
            {status.active_run ?? "Training…"}
          </div>
          <div className="detail-meta">
            <span className="tag" style={{ color: "var(--accent)", borderColor: "rgba(0,229,160,0.3)" }}>LIVE</span>
            {algo !== "—" && <span className="tag">{algo}</span>}
            {grid !== "—" && <span className="tag">{grid}</span>}
            {status.preset_name && <span className="tag">{status.preset_name}</span>}
          </div>
        </div>
        <button className="icon-btn" onClick={onClose}>✕</button>
      </div>

      {/* Progress bar */}
      {ep !== undefined && epTotal !== undefined && (
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, color: "var(--text3)" }}>
            <span>Episode progress</span>
            <span>{ep} / {epTotal}</span>
          </div>
          <div style={{ height: 3, background: "var(--surface3)", borderRadius: 2, overflow: "hidden" }}>
            <div style={{ width: `${progress}%`, height: "100%", background: "var(--accent)", borderRadius: 2, transition: "width 0.3s ease" }} />
          </div>
        </div>
      )}

      {/* Live KPI grid */}
      <div className="detail-stats-grid">
        {[
          { label: "Current Score", value: fmt(metrics?.score, 0),         accent: true },
          { label: "Avg Score",     value: fmt(metrics?.avg_score_100, 2)              },
          { label: "Best This Run", value: fmt(metrics?.max_score_run, 0)              },
          { label: "Avg Loss",      value: fmt(metrics?.avg_loss_100, 4)               },
          { label: "Epsilon",       value: fmt(metrics?.epsilon, 3)                    },
          { label: "Steps/s",       value: fmt(metrics?.steps_per_sec, 0)              },
          { label: "Score Δ",       value: fmt(metrics?.score_delta, 2)                },
          { label: "ETA",           value: metrics?.eta_str ?? "—"                     },
          { label: "Efficiency",    value: fmt(metrics?.sample_efficiency, 1)          },
          { label: "Last Term",     value: metrics?.termination_reason?.replace(/_/g, " ") ?? "—" },
        ].map(s => (
          <div key={s.label} className="detail-stat">
            <span className="detail-stat-label">{s.label}</span>
            <span className={cn("detail-stat-value", s.accent && "accent")}>{s.value}</span>
          </div>
        ))}
      </div>

      {/* Live score curve */}
      {chartData.length > 1 && (
        <div className="detail-section">
          <span className="detail-section-label">Score curve (live)</span>
          <div style={{ height: 70 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData.map((d: any) => ({ ep: d.ep, v: d.score }))}>
                <YAxis hide domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{ background: "#0f1117", border: "1px solid #1e2535", borderRadius: 4, fontSize: 10 }}
                  formatter={(v: any) => [typeof v === "number" ? v.toFixed(2) : v, "Score"]}
                  itemStyle={{ color: "#00e5a0" }}
                  labelFormatter={(ep) => `Ep ${ep}`}
                />
                <Line type="monotone" dataKey="v" stroke="#00e5a0" strokeWidth={1.5} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Death breakdown */}
      {Object.keys(tc).length > 0 && (
        <div className="detail-section">
          <span className="detail-section-label">Death breakdown</span>
          <div className="term-breakdown">
            {Object.entries(tc as Record<string, number>).map(([k, v]) => (
              <span key={k} className="term-chip">
                {k.replace(/_/g, " ")}: {((v / total) * 100).toFixed(0)}%
              </span>
            ))}
          </div>
        </div>
      )}

      <div style={{ fontSize: 9, color: "var(--text3)", marginTop: 4, textAlign: "center" }}>
        Updates live via WebSocket · Click another run to view its history
      </div>
    </div>
  );
}

function RunDetailPanel({ run, onClose, onRefresh, onLoadPreset }: {
  run: RunDetail; onClose: () => void; onRefresh: () => void; onLoadPreset?: (name: string) => void;
}) {
  const [deleting, setDeleting] = useState(false);

  const handleDelete = async () => {
    if (!window.confirm(`Delete run ${run.run_id.slice(-8)}?`)) return;
    setDeleting(true);
    await fetch(`/api/runs/${run.run_id}?delete_from_disk=true`, { method: "DELETE" });
    pushEvent(`Deleted ${run.run_id.slice(-8)}`);
    setDeleting(false); onClose(); onRefresh();
  };

  const results = run.summary?.results_summary ?? {};
  const tc = results.termination_counts ?? {};
  const total = Object.values(tc as Record<string, number>).reduce((a: number, b: number) => a + b, 0) || 1;

  return (
    <div className="run-detail">
      <div className="run-detail-header">
        <div style={{ minWidth: 0, flex: 1 }}>
          <div className="detail-run-id" title={run.run_id}>{run.run_id}</div>
          <div className="detail-meta">
            <span className="tag">{run.algorithm}</span>
            <span className="tag">{run.grid_size}</span>
            <span className="tag" style={{ maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis" }}>{run.preset_name}</span>
          </div>
        </div>
        <button className="icon-btn" onClick={onClose} title="Close detail">✕</button>
      </div>

      <div className="detail-stats-grid">
        {[
          { label: "Max Score",  value: run.max_score?.toFixed(0) ?? "—", accent: true },
          { label: "Avg Score",  value: run.avg_score_final?.toFixed(2) ?? "—" },
          { label: "Episodes",   value: String(run.episode_count ?? run.summary?.results_summary?.total_episodes_completed ?? "—") },
          { label: "Duration",   value: run.duration_str },
          { label: "Env Steps",  value: (run.summary?.results_summary?.total_env_steps ?? run.total_env_steps ?? 0).toLocaleString() },
          { label: "Date",       value: run.date_completed ?? "—" },
        ].map(s => (
          <div key={s.label} className="detail-stat">
            <span className="detail-stat-label">{s.label}</span>
            <span className={cn("detail-stat-value", s.accent && "accent")}>{s.value}</span>
          </div>
        ))}
      </div>

      {Object.keys(tc).length > 0 && (
        <div className="detail-section">
          <span className="detail-section-label">Termination</span>
          <div className="term-breakdown">
            {Object.entries(tc).map(([k, v]) => (
              <span key={k} className="term-chip">
                {k.replace(/_/g, " ")}: {((v as number) / total * 100).toFixed(0)}%
              </span>
            ))}
          </div>
        </div>
      )}

      {run.sparkline?.length > 0 && (
        <div className="detail-section">
          <span className="detail-section-label">Score curve</span>
          <div style={{ height: 60 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={run.sparkline.map((v, i) => ({ i, v }))}>
                <Line type="monotone" dataKey="v" stroke="#00e5a0" strokeWidth={1.2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {run.checkpoints && run.checkpoints.length > 0 && (
        <div className="detail-section">
          <span className="detail-section-label">Checkpoints ({run.checkpoints.length})</span>
          <div className="checkpoint-list">
            {run.checkpoints.slice(0, 3).map(c => <span key={c} className="checkpoint-chip">{c}</span>)}
            {run.checkpoints.length > 3 && <span className="checkpoint-chip checkpoint-chip--more">+{run.checkpoints.length - 3}</span>}
          </div>
        </div>
      )}

      <div className="detail-actions">
        <button className="action-btn action-btn--primary"><Play size={11} /> Resume</button>
        <button className="action-btn action-btn--secondary"><GitFork size={11} /> Fine-tune</button>
        {run.preset_name && onLoadPreset && (
          <button className="action-btn action-btn--ghost"
            onClick={() => { onLoadPreset(run.preset_name); pushEvent(`Loaded preset: ${run.preset_name}`); }}>
            Load Preset
          </button>
        )}
        <button className="action-btn action-btn--ghost"
          onClick={() => fetch("/api/runs/open-folder", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: run.output_path }) })}
          title={run.output_path}>
          <FolderOpen size={11} /> Folder
        </button>
        <button className={cn("action-btn action-btn--danger", deleting && "action-btn--loading")}
          onClick={handleDelete} disabled={deleting}>
          <Trash2 size={11} /> {deleting ? "Deleting…" : "Delete"}
        </button>
      </div>
    </div>
  );
}

function ScoreFilter({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  const adjust = (dir: number, shift: boolean) => {
    const current = parseFloat(value) || 0;
    const next = Math.max(0, current + dir * (shift ? 10 : 1));
    onChange(next === 0 ? "" : String(Math.round(next)));
  };
  return (
    <div className="score-filter-wrap" onWheel={e => { e.preventDefault(); adjust(e.deltaY < 0 ? 1 : -1, e.shiftKey); }}>
      <span className="score-filter-label">{label}</span>
      <button className="score-filter-btn" onClick={e => adjust(-1, e.shiftKey)}>−</button>
      <input className="score-filter-input" type="text" value={value} placeholder="—"
        onChange={e => onChange(e.target.value.replace(/[^0-9.]/g, ""))} />
      <button className="score-filter-btn" onClick={e => adjust(1, e.shiftKey)}>+</button>
      <button className={cn("score-filter-clear", !value && "score-filter-clear--empty")}
        onClick={() => onChange("")} title="Clear">×</button>
    </div>
  );
}

function EventLog({ expanded }: { expanded: boolean }) {
  const [events, setEvents] = useState<string[]>([...EVENT_LOG]);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    const id = setInterval(() => setEvents([...EVENT_LOG]), 1000);
    return () => clearInterval(id);
  }, []);
  const last = events[events.length - 1] ?? "No events yet";

  if (expanded) {
    return (
      <div className="event-log-expanded" style={{ flex: 1, display: "flex", flexDirection: "column", height: "100%", overflow: "hidden", paddingLeft: 16 }}>
        <div style={{ display: "flex", justifyContent: "space-between", paddingBottom: 4 }}>
          <span className="event-log-label">Events</span>
          <button className="icon-btn" style={{ width: 16, height: 16, marginRight: 8 }} onClick={() => { navigator.clipboard.writeText(events.join("\n")); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>
            {copied ? <Check size={9} /> : <Copy size={9} />}
          </button>
        </div>
        <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column-reverse", gap: 2, scrollbarWidth: "none", paddingRight: 8 }}>
          {[...events].reverse().map((e, i) => <div key={i} style={{ fontSize: 9, color: "var(--text2)", fontFamily: "var(--font-mono)" }}>{e}</div>)}
        </div>
      </div>
    );
  }

  return (
    <div className="event-log-bar" title={events.slice(-5).join("\n")}>
      <span className="event-log-label">Events</span>
      <span className="event-log-last">{last}</span>
      <button className="icon-btn" style={{ width: 20, height: 20, flexShrink: 0, marginRight: 8 }}
        onClick={() => { navigator.clipboard.writeText(events.join("\n")); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>
        {copied ? <Check size={9} /> : <Copy size={9} />}
      </button>
    </div>
  );
}

// ── Live Ongoing Row ──────────────────────────────────────────────────────────
function OngoingRow({
  status, metrics, runConfig, chartData, visibleCols, isSelected, onClick,
}: {
  status: TrainingStatus;
  metrics: MetricPayload | null;
  runConfig: any | null;
  chartData: any[];
  visibleCols: string[];
  isSelected: boolean;
  onClick: () => void;
}) {
  const show = (col: OptCol) => visibleCols.includes(col);
  const runId = status.active_run ?? "…";
  const preset = status.preset_name ?? "—";
  const algo = runConfig?.agent?.algorithm ?? runConfig?.algorithm ?? "—";
  const grid = runConfig?.game_setup?.grid_size ?? runConfig?.grid_size ?? "—";
  const maxScore = metrics?.max_score_run ?? 0;
  const avgScore = metrics?.avg_score_100 ?? 0;
  const ep = metrics?.episode_current;
  const epTotal = metrics?.episode_total;
  const eta = metrics?.eta_str ?? status.eta_str ?? "…";

  return (
    <tr
      className={cn("rt-tr rt-tr--ongoing", isSelected && "rt-tr--selected")}
      onClick={onClick}
      title="Click to view live metrics"
    >
      <td className="rt-td rt-td--cb">
        <Radio size={10} style={{ color: "var(--accent)", animation: "pulse 1.5s infinite" }} />
      </td>
      <td className="rt-td rt-td--id" style={{ color: "var(--accent)", fontWeight: 600 }}>
        {runId.slice(-8)}
      </td>
      <td className="rt-td rt-td--preset" title={preset}>{preset}</td>
      {show("algo")  && <td className="rt-td rt-td--algo">{algo}</td>}
      {show("grid")  && <td className="rt-td rt-td--grid">{grid}</td>}
      {show("spark") && <td className="rt-td rt-td--spark"><Sparkline data={chartData.map(d => d.score)} /></td>}
      <td className="rt-td rt-td--score" style={{ color: "var(--accent)" }}>
        {maxScore > 0 ? maxScore.toFixed(0) : "—"}
      </td>
      {show("avg")   && <td className="rt-td rt-td--avg">{avgScore > 0 ? avgScore.toFixed(1) : "—"}</td>}
      {show("eps")   && (
        <td className="rt-td rt-td--eps">
          {ep !== undefined && epTotal !== undefined ? `${ep}/${epTotal}` : "—"}
        </td>
      )}
      {show("dur")   && <td className="rt-td rt-td--dur">—</td>}
      <td className="rt-td rt-td--date" style={{ color: "var(--accent)" }}>
        ETA {eta}
      </td>
      <td className="rt-td rt-td--st">
        <span className="term-badge term-badge--ongoing">Ongoing</span>
      </td>
    </tr>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function RunGallery({
  isRunning, status, metrics, runConfig, chartData, visibleCols, onVisibleColsChange, onLoadPreset,
}: {
  isRunning: boolean;
  status: TrainingStatus;
  metrics: MetricPayload | null;
  runConfig: any | null;
  chartData: any[];
  visibleCols: string[];
  onVisibleColsChange: (cols: string[]) => void;
  onLoadPreset?: (name: string) => void;
}) {
  const [runs, setRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  // "live" means the live panel is open; "run" means a historical run detail is open
  const [detailMode, setDetailMode] = useState<"live" | "run" | null>(null);
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [search, setSearch] = useState("");
  const [algoFilter, setAlgoFilter] = useState("");
  const [presetFilter, setPresetFilter] = useState("");
  const [minScore, setMinScore] = useState("");
  const [maxScore, setMaxScore] = useState("");
  const [noScoreOnly, setNoScoreOnly] = useState(false);
  const [sortBy, setSortBy] = useState<SortKey>("timestamp_end");
  const [sortOrder, setSortOrder] = useState<"ASC" | "DESC">("DESC");
  const [listWidth, setListWidth] = useState<number | null>(null);
  const [confirmState, setConfirmState] = useState<{ message: string; detail?: string; onConfirm: () => void } | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  const galleryBodyRef   = useRef<HTMLDivElement>(null);
  const dividerDragging  = useRef(false);
  const dividerStartX    = useRef(0);
  const dividerStartW    = useRef(0);
  const lastCheckedRef   = useRef<string | null>(null);
  const autoSelectedRef  = useRef(false);
  const prevIsRunning    = useRef(false);

  const visSet = new Set(visibleCols);
  const show   = (col: OptCol) => visSet.has(col);
  const toggleCol = (col: OptCol) =>
    onVisibleColsChange(show(col) ? visibleCols.filter(c => c !== col) : [...visibleCols, col]);

  // Open historical run detail
  const openRunDetail = useCallback(async (runId: string) => {
    setSelectedId(runId);
    setDetailMode("run");
    setDetail(null);
    const data = await fetch(`/api/runs/${runId}`).then(r => r.json()).catch(() => null);
    if (data && !data.detail) setDetail(data);
  }, []);

  // Open live metrics panel (no API fetch — data comes from WebSocket props)
  const openLiveDetail = useCallback(() => {
    setSelectedId("__ongoing__");
    setDetailMode("live");
    setDetail(null); // clear any stale historical data
  }, []);

  const closeDetail = useCallback(() => {
    setSelectedId(null);
    setDetailMode(null);
    setDetail(null);
    setListWidth(null);
  }, []);

  const toggleCheck = useCallback((runId: string, shift: boolean, allRuns: Run[]) => {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (shift && lastCheckedRef.current) {
        const ids = allRuns.map(r => r.run_id);
        const a = ids.indexOf(lastCheckedRef.current);
        const b = ids.indexOf(runId);
        const [start, end] = a < b ? [a, b] : [b, a];
        ids.slice(start, end + 1).forEach(id => next.add(id));
      } else {
        next.has(runId) ? next.delete(runId) : next.add(runId);
      }
      lastCheckedRef.current = runId;
      return next;
    });
  }, []);

  const fetchRuns = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search) params.set("q", search);
      if (algoFilter) params.set("algorithm", algoFilter);
      if (presetFilter) params.set("preset", presetFilter);
      if (minScore) params.set("min_score", minScore);
      if (maxScore) params.set("max_score", maxScore);
      params.set("sort_by", ["algorithm","grid_size","termination_code"].includes(sortBy) ? "timestamp_end" : sortBy);
      params.set("sort_order", sortOrder);
      const data = await fetch(`/api/runs?${params}`).then(r => r.json()).catch(() => []);
      let list: Run[] = Array.isArray(data) ? data : [];
      if (noScoreOnly) list = list.filter(r => !r.max_score || r.max_score <= 0);
      setRuns(list);
    } finally { setLoading(false); }
  }, [search, algoFilter, presetFilter, minScore, maxScore, noScoreOnly, sortBy, sortOrder]);

  // Auto-select first completed run once on initial load
  useEffect(() => {
    if (autoSelectedRef.current || runs.length === 0) return;
    const first = runs.find(r => r.date_completed);
    if (first) { autoSelectedRef.current = true; openRunDetail(first.run_id); }
  }, [runs, openRunDetail]);

  useEffect(() => { fetchRuns(); }, [fetchRuns]);
  useEffect(() => {
    window.addEventListener("runs-changed", fetchRuns);
    return () => window.removeEventListener("runs-changed", fetchRuns);
  }, [fetchRuns]);

  // When training stops, if live panel is open switch to the completed run
  useEffect(() => {
    if (prevIsRunning.current && !isRunning) {
      const t = setTimeout(() => {
        fetchRuns();
        pushEvent("Run finished — gallery refreshed");
        // If live panel was open, close it so user sees the completed run
        if (detailMode === "live") {
          closeDetail();
        }
      }, 1500);
      return () => clearTimeout(t);
    }
    prevIsRunning.current = isRunning;
  }, [isRunning, fetchRuns, detailMode, closeDetail]);

  // Divider drag
  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!dividerDragging.current || !galleryBodyRef.current) return;
      const newW = Math.max(200, Math.min(
        e.clientX - dividerStartX.current + dividerStartW.current,
        galleryBodyRef.current.clientWidth - 200
      ));
      setListWidth(newW);
    };
    const onUp = () => {
      if (!dividerDragging.current) return;
      dividerDragging.current = false;
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, []);

  const hasDetail = detailMode !== null;

  const handleBulkDelete = () => {
    setConfirmState({
      message: `Delete ${selectedIds.size} selected runs?`,
      detail: "This will permanently remove the output folders from disk.",
      onConfirm: async () => {
        for (const id of selectedIds) {
          await fetch(`/api/runs/${id}?delete_from_disk=true`, { method: "DELETE" });
        }
        pushEvent(`Deleted ${selectedIds.size} run(s)`);
        setSelectedIds(new Set());
        closeDetail();
        setConfirmState(null);
        fetchRuns();
      },
    });
  };

  const toggleSort = (key: SortKey) => {
    if (sortBy === key) setSortOrder(o => o === "DESC" ? "ASC" : "DESC");
    else { setSortBy(key); setSortOrder("DESC"); }
  };

  const SortTh = ({ col, label, className }: { col: SortKey; label: string; className?: string }) => (
    <th className={cn("rt-th rt-th--sortable", className)} onClick={() => toggleSort(col)}>
      {label}{sortBy === col && (sortOrder === "DESC" ? <ChevronDown size={9} /> : <ChevronUp size={9} />)}
    </th>
  );

  const allAlgos   = [...new Set(runs.map(r => r.algorithm).filter(Boolean))];
  const allPresets = [...new Set(runs.map(r => r.preset_name).filter(Boolean))];

  return (
    <>
      {confirmState && (
        <ConfirmDialog
          message={confirmState.message}
          detail={confirmState.detail}
          confirmLabel="Delete"
          variant="danger"
          onConfirm={confirmState.onConfirm}
          onCancel={() => setConfirmState(null)}
        />
      )}
      <div className="run-gallery">
        {/* Toolbar */}
        <div className="gallery-toolbar">
          <span className="panel-title" style={{ flexShrink: 0 }}>Gallery</span>
          <span className="run-count" style={{ flexShrink: 0 }}>{runs.length}</span>
          {selectedIds.size > 0 && (
            <button className="action-btn action-btn--danger" style={{ flexShrink: 0 }} onClick={handleBulkDelete}>
              <Trash2 size={10} /> Delete {selectedIds.size}
            </button>
          )}
          <input className="filter-input" style={{ flex: 1, minWidth: 60 }} placeholder="Search…"
            value={search} onChange={e => setSearch(e.target.value)} />
          <select className="filter-select" value={algoFilter} onChange={e => setAlgoFilter(e.target.value)}>
            <option value="">All algos</option>
            {allAlgos.map(a => <option key={a} value={a}>{a}</option>)}
          </select>
          <select className="filter-select" value={presetFilter} onChange={e => setPresetFilter(e.target.value)}>
            <option value="">All presets</option>
            {allPresets.map(p => <option key={p} value={p}>{p}</option>)}
          </select>
          <ScoreFilter label="Min" value={minScore} onChange={setMinScore} />
          <ScoreFilter label="Max" value={maxScore} onChange={setMaxScore} />
          <button className={cn("col-toggle", noScoreOnly && "col-toggle--on")} style={{ flexShrink: 0 }}
            onClick={() => setNoScoreOnly(n => !n)}>Score=0</button>
          <button className="icon-btn" style={{ flexShrink: 0 }} onClick={fetchRuns}>
            <RefreshCw size={11} className={loading ? "spin" : ""} />
          </button>
        </div>

        {/* Column toggles */}
        <div className="col-toggles">
          <span style={{ fontSize: 9, color: "var(--text3)", marginRight: 4, flexShrink: 0 }}>Cols:</span>
          {OPTIONAL_COLS.map(c => (
            <button key={c.key} className={cn("col-toggle", show(c.key) && "col-toggle--on")} onClick={() => toggleCol(c.key)}>
              {c.label}
            </button>
          ))}
        </div>

        {/* Body */}
        <div className="gallery-body" ref={galleryBodyRef}>
          <div className="run-table-scroll" style={{ width: hasDetail && listWidth ? listWidth : hasDetail ? "58%" : "100%", flexShrink: 0 }}>
            <table className="run-table">
              <thead>
                <tr>
                  <th className="rt-th rt-th--cb">
                    <input type="checkbox" className="rt-checkbox"
                      checked={selectedIds.size === runs.length && runs.length > 0}
                      onChange={e => setSelectedIds(e.target.checked ? new Set(runs.map(r => r.run_id)) : new Set())}
                    />
                  </th>
                  <SortTh col="run_id"           label="Run ID"      className="rt-th--id" />
                  <SortTh col="preset_name"      label="Preset"      className="rt-th--preset" />
                  {show("algo")  && <SortTh col="algorithm"        label="Algorithm"  className="rt-th--algo" />}
                  {show("grid")  && <SortTh col="grid_size"        label="Grid"       className="rt-th--grid" />}
                  {show("spark") && <th className="rt-th rt-th--spark">Curve</th>}
                  <SortTh col="max_score"        label="Score"       className="rt-th--score" />
                  {show("avg")   && <th className="rt-th rt-th--avg">Avg</th>}
                  {show("eps")   && <th className="rt-th rt-th--eps">Episodes</th>}
                  {show("dur")   && <th className="rt-th rt-th--dur">Duration</th>}
                  <SortTh col="timestamp_end"    label="Finished At" className="rt-th--date" />
                  <SortTh col="termination_code" label="Status"      className="rt-th--st" />
                </tr>
              </thead>
              <tbody>
                {/* Live ongoing row */}
                {isRunning && (
                  <OngoingRow
                    status={status}
                    metrics={metrics}
                    runConfig={runConfig}
                    chartData={chartData}
                    visibleCols={visibleCols}
                    isSelected={selectedId === "__ongoing__"}
                    onClick={openLiveDetail}
                  />
                )}

                {runs.length === 0 && !loading && !isRunning && (
                  <tr><td colSpan={20} className="rt-empty">No runs found.</td></tr>
                )}

                {runs.map(run => {
                  const isChecked = selectedIds.has(run.run_id);
                  const isDetail  = selectedId === run.run_id;
                  const termKey   = termClass(run.termination_code ?? "");
                  return (
                    <tr key={run.run_id}
                      className={cn("rt-tr", isChecked && "rt-tr--checked", isDetail && "rt-tr--selected")}
                      onClick={() => openRunDetail(run.run_id)}
                    >
                      <td className="rt-td rt-td--cb" onClick={e => e.stopPropagation()}>
                        <input type="checkbox" className="rt-checkbox"
                          checked={isChecked}
                          onChange={e => { e.stopPropagation(); toggleCheck(run.run_id, (e.nativeEvent as any).shiftKey, runs); }}
                        />
                      </td>
                      <td className="rt-td rt-td--id">{run.run_id.slice(-8)}</td>
                      <td className="rt-td rt-td--preset" title={run.preset_name}>{run.preset_name ?? "—"}</td>
                      {show("algo")  && <td className="rt-td rt-td--algo">{run.algorithm ?? "—"}</td>}
                      {show("grid")  && <td className="rt-td rt-td--grid">{run.grid_size ?? "—"}</td>}
                      {show("spark") && <td className="rt-td rt-td--spark"><Sparkline data={run.sparkline} /></td>}
                      <td className="rt-td rt-td--score">{run.max_score != null && run.max_score > 0 ? run.max_score.toFixed(0) : "—"}</td>
                      {show("avg")   && <td className="rt-td rt-td--avg">{run.avg_score_final?.toFixed(1) ?? "—"}</td>}
                      {show("eps")   && <td className="rt-td rt-td--eps">{run.episode_count ?? "—"}</td>}
                      {show("dur")   && <td className="rt-td rt-td--dur">{run.duration_str}</td>}
                      <td className="rt-td rt-td--date">{run.date_completed ?? "—"}</td>
                      <td className="rt-td rt-td--st">
                        <span className={cn("term-badge", `term-badge--${termKey}`)}>
                          {TERM_LABELS[run.termination_code] ?? "—"}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {hasDetail && (
            <div className="gallery-divider"
              onMouseDown={e => {
                e.preventDefault();
                dividerDragging.current = true;
                dividerStartX.current   = e.clientX;
                const el = galleryBodyRef.current?.querySelector(".run-table-scroll") as HTMLElement | null;
                dividerStartW.current   = el ? el.offsetWidth : (listWidth ?? 400);
                document.body.style.cursor    = "ew-resize";
                document.body.style.userSelect = "none";
              }}
            />
          )}

          {/* Detail panel: live metrics OR historical run */}
          {detailMode === "live" && (
            <LiveMetricsPanel
              status={status}
              metrics={metrics}
              runConfig={runConfig}
              chartData={chartData}
              onClose={closeDetail}
            />
          )}
          {detailMode === "run" && detail && (
            <RunDetailPanel
              run={detail}
              onClose={closeDetail}
              onRefresh={fetchRuns}
              onLoadPreset={onLoadPreset}
            />
          )}
          {/* Loading state while fetching run detail */}
          {detailMode === "run" && !detail && (
            <div className="run-detail" style={{ display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text3)", fontSize: 11 }}>
              Loading…
            </div>
          )}
        </div>

        {/* Bottom bar */}
        <div className="gallery-bottom-bar">
          <div className={cn("status-indicator", isRunning && "status-indicator--running")}>
            <span className="status-indicator-dot" />
            <span>{isRunning ? `Training · ETA ${metrics?.eta_str ?? status.eta_str ?? "…"}` : "Idle"}</span>
          </div>
          <EventLog expanded={false} />
        </div>
      </div>
    </>
  );
}
