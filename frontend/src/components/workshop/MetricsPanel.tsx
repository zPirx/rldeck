import React, { useState, useEffect, useMemo, useRef } from "react";
import { usePersistentState } from "@/hooks/usePersistentState";
import {
  LineChart, Line, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid,
} from "recharts";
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

// MiniChart — single-series recharts (grid view, unchanged).
function MiniChart({ data, series, showFullHistory }: {
  data:         ChartPoint[];
  series:       typeof SERIES[0];
  showFullHistory: boolean;
}) {
  const chartData = data
    .map(p => ({ ep: p.ep, v: (p as any)[series.key] }))
    .filter(p => p.v !== undefined && p.v !== null);

  const isEpsilon = series.key === "epsilon";
  let domain:[any, any];
  if (isEpsilon) {
    domain = [0, 1];
  } else {
    domain = showFullHistory ? [0, "auto"] :["auto", "auto"];
  }

  return (
    <div className="mini-chart">
      <div className="mini-chart-label" style={{ color: series.color }}>{series.label}</div>
      <ResponsiveContainer width="100%" height="100%" debounce={100}>
        <LineChart data={chartData} margin={{ top: 4, right: 4, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
          <XAxis dataKey="ep" tick={{ fontSize: 8, fill: "var(--text3)" }}
            tickLine={false} axisLine={false} minTickGap={30} />
          <YAxis
            key={`y-${series.key}-${showFullHistory}`}
            domain={domain}
            tick={{ fontSize: 8, fill: "var(--text3)" }}
            tickLine={false} axisLine={false} width={28}
          />
          <Tooltip
            contentStyle={{ background: "#0f1117", border: "1px solid #1e2535", borderRadius: 4, fontSize: 10 }}
            labelStyle={{ color: "#6b7280" }}
            itemStyle={{ color: series.color }}
            formatter={(v: any) =>[typeof v === "number" ? v.toFixed(4) : v, series.label]}
            labelFormatter={(ep) => `Ep ${ep}`}
          />
          <Line type="monotone" dataKey="v" stroke={series.color}
            strokeWidth={1.5} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// UPlotChart — canvas renderer (combined view).
//
// Flexbox-safe mount: uPlot lives in an ABSOLUTE inset:0 child so its DOM is out
// of flow and can never feed its own size back into the observed host -> no
// infinite-resize loop. Built-in legend is OFF (it added out-of-canvas height,
// the loop's fuel, and looked wrong on dark); hover values come from a custom
// tooltip fed by the setCursor hook, mapping the hovered point back to RAW values.
// ─────────────────────────────────────────────────────────────────────────────
function UPlotChart({ data, series, fmt }: {
  data:   any;                                  // uPlot AlignedData: [xs, ...ys]
  series: { label: string; color: string }[];
  fmt?:   (seriesIdx: number, dataIdx: number | null) => string;
}) {
  const host   = useRef<HTMLDivElement>(null);  // relative; the ONLY observed box
  const mount  = useRef<HTMLDivElement>(null);  // absolute inset:0; uPlot mounts here
  const tip    = useRef<HTMLDivElement>(null);  // hover tooltip
  const plot   = useRef<uPlot | null>(null);
  const fmtRef = useRef(fmt);
  useEffect(() => { fmtRef.current = fmt; });

  const sig = series.map(s => s.label + s.color).join("|");

  useEffect(() => {
    const h = host.current, m = mount.current, tp = tip.current;
    if (!h || !m) return;
    const opts: any = {
      width:  h.clientWidth  || 600,
      height: h.clientHeight || 300,
      legend: { show: false },
      cursor: { drag: { x: false, y: false }, points: { size: 5 } },
      scales: { x: { time: false }, y: { range: [0, 1] } },
      axes: [
        { stroke: "#6b7280", font: "10px sans-serif",
          grid: { stroke: "rgba(255,255,255,0.05)" }, ticks: { stroke: "rgba(255,255,255,0.08)" } },
        { stroke: "#6b7280", font: "10px sans-serif",
          grid: { stroke: "rgba(255,255,255,0.05)" }, ticks: { stroke: "rgba(255,255,255,0.08)" } },
      ],
      series: [
        { label: "Ep" },
        ...series.map(s => ({ label: s.label, stroke: s.color, width: 1.5, points: { show: false } })),
      ],
      hooks: {
        setCursor: [(u: any) => {
          if (!tp) return;
          const idx = u.cursor.idx;
          if (idx == null) { tp.style.display = "none"; return; }
          const rows = series.map((s, i) =>
            `<div style="color:${s.color};display:flex;gap:10px;justify-content:space-between"><span>${s.label}</span><span style="font-weight:600">${fmtRef.current ? fmtRef.current(i + 1, idx) : ""}</span></div>`
          ).join("");
          tp.innerHTML = `<div style="color:#6b7280;margin-bottom:3px">Ep ${u.data[0][idx]}</div>${rows}`;
          tp.style.display = "block";
          tp.style.transform = `translate(${(u.cursor.left ?? 0) + 12}px, ${(u.cursor.top ?? 0) + 8}px)`;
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
  }, [sig]);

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

// Per-series normalization for the combined view (each series scaled to [0,1] by
// its own observed min/max; raw values kept in *_raw for the tooltip).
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

        <div className="toolbar-pills" style={{ alignItems: "center" }}>
          <span style={{ fontSize: 9, color: "var(--text3)", marginRight: 2 }}>Ep/pt</span>
          {INTERVAL_OPTIONS.map(n => (
            <button key={n}
              className={cn("pill", intervalSize === n && "pill--active")}
              onClick={() => setIntervalSize(n)}>
              {n}
            </button>
          ))}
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
                <MiniChart key={s.key} data={data} series={s} showFullHistory={showFullHistory} />
              ))
        ) : (
          <UPlotChart
            data={uplotData}
            series={visibleSeries.map(s => ({ label: s.label, color: s.color }))}
            fmt={uplotFmt}
          />
        )}
      </div>
    </div>
  );
}

export const MetricsPanel = React.memo(MetricsPanelBase);
