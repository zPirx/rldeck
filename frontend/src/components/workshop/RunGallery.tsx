// frontend/src/components/workshop/RunGallery.tsx
import { usePersistentState } from "@/hooks/usePersistentState";
import React, { useState, useEffect, useCallback, useRef } from "react";
import { LineChart, Line, ResponsiveContainer } from "recharts";
import { Trash2, Play, GitFork, FolderOpen, RefreshCw, ChevronUp, ChevronDown, Copy, Check, Radio } from "lucide-react";
import { cn } from "@/lib/utils";
import { Tooltip } from "../Tooltip";
import { ConfirmDialog } from "../ConfirmDialog";
import type { MetricPayload, TrainingStatus } from "@/hooks/useMetricsSocket";

interface Run {
  validity?: string;
  display_preset_name?: string;
  tags?: string[];
  run_id: string; preset_name: string; algorithm: string; grid_size: string;
  max_score: number; avg_score_final: number; episode_count: number;
  duration_str: string; date_completed: string; termination_code: string;
  output_path: string; parent_run_id?: string; sparkline?: number[];
  total_env_steps?: number; summary?: any;
}
interface RunDetail extends Run { checkpoints?: string[]; sparkline: number[]; }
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

const OPTIONAL_COLS =[
  { key: "algo",  label: "Algorithm" },
  { key: "grid",  label: "Grid" },
  { key: "avg",   label: "Avg" },
  { key: "eps",   label: "Episodes" },
  { key: "dur",   label: "Duration" },
  { key: "spark", label: "Curve" },
] as const;
type OptCol = typeof OPTIONAL_COLS[number]["key"];

const EVENT_LOG: string[] =[];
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

function EventLogPanel({ isRunning, status, metrics, height, toggleHeight, onResizeMouseDown }: any) {
  const[events, setEvents] = useState<string[]>([...EVENT_LOG]);
  const[copied, setCopied] = useState(false);

  useEffect(() => {
    const id = setInterval(() => setEvents([...EVENT_LOG]), 1000);
    const handler = (e: any) => { pushEvent(e.detail); setEvents([...EVENT_LOG]); };
    window.addEventListener("app-event", handler);
    return () => { clearInterval(id); window.removeEventListener("app-event", handler); };
  }, []);

  const last = events[events.length - 1] ?? "No events yet";
  const expanded = height > 50;

  return (
    <>
      <div className="drag-handle" onMouseDown={onResizeMouseDown} style={{ cursor: "ns-resize" }}>
        <div className="drag-handle-bar" />
      </div>
      <div style={{ height, flexShrink: 0, display: "flex", flexDirection: "column", background: "var(--surface)", minHeight: 0 }}>
        <div className="gallery-bottom-bar" style={{ borderTop: "none" }}>
          <div className={cn("status-indicator", isRunning && "status-indicator--running")}>
            <span className="status-indicator-dot" />
            <span>{isRunning ? `Training · ETA ${metrics?.eta_str ?? status.eta_str ?? "…"}` : "Idle"}</span>
          </div>

          <div className="event-log-bar" style={{ cursor: "pointer" }} onClick={toggleHeight}>
            <span className="event-log-label">Events</span>
            <span className="event-log-last">{last}</span>
            <button className="icon-btn" style={{ width: 20, height: 20, flexShrink: 0, marginRight: 4 }} onClick={(e) => { e.stopPropagation(); toggleHeight(); }}>
              {expanded ? <ChevronDown size={11} /> : <ChevronUp size={11} />}
            </button>
            <button className="icon-btn" style={{ width: 20, height: 20, flexShrink: 0, marginRight: 8 }} onClick={(e) => { e.stopPropagation(); navigator.clipboard.writeText(events.join("\n")); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>
              {copied ? <Check size={9} /> : <Copy size={9} />}
            </button>
          </div>
        </div>

        {expanded && (
          <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column-reverse", gap: 3, padding: "8px 16px", background: "var(--surface2)", borderTop: "1px solid var(--border)" }}>
            {[...events].reverse().map((e, i) => <div key={i} style={{ fontSize: 9, color: "var(--text2)", fontFamily: "var(--font-mono)" }}>{e}</div>)}
          </div>
        )}
      </div>
    </>
  );
}

function OngoingRow({
  status, metrics, runConfig, chartData, visibleCols, isSelected, onClick,
}: any) {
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
      title="Active training run"
    >
      <td className="rt-td rt-td--cb"><Radio size={10} style={{ color: "var(--accent)", animation: "pulse 1.5s infinite" }} /></td>
      <td className="rt-td rt-td--id" style={{ color: "var(--accent)", fontWeight: 600 }}>{runId.slice(-8)}</td>
      <td className="rt-td rt-td--preset" title={preset}>{preset}</td>
      {show("algo")  && <td className="rt-td rt-td--algo">{algo}</td>}
      {show("grid")  && <td className="rt-td rt-td--grid">{grid}</td>}
      {show("spark") && <td className="rt-td rt-td--spark"><Sparkline data={chartData.map((d: any) => d.score)} /></td>}
      <td className="rt-td rt-td--score" style={{ color: "var(--accent)" }}>{maxScore > 0 ? maxScore.toFixed(0) : "—"}</td>
      {show("avg")   && <td className="rt-td rt-td--avg">{avgScore > 0 ? avgScore.toFixed(1) : "—"}</td>}
      {show("eps")   && <td className="rt-td rt-td--eps">{ep !== undefined && epTotal !== undefined ? `${ep}/${epTotal}` : "—"}</td>}
      {show("dur")   && <td className="rt-td rt-td--dur">—</td>}
      <td className="rt-td rt-td--date" style={{ color: "var(--accent)" }}>ETA {eta}</td>
      <td className="rt-td rt-td--st"><span className="term-badge term-badge--ongoing">Ongoing</span></td>
    </tr>
  );
}

function LiveRunDetailPanel({ metrics, status, kpiData, kpiPrefs, onClose, showLiveStats, setShowLiveStats }: any) {
  if (!kpiData || !kpiPrefs) return null;
  return (
    <div className="run-detail">
      <div className="run-detail-header">
        <div style={{ minWidth: 0, flex: 1 }}>
          <div className="detail-run-id" style={{ color: "var(--accent)", display: "flex", alignItems: "center", gap: 6 }}>
            <Radio size={11} style={{ animation: "pulse 1.5s infinite", flexShrink: 0 }} />
            {status.active_run ?? "LIVE ONGOING RUN"}
          </div>
          <div className="detail-meta">
            <span className="tag" style={{ color: "var(--accent)", borderColor: "rgba(0,229,160,0.3)" }}>LIVE</span>
            <span className="tag">{status.preset_name ?? "—"}</span>
          </div>
        </div>
        <div className="detail-actions-top">
          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 9, color: "var(--text3)", cursor: "pointer", marginRight: 8 }}>
            Show Live Stats
            <button className={cn("toggle-switch", showLiveStats && "toggle-switch--on")} onClick={() => setShowLiveStats(!showLiveStats)}>
              <span className="toggle-knob" />
            </button>
          </label>
          <button
            className="action-btn action-btn--ghost"
            style={{ padding: "3px 8px", marginRight: 4 }}
            onClick={() => {
              // The status object contains active_run (e.g., s_rainbow_10x10_7213)
              // We construct the likely path. If it fails, the backend safely ignores it.
              const path = status.active_run ? `output/snake/single_agent/${status.active_run}` : "output";
              fetch("/api/runs/open-folder", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ path })
              });
            }}
            title="Open output folder"
          >
            <FolderOpen size={10} /> Folder
          </button>
          <button className="icon-btn" onClick={onClose} title="Close detail">✕</button>
        </div>
      </div>

      {showLiveStats ? (
        <div className="detail-stats-dense">
          {kpiPrefs.order.map((id: string) => {
             const data = kpiData[id];
             if (!data) return null;
             return (
               <div key={id} className="ds-item">
                 <span className="ds-label">{data.label}</span>
                 <span className={cn("ds-val", data.accent && "accent")}>{data.value}</span>
               </div>
             );
          })}
        </div>
      ) : (
        <div style={{ padding: 30, textAlign: "center", color: "var(--text3)", fontSize: 10 }}>
          Live stats rendering paused to save compute.
        </div>
      )}
    </div>
  );
}

function RunDetailPanel({ run, onClose, onRefresh, onLoadPreset }: any) {
  const[deleting, setDeleting] = useState(false);
  const [cfg, setCfg] = useState<any>(null);  // 146: resolved_config for identity tags
  useEffect(() => {
    let alive = true;
    fetch(`/api/runs/${run.run_id}`).then(r => r.json()).then(d => { if (alive) setCfg(d.resolved_config || null); }).catch(() => {});
    return () => { alive = false; };
  }, [run.run_id]);

  
  const handleLaunch = async (mode: "resume" | "finetune") => {
    try {
      const res = await fetch(`/api/runs/${run.run_id}/finetune`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ new_run_name: run.preset_name || "finetuned", mode })
      });
      const data = await res.json();
      if (data.status === "ready") {
         const launchRes = await fetch(`/api/runs/${run.run_id}/launch?checkpoint_path=${encodeURIComponent(data.checkpoint_path || "")}`, {
           method: "POST", headers: { "Content-Type": "application/json" },
           body: JSON.stringify({ config_yaml: data.config_yaml })
         });
         if (launchRes.ok) {
            window.dispatchEvent(new CustomEvent("app-event", { detail: `Started ${mode} from ${run.run_id.slice(-6)}` }));
            onClose();
         } else {
            alert("Failed to launch run");
         }
      }
    } catch (e) { console.error("Launch failed", e); }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Delete run ${run.run_id.slice(-8)}?`)) return;
    setDeleting(true);
    await fetch(`/api/runs/${run.run_id}?delete_from_disk=true`, { method: "DELETE" });
    setDeleting(false); onClose(); onRefresh();
  };

  const results = run.summary?.results_summary ?? {};
  const tc = { ...(run.termination_counts ?? results.termination_counts ?? {}) };
  // Ensure timeout is always present
  if (tc.timeout === undefined) tc.timeout = 0;

  const total = Object.values(tc as Record<string, number>).reduce((a: number, b: number) => a + b, 0) || 1;

  const lastInterval = run.summary?.interval_summaries?.slice(-1)[0] || {};
  const finalEpsilon = lastInterval.epsilon;
  const finalLoss = lastInterval.avg_loss ?? lastInterval.loss;
  const avgSteps = lastInterval.avg_steps_100 ?? lastInterval.avg_steps;
  const sps = lastInterval.steps_per_sec ?? lastInterval.sps;
  const sampleEfficiency = lastInterval.sample_efficiency;
  const currStage = lastInterval.curriculum_stage;

  const archId = run.resolved_config?.agent?.network;
  const isNoisy = archId && run.resolved_config?.networks?.[archId]?.dense_layers?.noisy_layers > 0;

  const epsStr = isNoisy ? "noisy" : (finalEpsilon != null ? Number(finalEpsilon).toFixed(3) : "—");

  const wPct = ((tc.wall_collision || tc.wall_hit || 0) / total * 100).toFixed(0);
  const sPct = ((tc.self_collision || 0) / total * 100).toFixed(0);
  const tPct = ((tc.timeout || 0) / total * 100).toFixed(0);
  const deathsStr = `W:${wPct}% S:${sPct}% T:${tPct}%`;

  const envSteps = results.total_env_steps ?? run.total_env_steps ?? 0;
  const durationSecs = run.duration_seconds;
  const calc_sps = durationSecs > 0 ? (envSteps / durationSecs) : 0;
  const display_sps = sps ?? (calc_sps > 0 ? calc_sps : null);

  const formatNum = (v: any, d: number) => v != null && !isNaN(Number(v)) ? Number(v).toFixed(d) : "—";

  return (
    <div className="run-detail">
      <div className="run-detail-header">
        <div style={{ minWidth: 0, flex: 1 }}>
          <div className="detail-run-id" title={run.run_id}>{run.run_id}</div>
          <div className="detail-meta">
            <span className="tag">{run.algorithm}</span>
            <span className="tag">{run.grid_size}</span>
            {cfg?.agent?.network && <span className="tag" title={`Network: ${cfg.agent.network}`}>{cfg.agent.network}</span>}
            {cfg?.agent?.perception?.[0]?.type && <span className="tag" title={`Perception: ${cfg.agent.perception[0].type}`}>{cfg.agent.perception[0].type}</span>}
            {cfg?.game_setup?.ruleset_settings?.ruleset_id && <span className="tag" title={`Ruleset: ${cfg.game_setup.ruleset_settings.ruleset_id}`}>{cfg.game_setup.ruleset_settings.ruleset_id}</span>}
            {cfg?.training?.replay_buffer?.type && <span className="tag" title={`Replay buffer: ${cfg.training.replay_buffer.type}`}>{cfg.training.replay_buffer.type}</span>}
            {cfg?.metadata?.random_seed != null && <span className="tag" title={`Random seed: ${cfg.metadata.random_seed}`}>seed {cfg.metadata.random_seed}</span>}
            {cfg?.training?.curriculum?.enabled && <span className="tag" title="Curriculum learning enabled">curr</span>}
            {cfg?.training?.parallelism?.enabled && <span className="tag" title={`Vectorized: ${cfg.training.parallelism.num_envs} parallel envs`}>vec ×{cfg.training.parallelism.num_envs}</span>}
            {run.parent_run_id && <span className="tag" title={`${cfg?.metadata?.continuation_mode === "resume" ? "Resumed from" : "Finetuned from"} ${run.parent_run_id}`}>{cfg?.metadata?.continuation_mode === "resume" ? "resume" : "finetune"}</span>}
            {(run as any).tags?.map((t: string) => <span className="tag" key={t} style={{ color: "var(--accent)", borderColor: "rgba(0,229,160,0.3)" }}>{t}</span>)}
          </div>
        </div>
        <button className="icon-btn" onClick={onClose} title="Close detail">✕</button>
      </div>

      <div className="detail-actions-top" style={{ display: "flex", flexWrap: "wrap", gap: 4, marginTop: 6 }}>
          <Tooltip text="Continue exactly where this run left off (appends to same charts)"><button className="action-btn action-btn--primary" style={{ padding: "3px 8px" }} onClick={() => handleLaunch("resume")}><Play size={10} /> Resume</button></Tooltip>
          <Tooltip text="Start a new run using this run's trained weights"><button className="action-btn action-btn--secondary" style={{ padding: "3px 8px" }} onClick={() => handleLaunch("finetune")}><GitFork size={10} /> Fine-tune</button></Tooltip>
          {run.preset_name && onLoadPreset && (
            <button className="action-btn action-btn--ghost" style={{ padding: "3px 8px" }} onClick={() => onLoadPreset(run.preset_name)}>Load Preset</button>
          )}
          <button className="action-btn action-btn--ghost" style={{ padding: "3px 8px" }} onClick={() => fetch("/api/runs/open-folder", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: run.output_path }) })}>
            <FolderOpen size={10} /> Folder
          </button>
          <button className={cn("action-btn action-btn--danger", deleting && "action-btn--loading")} style={{ padding: "3px 8px" }} onClick={handleDelete} disabled={deleting}>
            <Trash2 size={10} /> {deleting ? "Deleting…" : "Delete"}
          </button>
        </div>

      <div className="detail-stats-dense">
        <div className="ds-item"><span className="ds-label">Max Score</span><span className="ds-val accent">{run.max_score?.toFixed(0) ?? "—"}</span></div>
        <div className="ds-item"><span className="ds-label">Avg Score</span><span className="ds-val">{run.avg_score_final?.toFixed(2) ?? "—"}</span></div>
        <div className="ds-item"><span className="ds-label">Episodes</span><span className="ds-val">{run.episode_count ?? results.total_episodes_completed ?? "—"}</span></div>
        <div className="ds-item"><span className="ds-label">Duration</span><span className="ds-val">{run.duration_str}</span></div>
        <div className="ds-item"><span className="ds-label">Env Steps</span><span className="ds-val">{envSteps.toLocaleString()}</span></div>
        <div className="ds-item"><span className="ds-label">Date</span><span className="ds-val">{run.date_completed ?? "—"}</span></div>

        <div className="ds-item"><span className="ds-label">Steps/s</span><span className="ds-val">{formatNum(display_sps, 0)}</span></div>
        <div className="ds-item"><span className="ds-label">Avg Steps</span><span className="ds-val">{formatNum(avgSteps, 0)}</span></div>
        <div className="ds-item"><span className="ds-label">Final Loss</span><span className="ds-val">{formatNum(finalLoss, 4)}</span></div>
        <div className="ds-item"><span className="ds-label">Epsilon</span><span className="ds-val">{epsStr}</span></div>
        <div className="ds-item"><span className="ds-label">Deaths</span><span className="ds-val">{deathsStr}</span></div>
        <div className="ds-item"><span className="ds-label">Perf. Ind.</span><span className="ds-val">{formatNum(sampleEfficiency, 1)}</span></div>
        <div className="ds-item"><span className="ds-label">Curr. Stage</span><span className="ds-val">{formatNum(currStage, 0)}</span></div>
      </div>

      <div className="detail-section" style={{ marginTop: 4 }}>
        <span className="detail-section-label">Termination Breakdown</span>
        <div className="term-breakdown">
          {Object.entries(tc).map(([k, v]) => (
            <span key={k} className="term-chip">{k.replace(/_/g, " ")}: {((v as number) / total * 100).toFixed(0)}%</span>
          ))}
        </div>
      </div>

      {run.sparkline?.length > 0 && (
        <div className="detail-section" style={{ marginTop: 8 }}>
          <span className="detail-section-label">Score curve</span>
          <div style={{ height: 50 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={run.sparkline.map((v: any, i: number) => ({ i, v }))}>
                <Line type="monotone" dataKey="v" stroke="#00e5a0" strokeWidth={1.2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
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

function RunGalleryBase(props: any) {
  const { isRunning, status, metrics, runConfig, chartData, visibleCols, onVisibleColsChange, onLoadPreset, onSelectRun, selectedRunId, kpiData, kpiPrefs, showLiveStats, setShowLiveStats } = props;
  const [runs, setRuns] = useState<Run[]>([]);
  const[loading, setLoading] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [detailRunId, setDetailRunId] = useState<string | null>(null);
  const [detailMode, setDetailMode] = useState<"live" | "run" | null>(null);
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const[search, setSearch] = usePersistentState("rldeck_gal_search", "");
  const[algoFilter, setAlgoFilter] = usePersistentState("rldeck_gal_algo", "");
  const[presetFilter, setPresetFilter] = usePersistentState("rldeck_gal_preset", "");
  const[minScore, setMinScore] = usePersistentState("rldeck_gal_min", "");
  const [maxScore, setMaxScore] = usePersistentState("rldeck_gal_max", "");
  const [noScoreOnly, setNoScoreOnly] = usePersistentState("rldeck_gal_noscore", false);
  const[sortBy, setSortBy] = usePersistentState<SortKey>("rldeck_gal_sort", "timestamp_end");
  const [sortOrder, setSortOrder] = usePersistentState<"ASC" | "DESC">("rldeck_gal_order", "DESC");
  const [listWidth, setListWidth] = useState<number | null>(null);
  const [confirmState, setConfirmState] = useState<{ message: string; detail?: string; onConfirm: () => void } | null>(null);

  const galleryBodyRef   = useRef<HTMLDivElement>(null);
  const dividerDragging  = useRef(false);
  const dividerStartX    = useRef(0);
  const dividerStartW    = useRef(0);
  const lastCheckedRef   = useRef<string | null>(null);
  const autoSelectedRef  = useRef(false);
  const prevIsRunning    = useRef(false);
  const [lastActiveRun, setLastActiveRun] = useState<string | null>(null);

  // Resize State for Event Log
  const [logHeight, setLogHeight] = usePersistentState("rldeck_gal_log_h", 36);
  const logDragging = useRef(false);
  const logStartY = useRef(0);
  const logStartH = useRef(36);

  const visSet = new Set(visibleCols);
  const show   = (col: OptCol) => visSet.has(col);
  const toggleCol = (col: OptCol) =>
    onVisibleColsChange(show(col) ? visibleCols.filter((c: string) => c !== col) :[...visibleCols, col]);

  const openDetail = useCallback(async (runId: string) => {
    setDetailRunId(runId);
    onSelectRun?.(runId);
    if (runId === "__ongoing__") {
      setDetailMode("live");
      setDetail(null);
      return;
    }
    setDetailMode("run");
    setDetail(null);
    const data = await fetch(`/api/runs/${runId}`).then(r => r.json()).catch(() => null);
    if (data && !data.detail) setDetail(data);
  },[onSelectRun]);

  const closeDetail = () => {
    setDetailMode(null);
    setDetailRunId(null);
    setDetail(null);
    setListWidth(null);
    onSelectRun?.(null);
  };

  const toggleCheck = useCallback((runId: string, shift: boolean, allRuns: Run[]) => {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (shift && lastCheckedRef.current) {
        const ids = allRuns.map(r => r.run_id);
        const a = ids.indexOf(lastCheckedRef.current);
        const b = ids.indexOf(runId);
        const [start, end] = a < b ?[a, b] : [b, a];
        ids.slice(start, end + 1).forEach(id => next.add(id));
      } else {
        next.has(runId) ? next.delete(runId) : next.add(runId);
      }
      lastCheckedRef.current = runId;
      return next;
    });
  },[]);

  const fetchRuns = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search) params.set("q", search);
      if (algoFilter) params.set("algorithm", algoFilter);
      if (presetFilter) params.set("preset", presetFilter);
      if (minScore) params.set("min_score", minScore);
      if (maxScore) params.set("max_score", maxScore);
      params.set("sort_by",["algorithm","grid_size","termination_code"].includes(sortBy) ? "timestamp_end" : sortBy);
      params.set("sort_order", sortOrder);
      const data = await fetch(`/api/runs?${params}`).then(r => r.json()).catch(() => []);
      let list: Run[] = Array.isArray(data) ? data :[];
      if (noScoreOnly) list = list.filter(r => !r.max_score || r.max_score <= 0);
      if (sortBy === "algorithm")        list.sort((a, b) => sortOrder === "DESC" ? (b.algorithm ?? "").localeCompare(a.algorithm ?? "") : (a.algorithm ?? "").localeCompare(b.algorithm ?? ""));
      if (sortBy === "grid_size")        list.sort((a, b) => sortOrder === "DESC" ? (b.grid_size ?? "").localeCompare(a.grid_size ?? "") : (a.grid_size ?? "").localeCompare(b.grid_size ?? ""));
      if (sortBy === "termination_code") list.sort((a, b) => sortOrder === "DESC" ? (TERM_LABELS[b.termination_code] ?? "").localeCompare(TERM_LABELS[a.termination_code] ?? "") : (TERM_LABELS[a.termination_code] ?? "").localeCompare(TERM_LABELS[b.termination_code] ?? ""));
      setRuns(list);
    } finally { setLoading(false); }
  },[search, algoFilter, presetFilter, minScore, maxScore, noScoreOnly, sortBy, sortOrder]);

  useEffect(() => {
    if (autoSelectedRef.current || runs.length === 0) return;
    const first = runs.find(r => r.date_completed);
    if (first) { autoSelectedRef.current = true; openDetail(first.run_id); }
  },[runs, openDetail]);

  useEffect(() => { fetchRuns(); },[fetchRuns]);
  useEffect(() => {
    window.addEventListener("runs-changed", fetchRuns);
    return () => window.removeEventListener("runs-changed", fetchRuns);
  }, [fetchRuns]);

  useEffect(() => {
    if (isRunning && status.active_run) setLastActiveRun(status.active_run);
  }, [isRunning, status.active_run]);

  useEffect(() => {
    if (isRunning && !prevIsRunning.current) {
        openDetail("__ongoing__");
    }
  }, [isRunning, openDetail]);

  useEffect(() => {
    if (prevIsRunning.current && !isRunning) {
      const t = setTimeout(() => {
        fetchRuns();
        pushEvent("Run finished — gallery refreshed");
        if (detailMode === "live" && lastActiveRun) {
            openDetail(lastActiveRun);
        } else if (detailMode === "live") {
            closeDetail();
        }
      }, 1500);
      return () => clearTimeout(t);
    }
    prevIsRunning.current = isRunning;
  },[isRunning, fetchRuns, detailMode, lastActiveRun, openDetail]);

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
  },[]);

  const handleGalLogResize = (e: React.MouseEvent) => {
    e.preventDefault();
    logDragging.current = true;
    logStartY.current = e.clientY;
    logStartH.current = logHeight;
    const onMove = (m: MouseEvent) => setLogHeight(Math.max(36, Math.min(600, logStartH.current - (m.clientY - logStartY.current))));
    const onUp = () => { logDragging.current = false; window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); document.body.style.cursor = ""; };
    document.body.style.cursor = "ns-resize";
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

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

  const allAlgos   =[...new Set(runs.map(r => r.algorithm).filter(Boolean))];
  const allPresets =[...new Set(runs.map(r => r.preset_name).filter(Boolean))];

  const ongoingRunId  = isRunning ? status.active_run : null;
  const showOngoingRow = isRunning;
  const hasDetail = detailMode !== null;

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
            onClick={() => setNoScoreOnly(n => !n)} title="Show only runs with score = 0">Score=0</button>
          <button className="icon-btn" style={{ flexShrink: 0 }} onClick={fetchRuns}>
            <RefreshCw size={11} className={loading ? "spin" : ""} />
          </button>
        </div>

        <div className="col-toggles">
          <span style={{ fontSize: 9, color: "var(--text3)", marginRight: 4, flexShrink: 0 }}>Cols:</span>
          {OPTIONAL_COLS.map(c => (
            <button key={c.key} className={cn("col-toggle", show(c.key) && "col-toggle--on")} onClick={() => toggleCol(c.key)}>
              {c.label}
            </button>
          ))}
          <span style={{ fontSize: 9, color: "var(--text3)", marginLeft: 8, flexShrink: 0 }}>Shift+click = range select</span>
        </div>

        <div className="gallery-body" ref={galleryBodyRef} style={{ flex: 1, overflow: "hidden" }}>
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
                {showOngoingRow && (
                  <OngoingRow
                    status={status}
                    metrics={metrics}
                    runConfig={runConfig}
                    chartData={chartData}
                    visibleCols={visibleCols}
                    isSelected={detailRunId === "__ongoing__"}
                    onClick={() => openDetail("__ongoing__")}
                  />
                )}

                {runs.length === 0 && !loading && !showOngoingRow && (
                  <tr><td colSpan={20} className="rt-empty">No runs. Run <code>curl localhost:8000/api/runs/sync</code></td></tr>
                )}

                {runs.map(run => {
                  const isChecked = selectedIds.has(run.run_id);
                  const isDetail  = detailRunId === run.run_id;
                  const isJustFinished = !isRunning && ongoingRunId === run.run_id;
                  const termKey   = termClass(run.termination_code ?? "");
                  return (
                    <tr key={run.run_id}
                      className={cn("rt-tr",
                        isChecked      && "rt-tr--checked",
                        isDetail       && "rt-tr--selected",
                        isJustFinished && "rt-tr--just-finished"
                      )}
                      onClick={() => { openDetail(run.run_id); (window as any).selectedRunId = run.run_id; window.dispatchEvent(new CustomEvent("run-selected", {detail: run.run_id})); }}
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

          {detailMode === "live" && (
            <LiveRunDetailPanel
              metrics={metrics} status={status}
              kpiData={kpiData} kpiPrefs={kpiPrefs}
              showLiveStats={showLiveStats} setShowLiveStats={setShowLiveStats}
              onClose={closeDetail}
            />
          )}
          {detailMode === "run" && detail && (
            <RunDetailPanel
              run={detail} onClose={closeDetail} onRefresh={fetchRuns} onLoadPreset={onLoadPreset}
            />
          )}
        </div>

        <EventLogPanel
          isRunning={isRunning} status={status} metrics={metrics}
          height={logHeight} toggleHeight={() => setLogHeight(h => h > 50 ? 36 : 200)}
          onResizeMouseDown={handleGalLogResize}
        />
      </div>
    </>
  );
}

export const RunGallery = React.memo(RunGalleryBase);
