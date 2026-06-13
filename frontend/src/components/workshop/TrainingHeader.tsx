// frontend/src/components/workshop/TrainingHeader.tsx
import { useEffect, useState } from "react";
import { Play, Square, Loader2, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import type { TrainingStatus } from "@/types";

interface Props {
  status: TrainingStatus;
  wsConnected: boolean;
  selectedPreset: string | null;
  onSelectPreset: (p: string) => void;
  onStart: () => Promise<void>;
  onStop: () => Promise<void>;
}

interface Preset {
  name: string;
  filepath?: string;
  game?: string;
}

export function TrainingHeader({
  status, wsConnected, selectedPreset, onSelectPreset, onStart, onStop
}: Props) {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [loading, setLoading] = useState(false);
  const [starting, setStarting] = useState(false);
  const [stopping, setStopping] = useState(false);

  const isRunning = status.status === "running";

  useEffect(() => {
    fetch("/api/train/presets")
      .then(r => r.json())
      .then(data => {
        setPresets(Array.isArray(data) ? data : []);
        if (!selectedPreset && data.length > 0) onSelectPreset(data[0].name);
      })
      .catch(() => {});
  }, []);

  const handleStart = async () => {
    setStarting(true);
    try { await onStart(); } finally { setStarting(false); }
  };

  const handleStop = async () => {
    setStopping(true);
    try { await onStop(); } finally { setTimeout(() => setStopping(false), 3000); }
  };

  const handleSync = async () => {
    setLoading(true);
    await fetch("/api/runs/sync").catch(() => {});
    const data = await fetch("/api/train/presets").then(r => r.json()).catch(() => []);
    setPresets(Array.isArray(data) ? data : []);
    setLoading(false);
  };

  const epCurrent = (status as any).episode_current;
  const epTotal = (status as any).episode_total;
  const progress = epCurrent && epTotal ? (epCurrent / epTotal) * 100 : 0;

  return (
    <header className="training-header">
      <div className="header-left">
        <div className={cn("run-status-badge", `run-status-badge--${status.status}`)}>
          <span className="status-dot" />
          <span className="status-text">
            {stopping ? "STOPPING" : isRunning
              ? `EP ${epCurrent ?? "–"}/${epTotal ?? "–"}`
              : status.status.toUpperCase()}
          </span>
        </div>

        {isRunning && epTotal > 0 && (
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
        )}

        {isRunning && (status as any).eta_str && (
          <span className="eta-label">ETA {(status as any).eta_str}</span>
        )}
      </div>

      <div className="header-center">
        <div className="preset-selector">
          <select
            className="preset-select"
            value={selectedPreset ?? ""}
            onChange={e => onSelectPreset(e.target.value)}
            disabled={isRunning || starting}
          >
            {presets.map(p => (
              <option key={p.name} value={p.name}>{p.name}</option>
            ))}
          </select>
          <button className="icon-btn" onClick={handleSync} disabled={loading} title="Sync presets">
            <RefreshCw size={13} className={loading ? "spin" : ""} />
          </button>
        </div>
      </div>

      <div className="header-right">
        <div className={cn("ws-indicator", wsConnected ? "ws-indicator--on" : "ws-indicator--off")}>
          <span className="ws-dot-sm" />
          <span>{wsConnected ? "Live" : "Offline"}</span>
        </div>

        {!isRunning && !stopping ? (
          <button
            className={cn("btn-run btn-run--start", (!selectedPreset || starting) && "btn-run--disabled")}
            onClick={handleStart}
            disabled={!selectedPreset || starting}
          >
            {starting ? <Loader2 size={13} className="spin" /> : <Play size={13} />}
            {starting ? "Starting…" : "Start"}
          </button>
        ) : (
          <button
            className={cn("btn-run btn-run--stop", stopping && "btn-run--disabled")}
            onClick={handleStop}
            disabled={stopping}
          >
            {stopping ? <Loader2 size={13} className="spin" /> : <Square size={13} />}
            {stopping ? "Stopping…" : "Abort"}
          </button>
        )}
      </div>
    </header>
  );
}
