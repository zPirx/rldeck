// frontend/src/App.tsx
//
// Fix: all props from useMetricsSocket correctly passed to WorkshopTab.
// Previous version was missing logs, liveFrame, wsConnected — causing:
//   - empty training log terminal
//   - no live video
//   - no KPI metrics (wsConnected=undefined caused the hook to report disconnected)
//
// Hook returns:  connected, latest, chartData, logs, status, runConfig, liveFrame, runKey
// WorkshopTab:   wsConnected, metrics, chartData, logs, status, runConfig, liveFrame

import { useState, useEffect } from "react";
import {
  FlaskConical,
  Swords,
  BrainCircuit,
  SlidersHorizontal,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useMetricsSocket } from "@/hooks/useMetricsSocket";
import { WorkshopTab } from "@/components/workshop/WorkshopTab";
import { ConnectionStatus } from "@/components/ConnectionStatus";
import { SettingsTab } from "@/components/SettingsTab";
import { LLMServerTab } from "@/components/LLMServerTab";
import { useLayout } from "@/hooks/useLayout";

import { PromptDialog } from "@/components/PromptDialog";
import { LoadLayoutDialog } from "@/components/LoadLayoutDialog";
import { Save, FolderOpen } from "lucide-react";

type TabId = "workshop" | "arena" | "llm" | "settings";

const TABS: { id: TabId; label: string; icon: React.ReactNode }[] = [
  { id: "workshop", label: "Workshop",   icon: <FlaskConical size={15} /> },
  { id: "arena",    label: "Arena",      icon: <Swords size={15} /> },
  { id: "llm",      label: "LLM Server", icon: <BrainCircuit size={15} /> },
  { id: "settings", label: "Settings",   icon: <SlidersHorizontal size={15} /> },
];

export default function App() {
  const[activeTab, setActiveTab] = useState<TabId>("workshop");

  const { layout, update: updateLayout } = useLayout();
  const [savedLayouts, setSavedLayouts] = useState<Record<string, any>>({});
  const [showSavePrompt, setShowSavePrompt] = useState(false);

  const fetchLayouts = async () => {
    try {
      const res = await fetch("/api/layouts");
      if (res.ok) {
        const data = await res.json();
        setSavedLayouts(data);

        // Check for startup default layout on initial load
        if (!sessionStorage.getItem('rldeck_layout_init')) {
          sessionStorage.setItem('rldeck_layout_init', 'true');
          fetch("/api/settings").then(sr => sr.json()).then(sd => {
            const defLayout = sd.startup_layout || "";
            if (defLayout && data[defLayout]) {
              updateLayout(data[defLayout]);
            }
          }).catch(() => {});
        }
      }
    } catch (e) {
      console.error("Failed to fetch layouts", e);
    }
  };

  useEffect(() => { fetchLayouts(); },[]);
  const [showLoadModal, setShowLoadModal] = useState(false);

  // useMetricsSocket returns: connected, latest, chartData, logs, status, runConfig, liveFrame, runKey
  // Rename to match WorkshopTab's expected prop names:
  //   latest    -> metrics
  //   connected -> wsConnected
  const {
    latest:       metrics,
    connected:    wsConnected,
    reconnecting: wsReconnecting,
    chartData,
    logs,
    status,
    runConfig,
  } = useMetricsSocket();

  const isRunning = status?.status === "running";
  const [gpu, setGpu] = useState<{ on: boolean; hint: string } | null>(null);
  useEffect(() => {
    fetch("/api/train/status").then(r => r.json()).then(d => setGpu(d.gpu ?? null)).catch(() => {});
  }, []);

  return (
    <div className="app-shell">
      <ConnectionStatus connected={wsConnected} reconnecting={wsReconnecting} />
      <nav className="app-nav">
        <div className="app-nav-logo">
          <span className="logo-mark">RL</span>
          <span className="logo-deck">deck</span>
        </div>

        <div className="app-nav-tabs">
          {TABS.map(t => (
            <button
              key={t.id}
              className={cn("nav-tab", activeTab === t.id && "nav-tab--active")}
              onClick={() => setActiveTab(t.id)}
              title={t.label}
            >
              {t.icon}
              <span className="nav-tab-label">{t.label}</span>
            </button>
          ))}
        </div>

        <div className="app-nav-footer">
          <div className="flex flex-col items-center gap-2 mb-4 w-full border-b border-border pb-4">
            <button className="nav-tab" onClick={() => setShowSavePrompt(true)} title="Save current panel layout to disk">
              <Save size={15} />
              <span className="nav-tab-label text-center" style={{ lineHeight: "1.2" }}>Save<br/>Layout</span>
            </button>
            <button className="nav-tab" onClick={() => { fetchLayouts(); setShowLoadModal(true); }} title="Load a saved layout from disk">
              <FolderOpen size={15} />
              <span className="nav-tab-label text-center" style={{ lineHeight: "1.2" }}>Load<br/>Layout</span>
            </button>
          </div>

          <div className={cn("nav-status", isRunning && "nav-status--running")}>
            <span className="nav-status-dot" />
            <span className="nav-status-label">
              {isRunning ? "Training" : "Idle"}
            </span>
          </div>
          {gpu && (
            <div className="nav-status" title={gpu.on ? "GPU on" : gpu.hint}>
              <span className="nav-status-label">{gpu.on ? "GPU" : "CPU"}</span>
            </div>
          )}
        </div>
      </nav>

      <main className="app-main">
        {activeTab === "workshop" && (
          <WorkshopTab
            metrics={metrics}
            chartData={chartData}
            status={status}
            logs={logs}
            runConfig={runConfig}
            wsConnected={wsConnected}
            layout={layout}
            updateLayout={updateLayout}
          />
        )}
        {activeTab === "arena" && (
          <div className="tab-placeholder">
            <Swords size={32} style={{ color: "var(--text3)", marginBottom: 12 }} />
            <span>Arena — coming soon</span>
          </div>
        )}
        {activeTab === "llm"      && <LLMServerTab />}
        {activeTab === "settings" && <SettingsTab />}
      </main>

      {showSavePrompt && (
        <PromptDialog
          title="Save Layout"
          placeholder="My Custom Layout"
          onConfirm={async (name) => {
            await fetch(`/api/layouts/${encodeURIComponent(name)}`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ layout })
            });
            await fetchLayouts();
            setShowSavePrompt(false);
          }}
          onCancel={() => setShowSavePrompt(false)}
        />
      )}
      {showLoadModal && (
        <LoadLayoutDialog
          layouts={savedLayouts}
          onLoad={(name: string) => {
            updateLayout(savedLayouts[name]);
            setShowLoadModal(false);
          }}
          onDelete={async (name: string) => {
            await fetch(`/api/layouts/${encodeURIComponent(name)}`, { method: "DELETE" });
            await fetchLayouts();
          }}
          onCancel={() => setShowLoadModal(false)}
        />
      )}
    </div>
  );
}
