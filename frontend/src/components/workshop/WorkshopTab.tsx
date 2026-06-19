import { useCallback, useState, useRef, useEffect } from "react";
import { usePersistentState } from "@/hooks/usePersistentState";
import { KpiStrip } from "./KpiStrip";
import { PresetManager } from "./PresetManager";
import { MetricsPanel } from "./MetricsPanel";
import { TuningPanel } from "./TuningPanel";
import { RightKpiPanel } from "./RightKpiPanel";
import { LogTerminal } from "./LogTerminal";
import { PresetStudio } from "@/components/studio/PresetStudio";
import { ContextPanel } from "./ContextPanel";
import { useStudioState } from "@/components/studio/useStudioState";
import { AutopilotPanel } from "./AutopilotPanel";
import { RunGallery } from "./RunGallery";
import { LiveVideoPanel } from "./LiveVideoPanel";
import { useLayout } from "@/hooks/useLayout";
import { useLastTrainedStack } from "@/hooks/useLastTrainedStack";
import type { MetricPayload, TrainingStatus } from "@/types";
import type { LogEntry } from "@/hooks/useMetricsSocket";

export const DEFAULT_KPI_ORDER =[
  "high_score", "all_time_best", "warmup_buffer", "episode", "eta",
  "training_time", "time_since_best", "avg_score", "perf_indicator",
  "steps_per_sec", "avg_steps", "avg_loss", "epsilon", "deaths", "curr_stage"
];
export const DEFAULT_TOP_KPIS =[
  "high_score", "all_time_best", "warmup_buffer", "episode", "eta", "training_time", "time_since_best"
];

function useAllTimeBest(metrics: MetricPayload | null) {
  const[atb, setAtb] = useState<number | null>(null);
  const fetchAtb = () => {
    const cutoff = Number(localStorage.getItem("rldeck_atb_cutoff") || "0");
    fetch("/api/runs?sort_by=max_score&sort_order=DESC&limit=100")
      .then(r => r.json())
      .then(data => {
        const valid = data.filter((r: any) => r.timestamp_end && (r.timestamp_end * 1000) >= cutoff);
        if (valid.length > 0) {
          setAtb(Math.max(...valid.map((r: any) => r.max_score || 0)));
        } else {
          setAtb(0);
        }
      }).catch(() => setAtb(0));
  };

  useEffect(() => {
    fetchAtb();
    const handler = () => { setAtb(null); fetchAtb(); };
    window.addEventListener("atb-reset", handler);
    return () => window.removeEventListener("atb-reset", handler);
  },[]);

  useEffect(() => {
    if (metrics && metrics.max_score_run > (atb || 0)) setAtb(metrics.max_score_run);
  },[metrics?.max_score_run, atb]);

  return atb;
}

export function WorkshopTab({ metrics, chartData, status, logs, runConfig, wsConnected, layout, updateLayout: update }: any) {
  const [centerMode, setCenterMode] = usePersistentState<"dashboard" | "studio" | "context">("rldeck_center_mode", "dashboard");
  const [videoMinimized, setVideoMinimized] = usePersistentState("rldeck_ws_vid_min", false);
  const [rightWidth, setRightWidth] = usePersistentState("rldeck_ws_right_w", 220);
  const[logHeight, setLogHeight] = usePersistentState("rldeck_ws_log_h", 200);
  const [tuneHeight, setTuneHeight] = usePersistentState("rldeck_ws_tune_h", 300);
  const [kpiPrefs, setKpiPrefs] = usePersistentState("rldeck_kpi_prefs", { order: DEFAULT_KPI_ORDER, top: DEFAULT_TOP_KPIS });
  const[showRightLiveStats, setShowRightLiveStats] = usePersistentState("rldeck_ws_right_live_en", true);
  const [showGalleryLiveStats, setShowGalleryLiveStats] = usePersistentState("rldeck_ws_gal_live_en", true);

  const isRunning = status.status === "running";
  const atb = useAllTimeBest(metrics);
  const studioState = useStudioState(layout.selectedPreset);
  const lastTrainedStack = useLastTrainedStack();
  const prevTrainingPreset = useRef<string | null>(null);
  useEffect(() => {
    const curPreset = status.preset_name ?? null;
    if (prevTrainingPreset.current && !isRunning) {
      lastTrainedStack.push(prevTrainingPreset.current);
      prevTrainingPreset.current = null;
    } else if (isRunning && curPreset) {
      prevTrainingPreset.current = curPreset;
    }
  }, [isRunning, status.preset_name, lastTrainedStack]);
  const activeGame = studioState.yaml ? (studioState.yaml.match(/game_name:\s*["']?(.*?)["']?(?:\s|$)/)?.[1] || "snake").toLowerCase() : "snake";

  const [trainingTime, setTrainingTime] = useState("0s");
  const[timeSinceBest, setTimeSinceBest] = useState("0s");
  const [showSparkles, setShowSparkles] = useState(false);

  const startTimeRef = useRef<number>(0);
  const bestTimeRef = useRef<number>(0);
  const bestScoreRef = useRef(-Infinity);

  useEffect(() => {
    if (isRunning && startTimeRef.current === 0) startTimeRef.current = Date.now();
    else if (!isRunning) startTimeRef.current = 0;
  }, [isRunning]);

  useEffect(() => {
    if (!metrics) return;
    const maxScore = metrics.max_score_run ?? -Infinity;
    if (maxScore > bestScoreRef.current) {
      bestScoreRef.current = maxScore;
      bestTimeRef.current = Date.now();
      setTimeSinceBest("0s");
      if (atb !== null && maxScore > atb && maxScore > 0) {
        setShowSparkles(false);
        setTimeout(() => setShowSparkles(true), 10);
        setTimeout(() => setShowSparkles(false), 5000);
      }
    }
  },[metrics?.max_score_run, atb]);

  useEffect(() => {
    const iv = setInterval(() => {
      const now = Date.now();
      if (isRunning) {
        if (bestTimeRef.current > 0) setTimeSinceBest(formatTime(Math.floor((now - bestTimeRef.current) / 1000)));
        if (startTimeRef.current > 0) setTrainingTime(formatTime(Math.floor((now - startTimeRef.current) / 1000)));
      }
    }, 1000);
    return () => clearInterval(iv);
  }, [isRunning]);

  const formatTime = (s: number) => {
    if (s < 0) return "0s";
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    if (s < 3600) return `${m}m ${s % 60}s`;
    const h = Math.floor(s / 3600);
    return `${h}h ${m % 60}m`;
  };

  const fmt = (v: any, d = 2) => (v == null || v === -Infinity ? "—" : typeof v === "number" ? v.toFixed(d) : String(v));
  const noData = !metrics;
  const isGolden = !noData && atb !== null && (metrics?.max_score_run ?? -Infinity) >= atb && (metrics?.max_score_run ?? 0) > 0;
  const minBuf = runConfig?.training?.min_buffer_for_training ?? 0;
  const curBuf = (metrics as any)?.buffer_size ?? (status as any)?.buffer_size ?? 0;
  const isWarmup = isRunning && curBuf < minBuf;

  const archId = runConfig?.agent?.network;
  const isNoisy = archId && runConfig?.networks?.[archId]?.dense_layers?.noisy_layers > 0;
  const epsStr = isNoisy ? "noisy" : fmt(metrics?.epsilon, 3);
  const tc = (metrics as any)?.termination_counts ?? {};
  const totalTerms = Object.values(tc as Record<string, number>).reduce((a, b) => a + b, 0) || 1;

  const kpiData: any = {
    high_score: { label: "High Score (Run)", value: fmt(metrics?.max_score_run, 0), accent: true },
    all_time_best: { label: "All Time Best", value: fmt(atb === 0 && !isGolden ? "—" : atb), accent: true, golden: isGolden, sparkles: showSparkles, dim: atb === null || (atb === 0 && !isGolden) },
    warmup_buffer: { label: "Warmup Buffer", value: isWarmup ? `${curBuf} / ${minBuf}` : "Ready", accent: isWarmup, dim: !isWarmup && noData },
    episode: { label: "Episode", value: isWarmup ? "Warming Up" : (metrics && metrics.episode_current > 0 ? `${metrics.episode_current} / ${metrics.episode_total}` : "—"), dim: noData && !isWarmup },
    eta: { label: "ETA", value: metrics?.eta_str ?? "—", dim: noData },
    training_time: { label: "Training Time", value: isRunning ? trainingTime : "—", dim: !isRunning },
    time_since_best: { label: "Time Since Best", value: timeSinceBest, dim: noData },
    avg_score: { label: "Avg Score", value: fmt(metrics?.avg_score_100, 2) },
    perf_indicator: { label: "Perf. Indicator", value: fmt(metrics?.sample_efficiency, 1) },
    steps_per_sec: { label: "Steps/s", value: fmt(metrics?.steps_per_sec, 0) },
    avg_steps: { label: "Avg Steps", value: fmt(metrics?.avg_steps_100, 0) },
    avg_loss: { label: "Avg Loss", value: fmt(metrics?.avg_loss_100, 4) },
    epsilon: { label: "Epsilon", value: epsStr },
    deaths: { label: "Deaths", value: `W:${((tc.wall_collision||tc.wall_hit||0)/totalTerms*100).toFixed(0)}% S:${((tc.self_collision||0)/totalTerms*100).toFixed(0)}% T:${((tc.timeout||0)/totalTerms*100).toFixed(0)}%` },
    curr_stage: { label: "Curr. Stage", value: fmt(metrics?.curriculum_stage, 0) }
  };

  const handleStart = useCallback(async () => {
    setCenterMode("dashboard");
    if (!layout.selectedPreset) return;
    try {
      // Send the live, in-memory YAML directly to the backend.
      // This launches the run with all current Quick Param / Studio edits
      // WITHOUT overwriting the original preset file on disk.
      const res = await fetch(`/api/train/start?preset_name=${encodeURIComponent(layout.selectedPreset)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config_yaml: studioState.yaml })
      });

      if (!res.ok) {
         const err = await res.json();
         throw new Error(err.detail || "Failed to start training");
      }
    } catch (e: any) {
      alert(`Start Error: ${e.message}`);
    }
  }, [layout.selectedPreset, studioState.yaml]);

    const handleStop = useCallback(async () => {
    const runId = status.active_run;
    await fetch("/api/train/stop", { method: "POST" });
    const settings = await fetch("/api/settings").then(r => r.json()).catch(() => ({}));
    if (settings.delete_on_interrupt !== false && runId) {
      setTimeout(async () => {
        await fetch(`/api/runs/${runId}?delete_from_disk=true`, { method: "DELETE" });
        window.dispatchEvent(new Event("runs-changed"));
      }, 2000);
    }
  }, [status.active_run]);
  const handleFinish = useCallback(async () => {
    await fetch("/api/train/finish", { method: "POST" });
    window.dispatchEvent(new CustomEvent("app-event", { detail: "Graceful stop requested (Finish on episode end)" }));
  },[]);

  const metricsRef = useRef(metrics);
  useEffect(() => { metricsRef.current = metrics; }, [metrics]);

  const onSelectPreset = useCallback((p: string) => update({ selectedPreset: p }), [update]);
  const onLoadPreset = useCallback((p: string) => update({ selectedPreset: p }), [update]);
  const onPresetWidthChange = useCallback((w: number) => update({ presetWidth: w }), [update]);
  const onQuickParamGroupsChange = useCallback((groups: any[]) => update({ quickParamGroups: groups }), [update]);
  const onToggleCollapse = useCallback(() => update({ logCollapsed: !layout.logCollapsed }),[update, layout.logCollapsed]);
  const onToggleMinimizeVideo = useCallback(() => setVideoMinimized(v => !v),[setVideoMinimized]);
  const onVisibleColsChange = useCallback((cols: string[]) => update({ visibleCols: cols }), [update]);
  const onSelectRun = useCallback((id: string) => update({ selectedRunId: id }), [update]);
  const onCollapseAutopilot = useCallback(() => update({ autopilotWidth: 36 }),[update]);
  const onExpandAutopilot = useCallback(() => update({ autopilotWidth: 300 }),[update]);

  const handleLogResize = (e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = logHeight;
    const onMove = (m: MouseEvent) => setLogHeight(Math.max(28, startH - (m.clientY - startY)));
    const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  const handleTuneResize = (e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = tuneHeight;
    const onMove = (m: MouseEvent) => setTuneHeight(Math.max(80, startH + (m.clientY - startY)));
    const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  return (
    <div className="workshop">
      <KpiStrip kpiData={kpiData} kpiPrefs={kpiPrefs} setKpiPrefs={setKpiPrefs} />
      <div className="workshop-body">
        <div className="workshop-content">
          <div className="workshop-middle">

            <PresetManager
              selectedPreset={layout.selectedPreset}
              onSelectPreset={onSelectPreset}
              onLoadPreset={onLoadPreset}
              onStartRun={handleStart}
              onStopRun={handleStop}
              onFinishRun={handleFinish}
              isRunning={isRunning}
              width={layout.presetWidth}
              onWidthChange={onPresetWidthChange}
              quickParamGroups={layout.quickParamGroups}
              onQuickParamGroupsChange={onQuickParamGroupsChange}
              qpHeight={layout.qpHeight}
              onQpHeightChange={(h: number) => update({ qpHeight: h })}
              studioState={studioState}
              activeGame={activeGame}
              trainingPreset={status.preset_name ?? null}
            />

            <div className="center-column">
              {/* Mode Toggle */}
              <div className="center-column-header">
                <button
                  className={`mode-toggle-btn ${centerMode === "dashboard" ? "mode-toggle-btn--active" : ""}`}
                  onClick={() => setCenterMode("dashboard")}
                >📊 Live Dashboard</button>
                <button
                  className={`mode-toggle-btn ${centerMode === "studio" ? "mode-toggle-btn--active" : ""}`}
                  onClick={() => setCenterMode("studio")}
                  disabled={!layout.selectedPreset}
                  title={!layout.selectedPreset ? "Select a preset first" : "Open Preset Studio"}
                >🛠️ Preset Studio</button>
                <button
                  className={`mode-toggle-btn ${centerMode === "context" ? "mode-toggle-btn--active" : ""}`}
                  onClick={() => setCenterMode("context")}
                  title="Context Management"
                >🧠 Context Management</button>
              </div>

              {centerMode === "studio" ? (
                <PresetStudio
                  selectedPreset={layout.selectedPreset}
                  studioState={studioState}
              activeGame={activeGame}
                  isRunning={isRunning}
                  onStartRun={(overrides) => { handleStart(overrides); setCenterMode("dashboard"); }}
                  onStopRun={handleStop}
                />
              ) : centerMode === "context" ? (
                <ContextPanel />
              ) : (
                <>
                <MetricsPanel
                  metrics={metrics}
                  chartData={chartData}
                  isRunning={isRunning}
                  selectedRunId={layout.selectedRunId}
                />

              <div className="drag-handle" onMouseDown={handleLogResize}>
                <div className="drag-handle-bar" />
              </div>

              <div style={{ height: layout.logCollapsed ? "auto" : logHeight, flexShrink: 0, display: "flex", flexDirection: "column", overflow: "hidden", minHeight: 0 }}>
                <LogTerminal
                  wsConnected={wsConnected}
                  collapsed={layout.logCollapsed}
                  onToggleCollapse={onToggleCollapse}
                  externalLogs={logs}
                  isRunning={isRunning}
                  runConfig={runConfig}
                />
              </div>
              </>
              )}

            </div>

            <div className="resize-handle-v" onMouseDown={(e) => {
              e.preventDefault();
              const startX = e.clientX;
              const startW = rightWidth;
              const onMove = (m: MouseEvent) => setRightWidth(Math.max(180, Math.min(800, startW - (m.clientX - startX))));
              const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); document.body.style.cursor = ""; };
              document.body.style.cursor = "ew-resize";
              window.addEventListener("mousemove", onMove);
              window.addEventListener("mouseup", onUp);
            }} />

            <div className="right-column" style={{ width: rightWidth }}>
              <div style={{ height: tuneHeight, flexShrink: 0, display: "flex", flexDirection: "column" }}>
                <TuningPanel metrics={metrics} runConfig={runConfig} isRunning={isRunning} pinnedPaths={layout.tuningPinnedPaths} onPinnedPathsChange={(p: string[]) => update({ tuningPinnedPaths: p })}
                  activeGame={activeGame} />
              </div>
              <div className="drag-handle" onMouseDown={handleTuneResize}>
                <div className="drag-handle-bar" />
              </div>
              <RightKpiPanel kpiData={kpiData} kpiPrefs={kpiPrefs} setKpiPrefs={setKpiPrefs} showLiveStats={showRightLiveStats} setShowLiveStats={setShowRightLiveStats} />
              <LiveVideoPanel isRunning={isRunning} minimized={videoMinimized} onToggleMinimize={onToggleMinimizeVideo} selectedRunId={layout.selectedRunId} />
            </div>

          </div>

          <div className="drag-handle" onMouseDown={(e) => {
            const startY = e.clientY;
            const startH = layout.galleryHeight;
            const onMove = (m: MouseEvent) => update({ galleryHeight: Math.max(100, startH + (startY - m.clientY)) });
            const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
            window.addEventListener("mousemove", onMove);
            window.addEventListener("mouseup", onUp);
          }}>
            <div className="drag-handle-bar" />
          </div>

          <div className="run-gallery-wrapper" style={{ height: layout.galleryHeight }}>
            <RunGallery
              isRunning={isRunning}
              status={status}
              metrics={metrics}
              runConfig={runConfig}
              chartData={chartData}
              visibleCols={layout.visibleCols}
              onVisibleColsChange={onVisibleColsChange}
              onSelectRun={onSelectRun}
              selectedRunId={layout.selectedRunId}
              kpiData={kpiData}
              kpiPrefs={kpiPrefs}
              showLiveStats={showGalleryLiveStats}
              setShowLiveStats={setShowGalleryLiveStats}
              onLoadPreset={onLoadPreset}
            />
          </div>
        </div>

        <div className="autopilot-drag-handle" onMouseDown={(e) => {
          const startX = e.clientX;
          const startW = layout.autopilotWidth;
          const onMove = (m: MouseEvent) => update({ autopilotWidth: Math.max(36, startW + (startX - m.clientX)) });
          const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
          window.addEventListener("mousemove", onMove);
          window.addEventListener("mouseup", onUp);
        }}>
          <div className="autopilot-drag-bar" />
        </div>

        <AutopilotPanel isRunning={isRunning} width={layout.autopilotWidth} onCollapse={onCollapseAutopilot} onExpand={onExpandAutopilot} />
      </div>
    </div>
  );
}
