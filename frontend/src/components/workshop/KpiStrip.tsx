// frontend/src/components/workshop/KpiStrip.tsx
import React, { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

function KpiStripBase({ kpiData, kpiPrefs, setKpiPrefs }: any) {
  const[draggedIdx, setDraggedIdx] = useState<number | null>(null);
  const [dragOverIdx, setDragOverIdx] = useState<number | null>(null);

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
    if (draggedIdx !== null && draggedIdx !== index && setKpiPrefs) {
      const newTop = [...kpiPrefs.top];
      const[removed] = newTop.splice(draggedIdx, 1);
      newTop.splice(index, 0, removed);
      setKpiPrefs((p: any) => ({ ...p, top: newTop }));
    }
    setDraggedIdx(null);
    setDragOverIdx(null);
  };

  return (
    <div className="kpi-strip top-kpi-strip">
      {kpiPrefs.top.map((id: string, index: number) => {
        const data = kpiData[id];
        if (!data) return null;
        return (
          <div
            key={id}
            draggable
            onDragStart={(e) => handleDragStart(e, index)}
            onDragEnter={(e) => handleDragEnter(e, index)}
            onDragOver={e => e.preventDefault()}
            onDrop={(e) => handleDrop(e, index)}
            onDragEnd={() => { setDraggedIdx(null); setDragOverIdx(null); }}
            style={{
              opacity: draggedIdx === index ? 0.4 : 1,
              transform: dragOverIdx === index && draggedIdx !== null && draggedIdx > index ? "translateX(10px)" : dragOverIdx === index && draggedIdx !== null && draggedIdx < index ? "translateX(-10px)" : "none",
              transition: "transform 0.2s",
              cursor: "grab"
            }}
          >
            <KpiCard
              label={data.label}
              value={data.value}
              dim={data.dim}
              accent={data.accent}
              golden={data.golden}
              sparkles={data.sparkles}
            />
          </div>
        );
      })}
    </div>
  );
}

function KpiCard({ label, value, dim, accent, golden, sparkles }: any) {
  return (
    <div className={cn("kpi-card top-kpi-card", dim && "kpi-card--dim")} title="Drag to reorder">
      <span className="kpi-label">{label}</span>
      <span className={cn(
          "kpi-value",
          accent && !dim && "kpi-value--accent",
          golden && !dim && "kpi-value--golden"
      )}>
        {value}
        {sparkles && !dim && <SparkleOverlay />}
      </span>
    </div>
  );
}

function SparkleOverlay() {
  const [stars, setStars] = useState<any[]>([]);

  useEffect(() => {
    const generated = Array.from({ length: 8 }).map((_, i) => ({
      id: i,
      top: `${Math.random() * 140 - 20}%`,
      left: `${Math.random() * 140 - 20}%`,
      size: `${Math.random() * 10 + 8}px`,
      animDur: `${Math.random() * 1.5 + 0.8}s`,
      animDel: `${Math.random() * 0.5}s`,
    }));
    setStars(generated);
  },[]);

  return (
    <div style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 10 }}>
      {stars.map((s) => (
        <span
          key={s.id}
          className="sparkle-star"
          style={{
            top: s.top,
            left: s.left,
            fontSize: s.size,
            animationDuration: s.animDur,
            animationDelay: s.animDel,
          }}
        >
          ✦
        </span>
      ))}
    </div>
  );
}

export const KpiStrip = React.memo(KpiStripBase);
