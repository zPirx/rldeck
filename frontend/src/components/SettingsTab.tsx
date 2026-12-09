// frontend/src/components/SettingsTab.tsx
//
// Single scrollable settings list.
// Left nav = anchor shortcuts only (no sub-tabs).
// Search bar filters all rows inline.
// Sections: Output | Application | UI Style | Renderer | Debug
// No CSS in this file — all styles in index.css.

import { useState, useRef, useCallback, useEffect } from "react";
import { Search, Save, Check, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";

// ── Option catalogs ────────────────────────────────────────────────────────────

const VIDEO_RESOLUTIONS = [
  { value: "Original", label: "Original (Grid × 16px)" },
  { value: "160x160",  label: "160 × 160" },
  { value: "320x320",  label: "320 × 320" },
  { value: "480x480",  label: "480 × 480" },
  { value: "640x640",  label: "640 × 640" },
  { value: "800x800",  label: "800 × 800" },
];

const RENDERER_STYLES = [
  { value: "classic",          label: "Classic" },
  { value: "jungle",           label: "Jungle" },
  { value: "cyberpunk",        label: "Cyberpunk" },
  { value: "fire_ice",         label: "Fire & Ice" },
  { value: "retro",            label: "Retro" },
  { value: "ocean",            label: "Ocean" },
  { value: "8_bit",            label: "8-Bit" },
  { value: "grayscale",        label: "Grayscale" },
];

const RENDERER_PARTICLES = [
  { value: "none",             label: "None" },
  { value: "simple_particles", label: "Simple Particles" },
];

const RENDERER_PULSES = [
  { value: "none",             label: "None" },
  { value: "complementary",    label: "Complementary" },
  { value: "traveling",        label: "Traveling" },
];

const POPUP_OPTIONS = [
  { value: "all",             label: "Show all notifications" },
  { value: "warnings_errors", label: "Warnings & errors only" },
  { value: "errors_only",     label: "Errors only" },
  { value: "none",            label: "Disabled" },
];

// ── Primitive row components ───────────────────────────────────────────────────

function Row({ label, hint, search, children }: {
  label: string; hint?: string; search: string; children: React.ReactNode;
}) {
  if (search) {
    const text = `${label} ${hint ?? ""}`.toLowerCase();
    if (!text.includes(search.toLowerCase())) return null;
  }
  return (
    <div className="st-row">
      <div className="st-row-label">
        <span className="st-row-name">{label}</span>
        {hint && <span className="st-row-hint">{hint}</span>}
      </div>
      <div className="st-row-control">{children}</div>
    </div>
  );
}

function Toggle({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return (
    <button className={cn("toggle-switch", value && "toggle-switch--on")} onClick={() => onChange(!value)}>
      <span className="toggle-knob" />
    </button>
  );
}

function StSelect({ value, onChange, options }: {
  value: string; onChange: (v: string) => void; options: { value: string; label: string }[];
}) {
  return (
    <select className="st-select" value={value || ""} onChange={e => onChange(e.target.value)}>
      {options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );
}

function NumInput({ value, onChange, min = 1, disabled }: {
  value: number; onChange: (v: number) => void; min?: number; disabled?: boolean;
}) {
  const val = value ?? min;
  return (
    <div className={cn("st-num-wrap", disabled && "st-num-wrap--disabled")}>
      <button className="st-num-btn" onClick={() => !disabled && onChange(Math.max(min, val - (val >= 1000 ? 100 : val >= 100 ? 50 : 10)))} disabled={disabled}>−</button>
      <input
        className="st-num-input"
        type="number"
        value={val}
        disabled={disabled}
        onChange={e => onChange(Math.max(min, parseInt(e.target.value) || min))}
      />
      <button className="st-num-btn" onClick={() => !disabled && onChange(val + (val >= 1000 ? 100 : val >= 100 ? 50 : 10))} disabled={disabled}>+</button>
    </div>
  );
}

function Sep({ id, title }: { id: string; title: string }) {
  return <div className="st-section-sep" id={`st-${id}`}>{title}</div>;
}

const SECTIONS = [
  { id: "output",   label: "Output",      icon: "📁" },
  { id: "identity", label: "Identity",    icon: "👤" },
  { id: "app",      label: "Hardware", icon: "⚙" },
  { id: "ui",       label: "UI Style",    icon: "◈" },
  { id: "renderer", label: "Renderer",    icon: "🎨" },
    { id: "notifications", label: "Notifications",  icon: "🔔" },
{ id: "debug",    label: "Debug",       icon: "🔧" },
];

// ── Main SettingsTab ───────────────────────────────────────────────────────────


// ── Sound / Notification system ────────────────────────────────────────────────

const SOUND_LEVELS = [
  { id: "0", label: "Training",  color: "#4ade80", description: "Run lifecycle events" },
  { id: "1", label: "Autopilot", color: "#60a5fa", description: "AI agent activity" },
  { id: "2", label: "System",    color: "#fbbf24", description: "Connectivity events" },
  { id: "3", label: "Critical",  color: "#f87171", description: "Errors and failures" },
];

const SOUND_EVENTS: { id: string; level: string; label: string; description: string }[] = [
  { id: "run_started",         level: "0", label: "Run started",              description: "A training run has begun" },
  { id: "run_finished",        level: "0", label: "Run finished",             description: "Training completed or was stopped" },
  { id: "checkpoint_saved",    level: "0", label: "Checkpoint saved",         description: "Model weights saved to disk" },
  { id: "score_milestone",     level: "0", label: "Score milestone",          description: "Agent hit a configured score threshold" },
  { id: "new_highscore_run",   level: "0", label: "New run high score",       description: "Best score in current run surpassed" },
  { id: "new_highscore_all",   level: "0", label: "New all-time high score",  description: "Best score across all runs surpassed" },
  { id: "ap_tool_called",      level: "1", label: "Tool executed",            description: "Autopilot called a tool" },
  { id: "ap_goal_completed",   level: "1", label: "Goal completed",           description: "Autopilot reached its objective" },
  { id: "ap_confirm_required", level: "1", label: "Confirmation required",    description: "Autopilot needs your approval" },
  { id: "ap_run_deleted",      level: "1", label: "Run deleted by autopilot", description: "Autopilot deleted a training run" },
  { id: "ws_connected",        level: "2", label: "WebSocket connected",      description: "Metrics stream established" },
  { id: "ws_disconnected",     level: "2", label: "WebSocket lost",           description: "Metrics stream interrupted" },
  { id: "llm_online",          level: "2", label: "LLM server online",        description: "Local inference server started" },
  { id: "llm_offline",         level: "2", label: "LLM server offline",       description: "Local inference server stopped" },
  { id: "backend_reconnected", level: "2", label: "Backend reconnected",      description: "API connection restored" },
  { id: "backend_lost",        level: "3", label: "Backend connection lost",  description: "Cannot reach the API server" },
  { id: "trainer_crash",       level: "3", label: "Trainer process crashed",  description: "Training subprocess exited unexpectedly" },
  { id: "disk_warning",        level: "3", label: "Disk space low",           description: "Output folder drive is nearly full" },
];

let _audioCtx: AudioContext | null = null;
function getAudioCtx(): AudioContext {
  if (!_audioCtx) _audioCtx = new AudioContext();
  return _audioCtx;
}

async function playSoundWithGain(apiPath: string, volume: number, normalize: boolean) {
  if (!apiPath) return;
  try {
    const ctx = getAudioCtx();
    const resp = await fetch(apiPath);
    if (!resp.ok) return;
    const arrayBuffer = await resp.arrayBuffer();
    const audioBuffer = await ctx.decodeAudioData(arrayBuffer);
    const source = ctx.createBufferSource();
    source.buffer = audioBuffer;
    const gain = ctx.createGain();
    if (normalize) {
      let peak = 0;
      for (let c = 0; c < audioBuffer.numberOfChannels; c++) {
        const data = audioBuffer.getChannelData(c);
        for (let i = 0; i < data.length; i++) peak = Math.max(peak, Math.abs(data[i]));
      }
      gain.gain.value = (peak > 0 ? 1 / peak : 1) * volume;
    } else {
      gain.gain.value = volume;
    }
    source.connect(gain);
    gain.connect(ctx.destination);
    source.start(0);
  } catch (e) {
    console.warn("Sound playback failed:", e);
  }
}

function NotificationsSection({ s, set }: { s: Record<string, any>; set: (p: Record<string, any>) => void }) {
  const [soundFiles, setSoundFiles]       = useState<{ name: string; api_path: string; size_kb: number }[]>([]);
  const [selectedEvent, setSelectedEvent] = useState<string | null>(null);
  const [openLevels, setOpenLevels]       = useState<Record<string, boolean>>({ "0": true });
  const [urlInput, setUrlInput]           = useState("");
  const [uploading, setUploading]         = useState(false);
  const fileInputRef                      = useRef<HTMLInputElement>(null);

  const soundLevels: Record<string, any> = s.sound_levels  ?? {};
  const soundEvents: Record<string, any> = s.sound_events  ?? {};
  const masterEnabled: boolean           = s.sound_master_enabled ?? false;
  const masterVolume: number             = s.sound_master_volume  ?? 0.8;

  const fetchSounds = async () => {
    try {
      const d = await fetch("/api/sounds").then(r => r.json());
      setSoundFiles(d.files ?? []);
    } catch {}
  };

  useEffect(() => { fetchSounds(); }, []);

  const updateLevel = (lid: string, patch: Record<string, any>) =>
    set({ sound_levels: { ...soundLevels, [lid]: { ...(soundLevels[lid] ?? {}), ...patch } } });

  const updateEvent = (eid: string, patch: Record<string, any>) =>
    set({ sound_events: { ...soundEvents, [eid]: { ...(soundEvents[eid] ?? {}), ...patch } } });

  const clearEventOverride = (eid: string) => {
    const next = { ...soundEvents };
    delete next[eid];
    set({ sound_events: next });
  };

  const getEffective = (eid: string, lid: string) => ({
    file:      (soundEvents[eid]?.file)      ?? (soundLevels[lid]?.file ?? ""),
    volume:    (soundEvents[eid]?.volume)    ?? masterVolume,
    normalize: (soundEvents[eid]?.normalize) ?? false,
  });

  const testSound    = (eid: string, lid: string) => { const e = getEffective(eid, lid); if (!e.file) { alert("No sound assigned."); return; } playSoundWithGain(e.file, e.volume, e.normalize); };
  const testLevel    = (lid: string) => { const f = soundLevels[lid]?.file ?? ""; if (!f) { alert("No level default sound set."); return; } playSoundWithGain(f, masterVolume, false); };

  const handleUpload = async (file: File) => {
    setUploading(true);
    try {
      const form = new FormData(); form.append("file", file);
      const res = await fetch("/api/sounds/upload", { method: "POST", body: form });
      if (res.ok) await fetchSounds();
      else { const d = await res.json(); alert(`Upload failed: ${d.detail}`); }
    } finally { setUploading(false); }
  };

  const handleDownload = async () => {
    if (!urlInput.trim()) return;
    setUploading(true);
    try {
      const res = await fetch("/api/sounds/download", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: urlInput.trim() }),
      });
      if (res.ok) { await fetchSounds(); setUrlInput(""); }
      else { const d = await res.json(); alert(`Download failed: ${d.detail}`); }
    } finally { setUploading(false); }
  };

  const handleDelete = async (name: string) => {
    if (!confirm(`Delete sound "${name}"?`)) return;
    await fetch(`/api/sounds/${encodeURIComponent(name)}`, { method: "DELETE" });
    await fetchSounds();
  };

  const selDef   = SOUND_EVENTS.find(e => e.id === selectedEvent);
  const selData  = selectedEvent ? (soundEvents[selectedEvent] ?? {}) : null;
  const hasOvr   = selectedEvent ? !!soundEvents[selectedEvent]?.file : false;
  const lvColor  = selDef ? (SOUND_LEVELS.find(l => l.id === selDef.level)?.color ?? "#888") : "#888";
  const soundOpts = [{ value: "", label: "— Use level default —" }, ...soundFiles.map(f => ({ value: f.api_path, label: f.name }))];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 0 }}>

      {/* Master */}
      <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "10px 0 8px", borderBottom: "1px solid var(--border)" }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: "var(--text2)" }}>Master</span>
        <button className={cn("toggle-switch", masterEnabled && "toggle-switch--on")} onClick={() => set({ sound_master_enabled: !masterEnabled })}>
          <span className="toggle-knob" />
        </button>
        <span style={{ fontSize: 10, color: "var(--text3)" }}>Volume</span>
        <input type="range" min={0} max={1} step={0.05} value={masterVolume}
          style={{ width: 90, accentColor: "var(--accent)" }}
          onChange={e => set({ sound_master_volume: parseFloat(e.target.value) })} />
        <span style={{ fontSize: 10, color: "var(--text3)", minWidth: 28 }}>{Math.round(masterVolume * 100)}%</span>
      </div>

      {/* Two-panel layout */}
      <div style={{ display: "flex", gap: 0, minHeight: 360 }}>

        {/* Left: accordion */}
        <div style={{ width: 250, flexShrink: 0, borderRight: "1px solid var(--border)", overflowY: "auto" }}>
          {SOUND_LEVELS.map(level => {
            const lv     = soundLevels[level.id] ?? {};
            const isOpen = openLevels[level.id] ?? false;
            const evs    = SOUND_EVENTS.filter(e => e.level === level.id);
            return (
              <div key={level.id}>
                {/* Level header */}
                <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "7px 10px", cursor: "pointer",
                    background: isOpen ? "var(--surface2)" : "transparent", borderBottom: "1px solid var(--border)", userSelect: "none" }}
                  onClick={() => setOpenLevels(p => ({ ...p, [level.id]: !p[level.id] }))}>
                  <span style={{ color: level.color, fontSize: 8 }}>●</span>
                  <span style={{ fontSize: 11, fontWeight: 600, color: "var(--text1)", flex: 1 }}>{level.label}</span>
                  <button style={{ background: "none", border: "none", cursor: "pointer", fontSize: 9, color: "var(--text3)", padding: "0 2px" }}
                    onClick={e => { e.stopPropagation(); testLevel(level.id); }} title="Test level sound">▶</button>
                  <span style={{ fontSize: 9, color: "var(--text3)" }}>{isOpen ? "▴" : "▾"}</span>
                </div>

                {/* Level default selector */}
                {isOpen && (
                  <div style={{ padding: "5px 10px", background: "var(--surface2)", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 6 }}>
                    <span style={{ fontSize: 9, color: "var(--text3)", whiteSpace: "nowrap" }}>Default:</span>
                    <select className="st-select" style={{ fontSize: 9, flex: 1, minWidth: 0 }}
                      value={lv.file ?? ""}
                      onChange={e => updateLevel(level.id, { file: e.target.value })}>
                      <option value="">— None —</option>
                      {soundFiles.map(f => <option key={f.api_path} value={f.api_path}>{f.name}</option>)}
                    </select>
                    <button className={cn("toggle-switch", (lv.enabled ?? true) && "toggle-switch--on")}
                      style={{ transform: "scale(0.75)", flexShrink: 0 }}
                      onClick={() => updateLevel(level.id, { enabled: !(lv.enabled ?? true) })}
                      title="Enable/disable level">
                      <span className="toggle-knob" />
                    </button>
                  </div>
                )}

                {/* Events */}
                {isOpen && evs.map(ev => {
                  const ovr   = !!soundEvents[ev.id]?.file;
                  const isSel = selectedEvent === ev.id;
                  return (
                    <div key={ev.id} style={{ display: "flex", alignItems: "center", gap: 6,
                        padding: "5px 10px 5px 20px", cursor: "pointer",
                        background: isSel ? "var(--accent-dim)" : "transparent",
                        borderBottom: "1px solid var(--border)" }}
                      onClick={() => setSelectedEvent(isSel ? null : ev.id)}>
                      <span style={{ flex: 1, fontSize: 10, color: "var(--text2)" }}>{ev.label}</span>
                      {ovr && <span style={{ fontSize: 9, color: "var(--accent)" }} title="Custom override">✦</span>}
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>

        {/* Right: detail */}
        <div style={{ flex: 1, padding: "12px 16px", overflowY: "auto" }}>
          {!selectedEvent ? (
            <div style={{ color: "var(--text3)", fontSize: 11, paddingTop: 40, textAlign: "center" }}>
              Select an event to configure its sound
            </div>
          ) : selDef && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                  <span style={{ width: 8, height: 8, borderRadius: "50%", background: lvColor, display: "inline-block" }} />
                  <span style={{ fontSize: 13, fontWeight: 700, color: "var(--text1)" }}>{selDef.label}</span>
                  <span style={{ fontSize: 9, color: "var(--text3)" }}>
                    {SOUND_LEVELS.find(l => l.id === selDef.level)?.label} · Level {selDef.level}
                  </span>
                </div>
                <div style={{ fontSize: 10, color: "var(--text3)" }}>{selDef.description}</div>
              </div>

              {/* Sound picker */}
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <span style={{ fontSize: 10, fontWeight: 600, color: "var(--text2)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Sound</span>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span style={{ fontSize: 10, color: "var(--text3)", minWidth: 56 }}>{hasOvr ? "Override:" : "Inherited:"}</span>
                  <select className="st-select" style={{ flex: 1, fontSize: 10 }}
                    value={selData?.file ?? ""}
                    onChange={e => e.target.value ? updateEvent(selectedEvent, { file: e.target.value }) : clearEventOverride(selectedEvent)}>
                    {soundOpts.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                  {hasOvr && (
                    <button className="st-btn" style={{ fontSize: 9, padding: "2px 6px" }}
                      onClick={() => clearEventOverride(selectedEvent)}>✕ Reset</button>
                  )}
                </div>
              </div>

              {/* Volume */}
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <span style={{ fontSize: 10, fontWeight: 600, color: "var(--text2)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Volume</span>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <input type="range" min={0} max={1} step={0.05}
                    value={selData?.volume ?? masterVolume}
                    style={{ width: 140, accentColor: "var(--accent)" }}
                    onChange={e => updateEvent(selectedEvent, { volume: parseFloat(e.target.value) })} />
                  <span style={{ fontSize: 10, color: "var(--text3)", minWidth: 28 }}>
                    {Math.round((selData?.volume ?? masterVolume) * 100)}%
                  </span>
                  {selData?.volume !== undefined && (
                    <button className="st-btn" style={{ fontSize: 9, padding: "2px 6px" }}
                      onClick={() => { const n = { ...soundEvents[selectedEvent] }; delete n.volume; set({ sound_events: { ...soundEvents, [selectedEvent]: n } }); }}>
                      ✕
                    </button>
                  )}
                </div>
              </div>

              {/* Normalize */}
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ fontSize: 10, fontWeight: 600, color: "var(--text2)", textTransform: "uppercase", letterSpacing: "0.06em", minWidth: 80 }}>Normalize</span>
                <button className={cn("toggle-switch", (selData?.normalize ?? false) && "toggle-switch--on")}
                  style={{ transform: "scale(0.85)" }}
                  onClick={() => updateEvent(selectedEvent, { normalize: !(selData?.normalize ?? false) })}>
                  <span className="toggle-knob" />
                </button>
                <span style={{ fontSize: 9, color: "var(--text3)" }}>Peak normalize at playback</span>
              </div>

              {/* Test */}
              <button className="st-btn"
                style={{ fontSize: 11, padding: "5px 16px", background: "var(--accent-dim)", borderColor: "var(--accent)", color: "var(--accent)", width: "fit-content" }}
                onClick={() => testSound(selectedEvent, selDef.level)}>
                ▶ Test sound
              </button>

              {/* Show in bar */}
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ fontSize: 10, fontWeight: 600, color: "var(--text2)", textTransform: "uppercase", letterSpacing: "0.06em", minWidth: 80 }}>Notify bar</span>
                <button className={cn("toggle-switch", (selData?.show_in_bar ?? true) && "toggle-switch--on")}
                  style={{ transform: "scale(0.85)" }}
                  onClick={() => updateEvent(selectedEvent, { show_in_bar: !(selData?.show_in_bar ?? true) })}>
                  <span className="toggle-knob" />
                </button>
                <span style={{ fontSize: 9, color: "var(--text3)" }}>Show in bottom notification bar</span>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Soundbase */}
      <div style={{ borderTop: "1px solid var(--border)", paddingTop: 12, marginTop: 4 }}>
        <div style={{ fontSize: 10, fontWeight: 600, color: "var(--text2)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 8 }}>
          Soundbase — data/user_config/sounds/
        </div>
        <div style={{ display: "flex", gap: 8, marginBottom: 8, flexWrap: "wrap" }}>
          <input ref={fileInputRef} type="file" accept=".mp3,.wav,.ogg,.m4a,.flac" style={{ display: "none" }}
            onChange={e => { const f = e.target.files?.[0]; if (f) handleUpload(f); e.target.value = ""; }} />
          <button className="st-btn" style={{ fontSize: 10, padding: "4px 10px" }}
            onClick={() => fileInputRef.current?.click()} disabled={uploading}>
            {uploading ? "⟳ Uploading…" : "＋ Add from disk"}
          </button>
          <input className="st-input" style={{ flex: 1, minWidth: 180, fontSize: 10 }}
            placeholder="https://example.com/sound.wav"
            value={urlInput} onChange={e => setUrlInput(e.target.value)}
            onKeyDown={e => e.key === "Enter" && handleDownload()} />
          <button className="st-btn" style={{ fontSize: 10, padding: "4px 10px" }}
            onClick={handleDownload} disabled={uploading || !urlInput.trim()}>↓ Download</button>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 2, maxHeight: 140, overflowY: "auto" }}>
          {soundFiles.length === 0 && (
            <div style={{ fontSize: 10, color: "var(--text3)", fontStyle: "italic" }}>No sounds yet. Add files above.</div>
          )}
          {soundFiles.map(f => (
            <div key={f.name} style={{ display: "flex", alignItems: "center", gap: 8, padding: "3px 6px", background: "var(--surface2)", borderRadius: 3 }}>
              <span style={{ flex: 1, fontSize: 10, color: "var(--text2)" }}>{f.name}</span>
              <span style={{ fontSize: 9, color: "var(--text3)" }}>{f.size_kb}kb</span>
              <button style={{ background: "none", border: "none", cursor: "pointer", fontSize: 10, color: "var(--text3)", padding: 0 }}
                onClick={() => playSoundWithGain(f.api_path, masterVolume, false)} title="Preview">▶</button>
              <button style={{ background: "none", border: "none", cursor: "pointer", fontSize: 10, color: "var(--danger)", padding: 0 }}
                onClick={() => handleDelete(f.name)} title="Delete">✕</button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function SettingsTab() {
  const [s, setS] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [saved, setSaved] = useState(false);
  const [layouts, setLayouts] = useState<string[]>([]);
  const [gpu, setGpu] = useState<{ on: boolean; hint: string } | null>(null);
  useEffect(() => {
    fetch("/api/train/status").then(r => r.json()).then(d => setGpu(d.gpu ?? null)).catch(() => {});
  }, []);
  const contentRef = useRef<HTMLDivElement>(null);

  // Fetch settings from Python backend (ui_config.json)
  useEffect(() => {
    fetch("/api/settings").then(r => r.json()).then(data => {
      setS(data);
      setLoading(false);
    }).catch(() => setLoading(false));

    fetch("/api/layouts").then(r => r.json()).then(d => setLayouts(Object.keys(d))).catch(() => {});
  }, []);

  const dirty = useRef<Record<string, any>>({});
  const set = useCallback((patch: Record<string, any>) => {
    Object.assign(dirty.current, patch);
    setS(prev => ({ ...prev, ...patch }));
  }, []);

  const scrollTo = (id: string) => {
    const el = document.getElementById(`st-${id}`);
    if (el && contentRef.current) {
      contentRef.current.scrollTo({ top: el.offsetTop - 8, behavior: "smooth" });
    }
  };

  const handleSave = async () => {
    // PUT only the keys edited here (deltas); the backend deep-merges, so a Save
    // never reverts a key another panel changed since this tab mounted.
    const delta = { ...dirty.current };
    if (!Object.keys(delta).length) { setSaved(true); setTimeout(() => setSaved(false), 2000); return; }
    try {
      await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(delta),
      });
      dirty.current = {};
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      console.error("Failed to save settings", e);
    }
  };

  const q = search;

  if (loading) {
    return <div className="p-8 text-[var(--text3)] flex items-center gap-2 font-mono text-xs"><RefreshCw className="spin" size={14}/> Loading settings...</div>;
  }

  return (
    <div className="settings-page">

      {/* ── Left nav ── */}
      <div className="settings-nav">
        <div className="settings-nav-title">Settings</div>

        <div className="st-search-wrap">
          <Search size={10} className="st-search-icon" />
          <input
            className="st-search"
            placeholder="Filter…"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
          {search && <button className="st-search-clear" onClick={() => setSearch("")}>×</button>}
        </div>

        <div className="settings-nav-items">
          {SECTIONS.map(sec => (
            <button key={sec.id} className="settings-nav-item" onClick={() => scrollTo(sec.id)}>
              <span className="settings-nav-icon">{sec.icon}</span>
              <span>{sec.label}</span>
            </button>
          ))}
        </div>

        <div style={{ flex: 1 }} />

        <button className={cn("settings-save-btn", saved && "settings-save-btn--saved")} onClick={handleSave}>
          {saved ? <><Check size={12} /> Saved</> : <><Save size={12} /> Save All</>}
        </button>
      </div>

      {/* ── Single scrollable list ── */}
      <div className="settings-content" ref={contentRef}>
        <div className="st-list">

          {/* ══ OUTPUT ══════════════════════════════════════════════════════ */}
          <Sep id="output" title="Output & Data" />

          <Row label="Video resolution" hint="Resolution of saved MP4 files (best-of and interval videos)" search={q}>
            <StSelect value={s.output_resolution_str} onChange={v => set({ output_resolution_str: v })} options={VIDEO_RESOLUTIONS} />
          </Row>

          <Row label="Save best-of videos" hint="Saves a highlight video of the highest-scoring episode at run end" search={q}>
            <Toggle value={s.save_final_videos} onChange={v => set({ save_final_videos: v })} />
          </Row>

          <Row label="Save interval snapshot videos" hint="Saves a video every N episodes during training" search={q}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <Toggle value={s.save_interim_videos} onChange={v => set({ save_interim_videos: v })} />
              <NumInput
                value={s.video_interval}
                onChange={v => set({ video_interval: v })}
                disabled={!s.save_interim_videos}
              />
              <span className="st-unit">eps</span>
            </div>
          </Row>

          <Row label="Save final checkpoint" hint="Saves model weights at the end of a completed run" search={q}>
            <Toggle value={s.save_final_checkpoint} onChange={v => set({ save_final_checkpoint: v })} />
          </Row>

          <Row label="Save interim checkpoints" hint="Saves model weights every N episodes during training" search={q}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <Toggle value={s.save_interim_checkpoints} onChange={v => set({ save_interim_checkpoints: v })} />
              <NumInput
                value={s.checkpoint_interval_episodes}
                onChange={v => set({ checkpoint_interval_episodes: v })}
                disabled={!s.save_interim_checkpoints}
              />
              <span className="st-unit">eps</span>
            </div>
          </Row>

          <Row label="Save interim run summaries" hint="Saves a JSON run summary every N episodes" search={q}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <Toggle value={s.save_interim_summaries} onChange={v => set({ save_interim_summaries: v })} />
              <NumInput
                value={s.summary_log_interval_episodes}
                onChange={v => set({ summary_log_interval_episodes: v })}
                disabled={!s.save_interim_summaries}
              />
              <span className="st-unit">eps</span>
            </div>
          </Row>

          <Row label="Overwrite outputs on resume" hint="If off, resuming a run creates a new folder instead of overwriting" search={q}>
            <Toggle value={s.overwrite_on_resume} onChange={v => set({ overwrite_on_resume: v })} />
          </Row>

          <Row label="Delete run folder on interrupt" hint="Automatically cleans up the output folder when a run is manually stopped" search={q}>
            <Toggle value={s.delete_on_interrupt} onChange={v => set({ delete_on_interrupt: v })} />
          </Row>

          {/* ══ APPLICATION ══════════════════════════════════════════════════ */}
          <Sep id="identity" title="Identity" />

          <Row label="User ID" hint="Used to tag your runs in the metadata database" search={q}>
            <input
              className="st-input"
              value={s.user_id || ""}
              onChange={e => set({ user_id: e.target.value })}
              placeholder="user1"
            />
          </Row>
          <Row label="Agent Name" hint="The name your autopilot goes by - shown in the chat header, and the agent refers to itself by it. Internally it's still 'autopilot'." search={q}>
            <input
              className="st-input"
              value={s.agent_name ?? "Alice"}
              onChange={e => set({ agent_name: e.target.value })}
              placeholder="Alice"
            />
          </Row>


          <Sep id="app" title="Hardware" />
          <Row label="GPU Training" hint={gpu && !gpu.on ? gpu.hint : "Set at start with ./run_deck.sh --gpu; each preset picks cpu, gpu or auto in its device field"} search={q}>
            <span className="st-input" title={gpu?.hint || ""}>{gpu ? (gpu.on ? "on" : "off - start with ./run_deck.sh --gpu") : "..."}</span>
          </Row>

          <Row label="Mixed Precision (FP16)" hint="Reduces VRAM usage and speeds up training on modern GPUs" search={q}>
            <Toggle value={s.enable_mixed_precision} onChange={v => set({ enable_mixed_precision: v })} />
          </Row>

          {/* ══ UI STYLE ══════════════════════════════════════════════════════ */}
          <Sep id="ui" title="UI Style" />

          <Row label="Startup Layout" hint="Automatically loads this layout when opening the app in a new tab" search={q}>
            <StSelect
              value={s.startup_layout}
              onChange={v => set({ startup_layout: v })}
              options={[{ value: "", label: "Last Session (Default)" }, ...layouts.map(l => ({ value: l, label: l }))]}
            />
          </Row>

          <Row label="Auto-switch to live session" hint="Automatically jump to the live dashboard when a run starts" search={q}>
            <Toggle value={s.auto_switch_to_live_session} onChange={v => set({ auto_switch_to_live_session: v })} />
          </Row>

          <Row label="Enable Event Log" hint="Show UI events like run starts, deletions, and preset loads in the gallery" search={q}>
            <Toggle value={s.enable_event_log} onChange={v => set({ enable_event_log: v })} />
          </Row>

          <Row label="Reset everything" hint="Resets layout AND all settings on this page to factory defaults" search={q}>
            <button className="st-btn st-btn--danger"
              onClick={() => {
                if (confirm("Reset all layout and settings to defaults?")) {
                  localStorage.removeItem("rldeck_layout_v2");
                  localStorage.clear();
                  window.location.reload();
                }
              }}>
              Reset all
            </button>
          </Row>

          {/* ══ RENDERER ═════════════════════════════════════════════════ */}
          <Sep id="renderer" title="Game Renderer" />

          <Row label="Theme" hint="Visual style of the game board and snake" search={q}>
            <StSelect value={s.snake_style} onChange={v => set({ snake_style: v })} options={RENDERER_STYLES} />
          </Row>

          <Row label="Particle Effect" hint="Particle effect displayed while the snake moves" search={q}>
            <StSelect value={s.particle_effect} onChange={v => set({ particle_effect: v })} options={RENDERER_PARTICLES} />
          </Row>

          <Row label="Body Pulse Effect" hint="Pulsing animation applied to the snake body segments" search={q}>
            <StSelect value={s.pulse_effect} onChange={v => set({ pulse_effect: v })} options={RENDERER_PULSES} />
          </Row>


          {/* ══ NOTIFICATIONS ════════════════════════════════════════════ */}
          <Sep id="notifications" title="Notifications & Sounds" />

          {!search && (
            <div style={{ padding: "8px 0 4px" }}>
              <NotificationsSection s={s} set={set} />
            </div>
          )}

          {/* ══ DEBUG ══════════════════════════════════════════════════════ */}
          <Sep id="debug" title="Debug" />

          <Row label="Popup verbosity" hint="Controls which notification toasts appear in the UI" search={q}>
            <StSelect value={s.popup_verbosity} onChange={v => set({ popup_verbosity: v })} options={POPUP_OPTIONS} />
          </Row>

          <Row label="Filter TensorFlow startup noise" hint="Suppresses TF boot messages in the training log terminal" search={q}>
            <Toggle value={s.filter_tf_noise} onChange={v => set({ filter_tf_noise: v })} />
          </Row>

          <Row label="Filter IPC messages from log" hint="Hides internal JSON IPC heartbeat messages in the training log" search={q}>
            <Toggle value={s.filter_ipc_from_log} onChange={v => set({ filter_ipc_from_log: v })} />
          </Row>

          {/* bottom padding */}
          <div style={{ height: 40 }} />
        </div>
      </div>
    </div>
  );
}
