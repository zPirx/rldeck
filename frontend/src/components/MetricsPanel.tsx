// frontend/src/components/workshop/MetricsPanel.tsx
import { useState, useRef, useEffect } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from "recharts";
import { cn } from "@/lib/utils";
import type { MetricPayload } from "@/types";

interface ChartPoint {
  ep: number;
  score?: number;
  avg_score?: number;
  loss?: number;
  steps?: number;
  epsilon?: number;
}

const MAX_POINTS = 500;

const SERIES = [
  { key: "score",     label: "Score",     color: "#00e5a0", metricKey: "score" },
  { key: "avg_score", label: "Avg Score", color: "#38bdf8", metricKey: "avg_score_100" },
  { key: "loss",      label: "Loss",      color: "#fb923c", metricKey: "avg_loss_100" },
  { key: "steps",     label: "Steps",     color: "#a78bfa", metricKey: "steps_current" },
  { key: "epsilon",   label: "Epsilon",   color: "#f472b6", metricKey: "epsilon" },
];

function MiniChart({ data, series, zeroBaseline }: {
  data:         ChartPoint[];
  series:       typeof SERIES[0];
  zeroBaseline: boolean;
}) {
  const chartData = data
    .map(p => ({ ep: p.ep, v: (p as any)[series.key] }))
    .filter(p => p.v !== undefined && p.v !== null && !isNaN(p.v));

  const isEpsilon = series.key === "epsilon";

  // Custom Y-Axis Domain Logic
  let domain: [any, any];
  if (isEpsilon) {
    // Epsilon makes the most sense as a strict 0.0 to 1.0 probability range.
    // If you uncheck "Zero", it zooms in tightly on the decay curve.
    domain = zeroBaseline ? [0, 1] :["dataMin", "dataMax"];
  } else {
    // For other metrics (like Score), we ensure 0 is in the view without
    // clipping negative numbers (like death penalties).
    domain = zeroBaseline
      ?[ (dataMin: number) => Math.min(0, dataMin), (dataMax: number) => Math.max(0, dataMax) ]
      : ["auto", "auto"];
  }

  return (
    <div className="mini-chart">
      <div className="mini-chart-label" style={{ color: series.color }}>{series.label}</div>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 4, right: 4, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
          <XAxis dataKey="ep" tick={{ fontSize: 8, fill: "var(--text3)" }}
            tickLine={false} axisLine={false} minTickGap={30} />
          <YAxis
            key={`y-${series.key}-${zeroBaseline}`}
            domain={domain}
            tick={{ fontSize: 8, fill: "var(--text3)" }}
            tickLine={false} axisLine={false} width={28}
            allowDataOverflow={false}
            tickFormatter={(v) => {
              // FIX FOR CRAZY NUMBERS: Force Recharts ticks into a clean format
              if (typeof v !== 'number') return String(v);
              if (Math.abs(v) >= 1000) return (v / 1000).toFixed(1) + 'k';
              if (Math.abs(v) < 0.01 && v !== 0) return v.toExponential(1);
              return Number.isInteger(v) ? v.toString() : v.toFixed(2);
            }}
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

interface MetricsPanelProps {
  metrics: MetricPayload | null;

}

export function MetricsPanel({ metrics }: MetricsPanelProps) {
  const [view, setView] = useState<"multi" | "single">("multi");
  const [gridCols, setGridCols] = useState<2 | 3>(2);
  const [visible, setVisible] = useState<Record<string, boolean>>({
    score: true, avg_score: true, loss: true, steps: false, epsilon: true,
  });
  const [data, setData] = useState<ChartPoint[]>([]);
  const lastEpRef = useRef(0);

  useEffect(() => {
    if (!metrics) return;
    const ep = metrics.episode_current;
    if (!ep || ep === lastEpRef.current) return;
    lastEpRef.current = ep;
    setData(prev => {
      const point: ChartPoint = {
        ep,
        score: metrics.score,
        avg_score: metrics.avg_score_100,
        loss: metrics.avg_loss_100,
        steps: metrics.steps_current,
        epsilon: typeof metrics.epsilon === "number" ? metrics.epsilon : undefined,
      };
      const next = [...prev, point];
      return next.length > MAX_POINTS ? next.slice(-MAX_POINTS) : next;
    });
  }, [metrics]);

  // When switching to single/combined, show only visible series
  const visibleSeries = SERIES.filter(s => visible[s.key]);

  const toggleSeries = (key: string) => {
    setVisible(p => ({ ...p, [key]: !p[key] }));
  };

  return (
    <div className="metrics-panel">
      {/* Toolbar above charts */}
      <div className="panel-toolbar">
        <span className="panel-title">Metrics</span>

        {/* View toggle */}
        <div className="toolbar-pills">
          <button className={cn("pill", view === "multi" && "pill--active")} onClick={() => setView("multi")}>Grid</button>
          <button className={cn("pill", view === "single" && "pill--active")} onClick={() => setView("single")}>Combined</button>
        </div>

        {/* Grid size (only in multi mode) */}
        {view === "multi" && (
          <div className="toolbar-pills">
            <button className={cn("pill", gridCols === 2 && "pill--active")} onClick={() => setGridCols(2)}>2×2</button>
            <button className={cn("pill", gridCols === 3 && "pill--active")} onClick={() => setGridCols(3)}>3×2</button>
          </div>
        )}

        {/* Series toggles — always visible, control what shows in both modes */}
        <div className="series-toggles">
          {SERIES.map(s => (
            <button
              key={s.key}
              className={cn("series-toggle", visible[s.key] && "series-toggle--active")}
              style={{ "--series-color": s.color } as any}
              onClick={() => toggleSeries(s.key)}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {/* Charts area */}
      <div className={cn(
        "charts-area",
        view === "multi" && gridCols === 2 && "charts-area--2x2",
        view === "multi" && gridCols === 3 && "charts-area--3x2",
        view === "single" && "charts-area--single",
      )}>
        {view === "multi" ? (
          visibleSeries.length === 0 ? (
            <div className="charts-empty">Select at least one metric above</div>
          ) : (
            visibleSeries.map(s => <MiniChart key={s.key} data={data} series={s} />)
          )
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
              <XAxis dataKey="ep" stroke="#374151" tick={{ fontSize: 10, fill: "#6b7280" }} label={{ value: "Episode", position: "insideBottom", fill: "#6b7280", fontSize: 10 }} />
              <YAxis stroke="#374151" tick={{ fontSize: 10, fill: "#6b7280" }} domain={["auto", "auto"]} />
              <Tooltip
                contentStyle={{ background: "#0f1117", border: "1px solid #1e2535", borderRadius: 6, fontSize: 11 }}
                labelStyle={{ color: "#6b7280" }}
                labelFormatter={(ep) => `Episode ${ep}`}
              />
              <Legend wrapperStyle={{ fontSize: 10, color: "#6b7280" }} />
              {visibleSeries.map(s => (
                <Line key={s.key} type="monotone" dataKey={s.key} stroke={s.color}
                  strokeWidth={1.5} dot={false} isAnimationActive={false} name={s.label} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
