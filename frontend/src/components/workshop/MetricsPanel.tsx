import React, { useState, useEffect, useMemo, useRef } from "react";
import { usePersistentState } from "@/hooks/usePersistentState";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { cn } from "@/lib/utils";
import type { MetricPayload } from "@/types";

interface ChartPoint {
  ep:         number;
  score?:     number;
  avg_score?: number;
  loss?:      number;
  steps?:     number;
  epsilon?:   number;
}

const SERIES = [
  { key: "score",     label: "Score",     color: "#00e5a0" },
  { key: "avg_score", label: "Avg Score", color: "#38bdf8" },
  { key: "loss",      label: "Loss",      color: "#fb923c" },
  { key: "steps",     label: "Steps",     color: "#a78bfa" },
  { key: "epsilon",   label: "Epsilon",   color: "#f472b6" },
];

const INTERVAL_OPTIONS = [1, 10, 25, 50, 100, 200, 500];

// ─────────────────────────────────────────────────────────────────────────────
// UPlotChart — shared canvas renderer. Absolute-mounted (no resize feedback),
// x pinned flush, tooltip edge-flips. yFixed01 -> [0,1]; else yRange (a stable
// domain from the parent, read live via a ref so Ep/pt never rebuilds/rescales).
// ─────────────────────────────────────────────────────────────────────────────
function UPlotChart({ data, series, fmt, yFixed01, yRange, compact }: {
  data:     any;
  series:   { label: string; color: string }[];
  fmt?:     (seriesIdx: number, dataIdx: number | null) => string;
  yFixed01?: boolean;
  yRange?:   [number, number];
  compact?:  boolean;
}) {
  const host   = useRef<HTMLDivElement>(null);
  const mount  = useRef<HTMLDivElement>(null);
  const tip    = useRef<HTMLDivElement>(null);
  const plot   = useRef<uPlot | null>(null);
  const fmtRef = useRef(fmt);
  const rngRef = useRef(yRange);
  useEffect(() => { fmtRef.current = fmt; });
  useEffect(() => { rngRef.current = yRange; plot.current?.redraw(); }, [yRange?.[0], yRange?.[1]]);

  const sig = series.map(s => s.label + s.color).join("|");

  useEffect(() => {
    const h = host.current, m = mount.current;
    if (!h || !m) return;
    if (plot.current) { plot.current.destroy(); plot.current = null; }  // guard: one instance only
    m.innerHTML = "";
    const fontPx = compact ? 8 : 10;
    const yScale: any = yFixed01
      ? { range: [0, 1] }
      : { range: (_u: any, dmin: number, dmax: number) => {
          const r = rngRef.current;
          return r ? [r[0], r[1]] : [dmin, dmax];
        } };
    const opts: any = {
      width:  h.clientWidth  || 600,
      height: h.clientHeight || 300,
      legend: { show: false },
      padding: compact ? [3, 6, null, null] : [6, 10, null, null],
      cursor: { drag: { x: false, y: false }, points: { size: 5 } },
      scales: {
        x: { time: false, range: (_u: any, dmin: number, dmax: number) => [dmin, dmax] },
        y: yScale,
      },
      axes: [
        { stroke: "#6b7280", font: fontPx + "px sans-serif", size: compact ? 24 : 34,
          space: compact ? 40 : 60,
          grid: { stroke: "rgba(255,255,255,0.05)" }, ticks: { stroke: "rgba(255,255,255,0.08)" } },
        { stroke: "#6b7280", font: fontPx + "px sans-serif", size: compact ? 30 : 40,
          grid: { stroke: "rgba(255,255,255,0.05)" }, ticks: { stroke: "rgba(255,255,255,0.08)" } },
      ],
      series: [
        { label: "Ep" },
        ...series.map(s => ({ label: s.label, stroke: s.color, width: 1.5, points: { show: false } })),
      ],
      hooks: {
        setCursor: [(u: any) => {
          const tp = tip.current, hostEl = host.current;
          if (!tp || !hostEl) return;
          const idx = u.cursor.idx;
          if (idx == null) { tp.style.display = "none"; return; }
          const rows = series.map((s, i) =>
            `<div style="color:${s.color};display:flex;gap:10px;justify-content:space-between"><span>${s.label}</span><span style="font-weight:600">${fmtRef.current ? fmtRef.current(i + 1, idx) : ""}</span></div>`
          ).join("");
          tp.innerHTML = `<div style="color:#6b7280;margin-bottom:3px">Ep ${u.data[0][idx]}</div>${rows}`;
          tp.style.display = "block";
          const cl = u.cursor.left ?? 0, ct = u.cursor.top ?? 0;
          const tw = tp.offsetWidth, th = tp.offsetHeight;
          const hw = hostEl.clientWidth, hh = hostEl.clientHeight;
          let x = cl + 12, y = ct + 8;
          if (x + tw > hw) x = cl - tw - 12;
          if (y + th > hh) y = ct - th - 8;
          if (x < 0) x = 2;
          if (y < 0) y = 2;
          tp.style.transform = `translate(${x}px, ${y}px)`;
        }],
      },
    };
    const u = new uPlot(opts, data, m);
    plot.current = u;
    const ro = new ResizeObserver(() => {
      const w = h.clientWidth, ht = h.clientHeight;
      if (w && ht) u.setSize({ width: w, height: ht });
    });
    ro.observe(h);
    return () => { ro.disconnect(); u.destroy(); plot.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig, yFixed01, compact]);

  useEffect(() => { plot.current?.setData(data); }, [data]);

  return (
    <div ref={host} style={{ position: "relative", width: "100%", height: "100%", overflow: "hidden" }}>
      <div ref={mount} style={{ position: "absolute", inset: 0 }} />
      <div ref={tip} style={{
        position: "absolute", top: 0, left: 0, pointerEvents: "none", display: "none",
        background: "#0f1117", border: "1px solid #1e2535", borderRadius: 4,
        fontSize: 10, padding: "6px 10px", zIndex: 5, whiteSpace: "nowrap",
      }} />
    </div>
  );
}

// MiniChart — single raw series; y-domain comes from full-res data (stable vs Ep/pt).
function MiniChart({ data, series, showFullHistory, range }: {
  data:         ChartPoint[];
  series:       typeof SERIES[0];
  showFullHistory: boolean;
  range:        { min: number; max: number };
}) {
  const isEpsilon = series.key === "epsilon";

  const uplotData = useMemo(() => {
    const xs = data.map(p => p.ep);
    const ys = data.map(p => {
      const v = (p as any)[series.key];
      return (typeof v === "number" && !isNaN(v)) ? v : null;
    });
    return [xs, ys];
  }, [data, series.key]);

  const fmt = (_si: number, di: number | null) => {
    if (di == null) return "—";
    const v = (uplotData[1] as any[])[di];
    return typeof v === "number" ? v.toFixed(4) : "—";
  };

  const yRange: [number, number] | undefined = isEpsilon ? undefined
    : showFullHistory ? [0, range.max] : [range.min, range.max];

  return (
    <div className="mini-chart">
      <div className="mini-chart-label" style={{ color: series.color }}>{series.label}</div>
      <UPlotChart
        data={uplotData}
        series={[{ label: series.label, color: series.color }]}
        fmt={fmt}
        yFixed01={isEpsilon}
        yRange={yRange}
        compact
      />
    </div>
  );
}

function buildNormalized(
  data: ChartPoint[],
  keys: string[],
): {
  normalized: Record<string, number>[];
  ranges:     Record<string, { min: number; max: number }>;
} {
  const ranges: Record<string, { min: number; max: number }> = {};

  for (const key of keys) {
    const vals = data
      .map(p => (p as any)[key] as number)
      .filter(v => v !== undefined && v !== null && !isNaN(v));
    if (vals.length === 0) { ranges[key] = { min: 0, max: 1 }; continue; }
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    ranges[key] = { min, max: max === min ? min + 1e-9 : max };
  }

  const normalized = data.map(p => {
    const row: Record<string, number> = { ep: p.ep };
    for (const key of keys) {
      const v = (p as any)[key];
      if (v === undefined || v === null || isNaN(v)) continue;
      const { min, max } = ranges[key];
      row[`${key}_norm`] = (v - min) / (max - min);
      row[`${key}_raw`]  = v;
    }
    return row;
  });

  return { normalized, ranges };
}

interface MetricsPanelProps {
  metrics:       MetricPayload | null;
  chartData:     any[];
  selectedRunId: string | null;
  isRunning:     boolean;
}

function MetricsPanelBase({ metrics, chartData: liveData, selectedRunId, isRunning }: MetricsPanelProps) {
  const [view,         setView]         = usePersistentState<"multi" | "single">("rldeck_mp_view", "multi");
  const [gridCols,     setGridCols]     = usePersistentState<2 | 3>("rldeck_mp_grid", 2);
  const [showFullHistory, setShowFullHistory] = usePersistentState("rldeck_mp_zero", true);
  const [intervalSize, setIntervalSize] = usePersistentState("rldeck_mp_int", 1);
  const [visible,      setVisible]      = usePersistentState<Record<string, boolean>>("rldeck_mp_vis", {
    score: true, avg_score: true, loss: true, steps: false, epsilon: true,
  });
  const [historyData,  setHistoryData]  = useState<ChartPoint[]>([]);
  const [restoring,    setRestoring]    = useState(false);

  useEffect(() => {
    if (!selectedRunId || selectedRunId === "__ongoing__") {
      setHistoryData([]);
      return;
    }
    setRestoring(true);
    fetch(`/api/runs/${selectedRunId}/metrics_raw`)
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (data?.episodes?.length > 0) {
          setHistoryData(data.episodes.filter((e: any) => e.ep != null).map((e: any) => ({
            ep:        e.ep,
            score:     e.score     ?? undefined,
            avg_score: e.avg_score ?? undefined,
            loss:      e.loss      ?? undefined,
            steps:     e.steps     ?? undefined,
            epsilon:   e.epsilon   ?? undefined,
          })));
          setRestoring(false);
          return;
        }
        return fetch(`/api/runs/${selectedRunId}`)
          .then(r => r.json())
          .then(run => {
            const src = run?.summary?.episode_data || run?.summary?.interval_summaries;
            if (src) setHistoryData(src.map((ep: any) => ({
              ep:        ep.ep ?? ep.episode ?? ep.end_ep,
              score:     ep.score ?? ep.score_agent0 ?? ep.avg_score,
              avg_score: ep.avg_score_100 ?? ep.avg_score,
              loss:      ep.loss ?? ep.avg_loss,
              steps:     ep.steps ?? ep.avg_steps,
              epsilon:   ep.epsilon,
            })));
            setRestoring(false);
          });
      })
      .catch(() => setRestoring(false));
  }, [selectedRunId]);

  const downsample = (pts: ChartPoint[], n: number): ChartPoint[] => {
    if (n <= 1 || pts.length === 0) return pts;
    const out: ChartPoint[] = [];
    for (let i = 0; i < pts.length; i += n) {
      const slice = pts.slice(i, i + n);
      const avg = (key: keyof ChartPoint) => {
        const vals = slice.map(p => p[key] as number).filter(v => v != null && !isNaN(v));
        return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : undefined;
      };
      out.push({
        ep:        slice[slice.length - 1].ep,
        score:     avg("score"),
        avg_score: avg("avg_score"),
        loss:      avg("loss"),
        steps:     avg("steps"),
        epsilon:   avg("epsilon"),
      });
    }
    return out;
  };

  const rawData       = (isRunning && (!selectedRunId || selectedRunId === "__ongoing__"))
                          ? liveData : historyData;

  const displayData = useMemo(() => {
    if (showFullHistory || !isRunning || (selectedRunId && selectedRunId !== "__ongoing__")) {
      return rawData;
    }
    return rawData.slice(-1000);
  }, [rawData, showFullHistory, isRunning, selectedRunId]);

  // Stable per-series y-domain from FULL-RES data (so Ep/pt smooths lines, never moves axes).
  const fullRanges = useMemo(() => {
    const r: Record<string, { min: number; max: number }> = {};
    for (const s of SERIES) {
      let mn = Infinity, mx = -Infinity, seen = false;
      for (const p of displayData) {
        const v = (p as any)[s.key];
        if (typeof v === "number" && !isNaN(v)) { if (v < mn) mn = v; if (v > mx) mx = v; seen = true; }
      }
      r[s.key] = seen ? { min: mn, max: mx === mn ? mn + 1 : mx } : { min: 0, max: 1 };
    }
    return r;
  }, [displayData]);

  const data = downsample(displayData, intervalSize);
  const visibleSeries = SERIES.filter(s => visible[s.key]);

  const { normalized: normData, ranges } = buildNormalized(data, visibleSeries.map(s => s.key));

  const uplotData = useMemo(() => {
    const xs = normData.map(r => r.ep);
    const ys = visibleSeries.map(s => normData.map(r => {
      const v = r[`${s.key}_norm`];
      return (typeof v === "number") ? v : null;
    }));
    return [xs, ...ys];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [normData, visible]);

  const uplotFmt = (si: number, di: number | null) => {
    if (di == null) return "—";
    const s = visibleSeries[si - 1];
    if (!s) return "—";
    const raw = normData[di]?.[`${s.key}_raw`];
    return typeof raw === "number" ? raw.toFixed(4) : "—";
  };

  const stepInterval = (dir: number) => {
    const i = INTERVAL_OPTIONS.indexOf(intervalSize);
    const ni = Math.min(INTERVAL_OPTIONS.length - 1, Math.max(0, (i < 0 ? 0 : i) + dir));
    setIntervalSize(INTERVAL_OPTIONS[ni]);
  };

  return (
    <div className="metrics-panel">

      <div className="panel-toolbar" style={{ flexShrink: 0, flexWrap: "wrap", gap: 4 }}>
        <span className="panel-title">Metrics</span>
        {restoring && <span style={{ fontSize: 9, color: "var(--text3)" }}>restoring…</span>}

        <div className="toolbar-pills">
          <button className={cn("pill", view === "multi"  && "pill--active")} onClick={() => setView("multi")}>Grid</button>
          <button className={cn("pill", view === "single" && "pill--active")} onClick={() => setView("single")}>Combined</button>
        </div>

        {view === "multi" && (
          <div className="toolbar-pills">
            <button className={cn("pill", gridCols === 2 && "pill--active")} onClick={() => setGridCols(2)}>2×</button>
            <button className={cn("pill", gridCols === 3 && "pill--active")} onClick={() => setGridCols(3)}>3×</button>
          </div>
        )}

        <button className={cn("pill", showFullHistory && "pill--active")}
          onClick={() => setShowFullHistory(z => !z)}>Full</button>

        <div className="toolbar-pills" style={{ alignItems: "center", gap: 4 }}>
          <span style={{ fontSize: 9, color: "var(--text3)", marginRight: 2 }}>Ep/pt</span>
          <select
            value={intervalSize}
            onChange={e => setIntervalSize(Number(e.target.value))}
            onWheel={e => { e.preventDefault(); e.stopPropagation(); stepInterval(e.deltaY < 0 ? 1 : -1); }}
            style={{
              background: "#0f1117", color: "var(--text2, #cbd5e1)",
              border: "1px solid #1e2535", borderRadius: 4,
              fontSize: 10, padding: "2px 6px", outline: "none", cursor: "pointer",
            }}
          >
            {INTERVAL_OPTIONS.map(n => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>

        <div className="series-toggles">
          {SERIES.map(s => (
            <button key={s.key}
              className="series-toggle"
              style={visible[s.key] ? { borderColor: s.color, color: s.color, backgroundColor: `${s.color}20` } : {}}
              onClick={() => setVisible(p => ({ ...p, [s.key]: !p[s.key] }))}>
              {s.label}
            </button>
          ))}
        </div>
      </div>

      <div
        className={cn(
          "charts-area",
          view === "multi" && gridCols === 2 && "charts-area--2x2",
          view === "multi" && gridCols === 3 && "charts-area--3x2",
          view === "single" && "charts-area--single",
        )}
        style={{ flex: 1, minHeight: 0, overflow: "hidden" }}
      >
        {view === "multi" ? (
          visibleSeries.length === 0
            ? <div className="charts-empty">Select at least one metric above</div>
            : visibleSeries.map(s => (
                <MiniChart key={s.key} data={data} series={s} showFullHistory={showFullHistory} range={fullRanges[s.key]} />
              ))
        ) : (
          <UPlotChart
            data={uplotData}
            series={visibleSeries.map(s => ({ label: s.label, color: s.color }))}
            fmt={uplotFmt}
            yFixed01
          />
        )}
      </div>
    </div>
  );
}

export const MetricsPanel = React.memo(MetricsPanelBase);
