// frontend/src/hooks/useMetricsSocket.ts

import { useState, useEffect, useRef, useCallback } from "react";

// ── Types ──────────────────────────────────────────────────────────────────────

export interface MetricPayload {
  episode_current:    number;
  episode_total:      number;
  score:              number;
  avg_score_100:      number;
  max_score_run:      number;
  score_delta:        number;
  avg_loss_100:       number;
  epsilon:            number;
  avg_steps_100:      number;
  steps_current:      number;
  steps_per_sec:      number;
  termination_reason: string;
  termination_counts: Record<string, number>;
  sample_efficiency:  number;
  eta_str:            string;
  curriculum_stage:   number | null;
  formatted_log_line: string;
  // Static config fields (injected from run config cache)
  learning_rate?:     number;
  gamma?:             number;
  n_step?:            number;
  reward_food?:       number;
  reward_death?:      number;
  reward_step?:       number;
  reward_closer?:     number;
  reward_further?:    number;
  train_frequency_steps?: number;
}

export interface TrainingStatus {
  status:         "idle" | "running" | "stopping";
  active_run:     string | null;
  preset_name?:   string | null;
  eta_str?:       string;
  episode_current?: number;
  episode_total?:   number;
  pid?:           number | null;
}

export interface RunConfig {
  // Hyperparameters
  learning_rate?:         number;
  gamma?:                 number;
  n_step?:                number;
  epsilon_start?:         number;
  epsilon_end?:           number;
  epsilon_decay_rate?:    number;
  // Training
  num_episodes?:          number;
  train_frequency_steps?: number;
  batch_size?:            number;
  min_buffer_for_training?: number;
  // Rewards
  reward_food?:           number;
  reward_death?:          number;
  reward_step?:           number;
  reward_closer?:         number;
  reward_further?:        number;
  max_steps_food_factor?: number;
  // Meta
  algorithm?:             string;
  grid_size?:             string;
  preset_name?:           string;
}

export interface ChartPoint {
  ep:        number;
  score:     number;
  avg_score: number;
  loss:      number;
  steps:     number;
  epsilon?:  number;
}



export interface LogEntry {
  id:      number;
  ts:      string;
  kind:    "episode" | "summary" | "system" | "warn" | "error";
  message: string;
}

export interface MetricsSocketState {
  connected:     boolean;
  reconnecting:  boolean;  // true between close and next successful open
  latest:      MetricPayload | null;
  chartData:   ChartPoint[];
  logs:        LogEntry[];
  status:      TrainingStatus;
  runConfig:   RunConfig | null;
  
  runKey:      string | null;
}

// ── Constants ─────────────────────────────────────────────────────────────────

const WS_URL = `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws/metrics`;
const MAX_POINTS  = 50000;
const MAX_LOGS    = 3000;
const BACKOFF_MAX = 8_000;  // Keep short so reload recovery is fast

const DEFAULT_STATUS: TrainingStatus = {
  status:     "idle",
  active_run: null,
};

// ── Hook ──────────────────────────────────────────────────────────────────────

export function useMetricsSocket(): MetricsSocketState {
  const [connected,     setConnected]     = useState(false);
  const [reconnecting,  setReconnecting]  = useState(false);
  const [latest,     setLatest]     = useState<MetricPayload | null>(null);
  const [chartData,  setChartData]  = useState<ChartPoint[]>(() => {
    const saved = sessionStorage.getItem("rldeck_chart_cache");
    return saved ? JSON.parse(saved) : [];
  });
  const[logs,       setLogs]       = useState<LogEntry[]>([]);
  const [status,     setStatus]     = useState<TrainingStatus>(DEFAULT_STATUS);
  const [runConfig,  setRunConfig]  = useState<RunConfig | null>(null);
  
  const [runKey,     setRunKey]     = useState<string | null>(() => sessionStorage.getItem("rldeck_run_key"));

  const envScores    = useRef<Record<number, number>>({});
  const lastEp       = useRef(chartData.length > 0 ? chartData[chartData.length - 1].ep : 0);
  const backoff      = useRef(1000);
  const ws           = useRef<WebSocket | null>(null);

  // Throttling buffers
  const metricsBuffer = useRef<MetricPayload | null>(null);
  const chartBuffer = useRef<ChartPoint[]>([]);

  useEffect(() => {
    const iv = setInterval(() => {
      if (metricsBuffer.current) {
        setLatest(metricsBuffer.current);
        metricsBuffer.current = null;
      }
      if (chartBuffer.current.length > 0) {
        const pts = chartBuffer.current;
        chartBuffer.current =[];
        setChartData(prev => {
          const next =[...prev, ...pts];
          return next.length > MAX_POINTS ? next.slice(-MAX_POINTS) : next;
        });
      }
    }, 250);
    return () => clearInterval(iv);
  },[]);
  const unmounted    = useRef(false);
  const logIdCounter = useRef(0);
  // Content-hash dedup: keys expire after 2 s to allow legitimate repeats later
  const recentLogKeys = useRef<Map<string, number>>(new Map());

  // ------------------------------------------------------------------
  // Shared helper: normalise any log item → LogEntry and deduplicate
  // ------------------------------------------------------------------
  // LOG BATCHING: Prevent UI lag by only updating the state periodically
  const logBuffer = useRef<LogEntry[]>([]);
  const flushTimer = useRef<ReturnType<typeof setInterval>>();

  useEffect(() => {
    flushTimer.current = setInterval(() => {
      if (logBuffer.current.length > 0) {
        const batch = [...logBuffer.current];
        logBuffer.current = [];
        setLogs(prev => {
          const next = [...prev, ...batch];
          return next.length > MAX_LOGS ? next.slice(-MAX_LOGS) : next;
        });
      }
    }, 150); // Flush every 150ms
    return () => clearInterval(flushTimer.current);
  }, []);

  const pushLogEntries = useCallback((items: any[]) => {
    const now = new Date().toLocaleTimeString([], {
      hour: "2-digit", minute: "2-digit", second: "2-digit",
      hour12: false,
    });
    const nowMs = Date.now();

    // Expire stale dedup keys (older than 2 s)
    for (const [k, ts] of recentLogKeys.current.entries()) {
      if (nowMs - ts > 2000) recentLogKeys.current.delete(k);
    }

    const newEntries: LogEntry[] = [];
    for (const item of items) {
      let entry: LogEntry;
      if (typeof item === "string") {
        entry = {
          id:      logIdCounter.current++,
          ts:      now,
          kind:    "system",
          message: item,
        };
      } else {
        const validKinds = ["episode", "summary", "system", "warn", "error"] as const;
        const kind = validKinds.includes(item.kind) ? item.kind : "system";
        entry = {
          id:      logIdCounter.current++,
          ts:      item.ts ?? now,
          kind,
          message: item.message ?? String(item),
        };
      }

      // Content-hash dedup: drop if identical message+kind seen in the last 2 s
      const key = `${entry.kind}:${entry.message}`;
      if (recentLogKeys.current.has(key)) continue;
      recentLogKeys.current.set(key, nowMs);
      newEntries.push(entry);
    }

    if (newEntries.length === 0) return;
    logBuffer.current.push(...newEntries);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const connect = useCallback(() => {
    if (unmounted.current) return;

    const socket = new WebSocket(WS_URL);
    ws.current = socket;

    socket.onopen = () => {
      if (unmounted.current) { socket.close(); return; }
      setConnected(true);
      setReconnecting(false);
      backoff.current = 1000;
    };

    socket.onmessage = (event) => {
      if (unmounted.current) return;
      let msg: any;
      try { msg = JSON.parse(event.data); }
      catch { return; }

      switch (msg.type) {

        // ── Batched messages ───────────────────────────────────────────────
        case "batch": {
          if (Array.isArray(msg.items)) {
            for (const item of msg.items) {
              ws.current?.onmessage?.({ data: JSON.stringify(item) } as any);
            }
          }
          break;
        }
        // ── Live metrics from trainer ──────────────────────────────────────
        case "metrics":
        case "metric_update": {
          const payload: MetricPayload = msg.payload ?? msg;
          const ep = payload.episode_current;

          metricsBuffer.current = payload;

          if (ep && ep !== lastEp.current) {
            lastEp.current = ep;
            chartBuffer.current.push({
                ep,
                score:     payload.score         ?? 0,
                avg_score: payload.avg_score_100  ?? 0,
                loss:      payload.avg_loss_100   ?? 0,
                steps:     payload.steps_current  ?? 0,
                epsilon:   typeof payload.epsilon === "number" ? payload.epsilon : undefined,
            });
          }
          break;
        }

        // ── Training status update ─────────────────────────────────────────
        case "status":
        case "status_update": {
          const s          = msg.status       ?? msg.payload?.status       ?? "idle";
          const active_run = msg.active_run   ?? msg.payload?.active_run   ?? null;
          const preset_name = msg.preset_name ?? msg.payload?.preset_name  ?? null;

          // Clear chart only if we are transitioning to a genuinely NEW run
          if (active_run && runKey && active_run !== runKey) {
            setChartData([]);
            setLogs([]);
            lastEp.current = 0;
          }
          if (active_run) {
            sessionStorage.setItem("rldeck_run_key", active_run);
          }

          setStatus({
            status:          s,
            active_run,
            preset_name,
            eta_str:         msg.eta_str         ?? msg.payload?.eta_str,
            episode_current: msg.episode_current ?? msg.payload?.episode_current,
            episode_total:   msg.episode_total   ?? msg.payload?.episode_total,
            pid:             msg.pid             ?? null,
          });
          setRunKey(active_run);
          if (s === "idle") {
            
            envScores.current = {};
          }
          break;
        }

        // ── Structured single log entry (new path) ─────────────────────────
        case "log": {
          pushLogEntries([msg]);
          // Route system and error messages directly to the global Event Log
          if (msg.kind === "system" || msg.kind === "error") {
            window.dispatchEvent(new CustomEvent("app-event", { detail: msg.message }));
          }
          break;
        }

        // ── Legacy batch log lines (fallback) ──────────────────────────────
        case "logs": {
          if (!Array.isArray(msg.lines)) break;
          pushLogEntries(msg.lines.filter(Boolean));
          break;
        }

        // ── Static run config ───────────────
        case "config": {
          const { type: _t, ...cfg } = msg;
          setRunConfig(cfg as RunConfig);
          break;
        }

        

        case "heartbeat":
          break;
      }
    };

    socket.onclose = () => {
      if (unmounted.current) return;
      setConnected(false);
      setReconnecting(true);
      ws.current = null;

      // Guard: only one reconnect attempt in flight at a time
      let reconnectFired = false;
      const doReconnect = () => {
        if (reconnectFired || unmounted.current) return;
        reconnectFired = true;
        backoff.current = 1000; // reset on health-confirmed reconnect
        connect();
      };

      // Health poll: reconnect immediately when server answers
      let healthTimer: ReturnType<typeof setInterval> | null = null;
      healthTimer = setInterval(async () => {
        if (unmounted.current || reconnectFired) {
          clearInterval(healthTimer!);
          return;
        }
        try {
          const res = await fetch("/api/health", { signal: AbortSignal.timeout(1500) });
          if (res.ok) {
            clearInterval(healthTimer!);
            doReconnect();
          }
        } catch { /* server still down */ }
      }, 1500);

      // Fallback backoff timer in case health poll never succeeds
      const delay = Math.min(backoff.current, BACKOFF_MAX);
      backoff.current = Math.min(backoff.current * 1.5, BACKOFF_MAX);
      setTimeout(() => {
        if (healthTimer) clearInterval(healthTimer);
        doReconnect();
      }, delay);
    };

    socket.onerror = () => { socket.close(); };
  },[]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    unmounted.current = false;
    connect();
    return () => {
      unmounted.current = true;
      ws.current?.close();
    };
  }, [connect]);

  
  useEffect(() => {
    const timer = setTimeout(() => {
      sessionStorage.setItem("rldeck_chart_cache", JSON.stringify(chartData));
    }, 2000);
    return () => clearTimeout(timer);
  },[chartData]);

  // Note: logs are NOT cached to sessionStorage — they are ephemeral.
  // The sessionStorage log_cache key is intentionally omitted to avoid
  // serialising up to 50k LogEntry objects on every log update.

  return { connected, reconnecting, latest, chartData, logs, status, runConfig, runKey };
}

// ── Raw metrics fetcher (for graph restore) ───────────────────────────────────
// Call this when a run is selected in RunGallery to restore the full-resolution
// chart data from metrics_raw.jsonl instead of the low-res sparkline.
export async function fetchRunMetrics(runId: string): Promise<ChartPoint[]> {
  try {
    const res = await fetch(`/api/runs/${encodeURIComponent(runId)}/metrics_raw`);
    if (!res.ok) return [];
    const data = await res.json();
    const episodes: any[] = data.episodes ?? [];
    return episodes
      .filter(e => e.ep != null)
      .map(e => ({
        ep:        e.ep,
        score:     e.score     ?? 0,
        avg_score: e.avg_score ?? 0,
        loss:      e.loss      ?? 0,
        steps:     e.steps     ?? 0,
        epsilon:   e.epsilon   ?? undefined,
      }));
  } catch {
    return [];
  }
}
