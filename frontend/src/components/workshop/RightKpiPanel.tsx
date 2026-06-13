// frontend/src/components/workshop/RightKpiPanel.tsx
import React, { useState } from "react";
import { cn } from "@/lib/utils";
import { GripVertical, Check } from "lucide-react";
import { Tooltip } from "../Tooltip";

function RightKpiPanelBase({ kpiData, kpiPrefs, setKpiPrefs, showLiveStats, setShowLiveStats }: any) {
  const[draggedIdx, setDraggedIdx] = useState<number | null>(null);
  const[dragOverIdx, setDragOverIdx] = useState<number | null>(null);

  const handleDragStart = (e: React.DragEvent, index: number) => {
    setDraggedIdx(index); e.dataTransfer.effectAllowed = "move";
  };
  const handleDragEnter = (e: React.DragEvent, index: number) => {
    e.preventDefault(); if (draggedIdx !== null && draggedIdx !== index) setDragOverIdx(index);
  };
  const handleDrop = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    if (draggedIdx !== null && draggedIdx !== index) {
      const newOrder =[...kpiPrefs.order];
      const [removed] = newOrder.splice(draggedIdx, 1);
      newOrder.splice(index, 0, removed);
      setKpiPrefs((p: any) => ({ ...p, order: newOrder }));
    }
    setDraggedIdx(null); setDragOverIdx(null);
  };

  const toggleTop = (id: string) => {
    setKpiPrefs((p: any) => ({ ...p, top: p.top.includes(id) ? p.top.filter((x: string) => x !== id) : [...p.top, id] }));
  };

  return (
    <div className="right-kpi-panel" style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column" }}>
      <div className="panel-toolbar" style={{ display: "flex", justifyContent: "space-between" }}>
        <span className="panel-title">Live Stats</span>
        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <span style={{ fontSize: 9, color: "var(--text3)" }}>Show</span>
          <button className={cn("toggle-switch", showLiveStats && "toggle-switch--on")} onClick={() => setShowLiveStats(!showLiveStats)}>
            <span className="toggle-knob" />
          </button>
        </div>
      </div>

      {showLiveStats ? (
        <div style={{ overflowY: "auto", scrollbarWidth: "none", flex: 1 }}>
          {kpiPrefs.order.map((id: string, index: number) => {
            const data = kpiData[id];
            if (!data) return null;
            const isTop = kpiPrefs.top.includes(id);

            return (
              <div key={id} draggable
                onDragStart={(e) => handleDragStart(e, index)}
                onDragEnter={(e) => handleDragEnter(e, index)}
                onDragOver={e => e.preventDefault()}
                onDrop={(e) => handleDrop(e, index)}
                onDragEnd={() => { setDraggedIdx(null); setDragOverIdx(null); }}
                className="rkpi-row"
                style={{
                  opacity: draggedIdx === index ? 0.4 : 1,
                  borderTop: dragOverIdx === index && draggedIdx !== null && draggedIdx > index ? "2px solid var(--accent)" : undefined,
                  borderBottom: dragOverIdx === index && draggedIdx !== null && draggedIdx < index ? "2px solid var(--accent)" : "1px solid var(--border)",
                }}
              >
                <div style={{ cursor: "grab", padding: "2px 4px" }} title="Drag to reorder">
                  <GripVertical size={10} style={{ color: "var(--text3)" }} />
                </div>
                <Tooltip text="Show in Top Panel" align="left">
                  <button className={cn("overlay-check", isTop && "overlay-check--on")} style={{ width: 12, height: 12, marginRight: 6, borderRadius: 2 }} onClick={() => toggleTop(id)}>
                     {isTop && <Check size={8} />}
                  </button>
                </Tooltip>
                <span className="rkpi-label" style={{ flex: 1 }}>{data.label}</span>
                <span className={cn("rkpi-value", data.accent && "accent")}>{data.value}</span>
              </div>
            );
          })}
        </div>
      ) : (
        <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text3)", fontSize: 10, padding: 20, textAlign: "center" }}>
          Live stats paused to save compute.<br/>Toggle "Show" to resume.
        </div>
      )}
    </div>
  );
}

export const RightKpiPanel = React.memo(RightKpiPanelBase);
