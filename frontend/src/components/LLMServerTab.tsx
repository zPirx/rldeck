// frontend/src/components/LLMServerTab.tsx
//
// Dedicated LLM Server tab.
// Layout mirrors the old TUI ServerTab:
//   Top bar:    model selector | Start | Stop | Save config | status
//   Middle:     parameter table (left, scrollable) | command preview (right)
//   Bottom:     raw server stdout/stderr log (full width, scrolling terminal)
//
// Backend routes expected (return stubs until implemented):
//   GET  /api/llm/models           → ModelConfig[]
//   POST /api/llm/models/save      → { ok: true }          body: ModelConfig
//   GET  /api/llm/server/status    → { running, pid, uptime_s, error? }
//   POST /api/llm/server/start     → { pid }               body: { command, work_dir }
//   POST /api/llm/server/stop      → { ok: true }
//   GET  /api/llm/server/logs      → { lines: string[] }   (new lines since last poll)

import { usePersistentState } from "@/hooks/usePersistentState";
import { useServerLog } from "@/hooks/useServerLog";
import { useState, useEffect, useRef, useCallback } from "react";
import { Play, Square, Save, RefreshCw, Copy, Check, Wifi, WifiOff, AlertTriangle, Clock } from "lucide-react";
import { cn } from "@/lib/utils";

// ── Types ─────────────────────────────────────────────────────────────────────

interface ServerParam {
  default: string | number;
  description?: string;
}

interface ModelConfig {
  model_name:               string;
  adapter_id?:              string;
  toolset_file?:            string;
  server_executable_path?:  string;
  model_path?:              string;
  mmproj_path?:             string;
  server_command_template?: string;
  server_parameters?:       Record<string, ServerParam>;
  inference_parameters?:    Record<string, {
    default: number; min?: number; max?: number; description?: string;
  }>;
  capabilities?: string[];
}

type ServerState = "stopped" | "starting" | "running" | "error" | "unreachable";

interface ServerStatus {
  running:   boolean;
  pid:       number | null;
  uptime_s:  number | null;
  error?:    string;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatUptime(s: number | null): string {
  if (s === null) return "";
  if (s < 60)  return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
}

/** Render {template} with merged values from config + params */
function renderCommand(config: ModelConfig, params: Record<string, string>): string {
  if (!config.server_command_template) return "";
  const merged: Record<string, string> = {};
  // Pull top-level config keys first
  for (const [k, v] of Object.entries(config)) {
    if (typeof v === "string") merged[k] = v;
  }
  // Server params override
  Object.assign(merged, params);

  let cmd = config.server_command_template.replace(/\s+/g, " ").trim();
  cmd = cmd.replace(/\{(\w+)\}/g, (_, k) => merged[k] ?? `{${k}}`);

  const conda = params["conda_env"]?.trim();
  if (conda) cmd = `conda run -n ${conda} --no-capture-output ${cmd}`;
  return cmd;
}

// ── Status badge ───────────────────────────────────────────────────────────────

function StatusBadge({ state, pid, uptime, error }: {
  state: ServerState; pid: number | null; uptime: number | null; error?: string;
}) {
  const cfg: Record<ServerState, { dot: string; label: string; desc: string }> = {
    stopped:     { dot: "llm-dot--off",       label: "Offline",    desc: "Server is not running" },
    starting:    { dot: "llm-dot--starting",  label: "Starting…",  desc: "Launching llama.cpp process" },
    running:     { dot: "llm-dot--running",   label: "Online",     desc: pid ? `PID ${pid} · up ${formatUptime(uptime)}` : "Server is accepting requests" },
    error:       { dot: "llm-dot--error",     label: "Error",      desc: error ?? "Process exited unexpectedly" },
    unreachable: { dot: "llm-dot--error",     label: "Unreachable", desc: "Process running but not responding on port" },
  };
  const c = cfg[state];
  return (
    <div className="llm-status-badge" title={c.desc}>
      <span className={cn("llm-dot", c.dot)} />
      <span className="llm-status-label">{c.label}</span>
      {c.desc && <span className="llm-status-desc">{c.desc}</span>}
    </div>
  );
}

// ── Parameter table ────────────────────────────────────────────────────────────

function ParamTable({ params, schema, onChange }: {
  params:   Record<string, string>;
  schema:   Record<string, ServerParam>;
  onChange: (key: string, value: string) => void;
}) {
  const [editKey, setEditKey] = useState<string | null>(null);
  const [editVal, setEditVal] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const commit = useCallback(() => {
    if (editKey !== null) { onChange(editKey, editVal); setEditKey(null); }
  }, [editKey, editVal, onChange]);

  useEffect(() => {
    if (editKey && inputRef.current) inputRef.current.focus();
  }, [editKey]);

  return (
    <div className="llm-param-table">
      <div className="llm-param-head">
        <span>Parameter</span>
        <span>Value</span>
        <span>Description</span>
      </div>
      <div className="llm-param-body">
        {Object.entries(schema).map(([key, meta]) => {
          const isEditing = editKey === key;
          const val = params[key] ?? String(meta.default ?? "");
          return (
            <div
              key={key}
              className={cn("llm-param-row", isEditing && "llm-param-row--active")}
              onClick={() => { if (!isEditing) { setEditKey(key); setEditVal(val); } }}
            >
              <span className="llm-param-key">{key}</span>
              <span className="llm-param-val">
                {isEditing ? (
                  <input
                    ref={inputRef}
                    className="llm-param-input"
                    value={editVal}
                    onChange={e => setEditVal(e.target.value)}
                    onClick={e => e.stopPropagation()}
                    onBlur={commit}
                    onKeyDown={e => {
                      if (e.key === "Enter")  { commit(); }
                      if (e.key === "Escape") { setEditKey(null); }
                    }}
                  />
                ) : (
                  <span className={cn(val !== String(meta.default ?? "") && "llm-param-modified")}>
                    {val}
                  </span>
                )}
              </span>
              <span className="llm-param-desc">{meta.description ?? ""}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── Command preview ────────────────────────────────────────────────────────────

function CommandPreview({ command, workDir }: { command: string; workDir?: string }) {
  const [copied, setCopied] = useState(false);

  const copy = () => {
    navigator.clipboard.writeText(command);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  if (!command) {
    return (
      <div className="llm-cmd-empty">
        <span>Select a model to see the command preview</span>
      </div>
    );
  }

  // Split on " --" for readable display
  const parts = command.split(" --");

  return (
    <div className="llm-cmd-wrap">
      <div className="llm-cmd-header">
        <span className="llm-cmd-title">Command Preview</span>
        {workDir && (
          <span className="llm-cmd-workdir" title="Working directory">
            <Clock size={9} /> cd {workDir}
          </span>
        )}
        <button className="llm-copy-btn" onClick={copy} title="Copy full command">
          {copied ? <Check size={10} /> : <Copy size={10} />}
        </button>
      </div>
      <div className="llm-cmd-body">
        {parts.map((part, i) => (
          <div key={i} className={cn("llm-cmd-line", i > 0 && "llm-cmd-line--flag")}>
            {i === 0 ? part : `  --${part}`}
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Server log ─────────────────────────────────────────────────────────────────

function NumSpin({ value, onChange, min, max }: { value: number; onChange: (v: number) => void; min: number; max: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const clamp = (v: number) => Math.max(min, Math.min(max, v));
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => { e.preventDefault(); onChange(clamp(value + (e.deltaY < 0 ? 1 : -1))); };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [value]);
  const btn: React.CSSProperties = {
    background: "var(--surface3, var(--surface2))", border: "none", color: "var(--text2)",
    cursor: "pointer", width: 16, height: 16, fontSize: 11, lineHeight: "14px", padding: 0,
  };
  return (
    <span ref={ref} title="scroll to adjust"
      style={{ display: "inline-flex", alignItems: "center", border: "1px solid var(--border)",
               borderRadius: 3, background: "var(--surface2, var(--bg))", overflow: "hidden", height: 16 }}>
      <button style={btn} onClick={() => onChange(clamp(value - 1))}>-</button>
      <span style={{ minWidth: 20, textAlign: "center", color: "var(--text)", fontSize: 10, fontFamily: "var(--font-mono)" }}>{value}</span>
      <button style={btn} onClick={() => onChange(clamp(value + 1))}>+</button>
    </span>
  );
}

function ServerLog({ lines, onClear, height }: { lines: string[]; onClear: () => void; height: number }) {
  const [copied, setCopied]   = useState(false);
  const [autoScroll, setAutoScroll] = useState(true);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (autoScroll && logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [lines, autoScroll]);

  const copy = () => {
    navigator.clipboard.writeText(lines.join("\n"));
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const lineClass = (l: string) => {
    const lo = l.toLowerCase();
    if (lo.includes("error") || lo.includes("failed") || lo.includes("fatal")) return "log-line--error";
    if (lo.includes("warn"))  return "log-line--warn";
    if (lo.includes("cuda") || lo.includes("gpu") || lo.includes("layer")) return "log-line--gpu";
    if (l.startsWith("[system]")) return "log-line--system";
    return "";
  };

  return (
    <div className="llm-log-panel" style={{ height }}>
      <div className="llm-log-header">
        <span className="llm-log-title">Server Output</span>
        <span className="llm-log-count">{lines.length} lines</span>
        <label className="llm-log-autoscroll" title="Auto-scroll to bottom">
          <input type="checkbox" checked={autoScroll} onChange={e => setAutoScroll(e.target.checked)} />
          auto-scroll
        </label>
        <button className="llm-copy-btn" onClick={copy}>{copied ? <Check size={10} /> : <Copy size={10} />}</button>
        <button className="llm-copy-btn" onClick={onClear} title="Clear log">✕</button>
      </div>
      <div className="llm-log-body" ref={logRef}>
        {lines.length === 0 ? (
          <div className="llm-log-empty">No output yet — start the server to see logs here.</div>
        ) : (
          lines.map((l, i) => (
            <div key={i} className={cn("llm-log-line", lineClass(l))}>{l}</div>
          ))
        )}
      </div>
    </div>
  );
}

// ── Main LLMServerTab ──────────────────────────────────────────────────────────

export function LLMServerTab() {
  const [models, setModels]         = useState<ModelConfig[]>([]);
  const [lastModelName, setLastModelName] = usePersistentState("rldeck_llm_model", "");
  const [apLogRows, setApLogRows] = usePersistentState("rldeck_serverlog_rows", 8);
  const [apLogFont, setApLogFont] = usePersistentState("rldeck_serverlog_font", 9);
  const [llmEndpoint, setLlmEndpoint] = usePersistentState("llm_endpoint", "http://127.0.0.1:8080");
  const [config, setConfig]         = useState<ModelConfig | null>(null);
  const [params, setParams]         = useState<Record<string, string>>({});
  const [serverState, setServerState] = useState<ServerState>("stopped");
  const [serverStatus, setServerStatus] = useState<ServerStatus>({ running: false, pid: null, uptime_s: null });
  const [logLines, clearLog]        = useServerLog();
  const [loadingModels, setLoadingModels] = useState(false);
  const [saving, setSaving]         = useState(false);
  const [saveOk, setSaveOk]         = useState(false);
  const [logHeight, setLogHeight]   = useState(220);
  const pollRef = useRef<ReturnType<typeof setInterval>>();

  const startLogResize = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = logHeight;

    const onMove = (me: MouseEvent) => {
      const delta = startY - me.clientY;
      setLogHeight(Math.max(100, Math.min(startH + delta, window.innerHeight - 200)));
    };
    const onUp = () => {
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseup", onUp);
    };
    document.addEventListener("mousemove", onMove);
    document.addEventListener("mouseup", onUp);
  }, [logHeight]);

  // ── Derived ──────────────────────────────────────────────────────────────
  const command  = config ? renderCommand(config, params) : "";
  const workDir  = params["work_dir"]?.trim() || undefined;
  const isRunning = serverState === "running" || serverState === "starting";

  // ── Fetch models ──────────────────────────────────────────────────────────
  const fetchModels = useCallback(async () => {
    setLoadingModels(true);
    try {
      const data = await fetch("/api/llm/models").then(r => r.json()).catch(() => []);
      const list: ModelConfig[] = Array.isArray(data) ? data : [];
      setModels(list);
    } finally { setLoadingModels(false); }
  }, []);

  useEffect(() => { fetchModels(); }, []);

  const applyModel = (m: ModelConfig) => {
    setConfig(m);
    const p: Record<string, string> = {};
    for (const [k, v] of Object.entries(m.server_parameters ?? {})) {
      p[k] = String(v.default ?? "");
    }
    setParams(p);
  };
  // Restore the persisted model once BOTH the list and the saved name are present.
  // lastModelName hydrates async (server-backed) AFTER mount, so a [] effect races it.
  // Never persist a default here (that was the boot-clobber bug, patch 103).
  useEffect(() => {
    if (!models.length) return;
    const saved = models.find(m => m.model_name === lastModelName);
    if (saved) { if (saved.model_name !== config?.model_name) applyModel(saved); }
    else if (!config) applyModel(models[0]);
  }, [models, lastModelName]);

  // ── Poll server status ────────────────────────────────────────────────────
  useEffect(() => {
    const poll = async () => {
      try {
        const data: ServerStatus = await fetch("/api/llm/server/status").then(r => r.json());
        setServerStatus(data);
        if (data.running) {
          setServerState("running");
        } else if (data.error) {
          setServerState("error");
        } else {
          setServerState(prev => prev === "starting" ? "starting" : "stopped");
        }
      } catch {
        setServerState(prev => prev === "running" ? "unreachable" : prev);
      }
    };
    poll();
    pollRef.current = setInterval(poll, 3000);
    return () => clearInterval(pollRef.current);
  }, []);

  // ── Poll log lines when running ───────────────────────────────────────────


  // ── Actions ───────────────────────────────────────────────────────────────
  const startServer = async () => {
    if (!command) return;
    setServerState("starting");
    try {
      const res = await fetch("/api/llm/server/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ command, work_dir: workDir ?? "" }),
      }).then(r => r.json());
      if (res.pid) {
        setServerState("running");
        setServerStatus(s => ({ ...s, running: true, pid: res.pid }));
      } else {
        setServerState("error");
      }
    } catch (e) {
      setServerState("error");
    }
  };

  const stopServer = async () => {
    try {
      await fetch("/api/llm/server/stop", { method: "POST" });
      setServerState("stopped");
      setServerStatus(s => ({ ...s, running: false, pid: null }));
    } catch {}
  };

  const saveConfig = async () => {
    if (!config) return;
    setSaving(true);
    try {
      const updated = JSON.parse(JSON.stringify(config));
      for (const [k, v] of Object.entries(params)) {
        if (updated.server_parameters?.[k] !== undefined) {
          const n = Number(v);
          updated.server_parameters[k].default = isNaN(n) || v.trim() === "" ? v : n;
        }
      }
      await fetch("/api/llm/models/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updated),
      });
      setSaveOk(true);
      setTimeout(() => setSaveOk(false), 2000);
    } finally { setSaving(false); }
  };

  const paramChange = useCallback((key: string, value: string) => {
    setParams(p => ({ ...p, [key]: value }));
  }, []);

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="llm-tab">

      {/* ── Top bar ── */}
      <div className="llm-topbar">
        <span className="llm-topbar-label">Model</span>
        <select
          className="llm-model-select"
          value={config?.model_name ?? ""}
          onChange={e => { const m = models.find(x => x.model_name === e.target.value); if (m) { applyModel(m); setLastModelName(m.model_name); } }}
          disabled={isRunning}
        >
          {models.length === 0 && <option value="">No models found in workspace/models/</option>}
          {models.map(m => <option key={m.model_name} value={m.model_name}>{m.model_name}</option>)}
        </select>

        <button className="llm-icon-btn" onClick={fetchModels} disabled={loadingModels || isRunning} title="Rescan workspace/models/">
          <RefreshCw size={13} className={loadingModels ? "spin" : ""} />
        </button>

        <span className="llm-topbar-label" style={{ marginLeft: 8 }}>Endpoint</span>
        <input
          className="llm-model-select"
          style={{ minWidth: 170, fontSize: 11 }}
          value={llmEndpoint}
          onChange={e => setLlmEndpoint(e.target.value)}
          placeholder="http://127.0.0.1:8080"
          title="Autopilot LLM endpoint URL"
        />
        <div className="llm-topbar-divider" />

        <button
          className={cn("llm-action-btn llm-action-btn--start", isRunning && "llm-action-btn--disabled")}
          onClick={startServer}
          disabled={isRunning || !command}
          title={!command ? "Select a model first" : "Start llama.cpp server"}
        >
          <Play size={12} /> Start
        </button>

        <button
          className={cn("llm-action-btn llm-action-btn--stop", !isRunning && "llm-action-btn--disabled")}
          onClick={stopServer}
          disabled={!isRunning}
        >
          <Square size={12} /> Stop
        </button>

        <button
          className={cn("llm-action-btn", (saving || isRunning) && "llm-action-btn--disabled")}
          onClick={saveConfig}
          disabled={saving || isRunning || !config}
          title="Save current parameter values back to the YAML file"
        >
          {saveOk ? <><Check size={12} /> Saved</> : <><Save size={12} /> Save config</>}
        </button>

        <div className="llm-topbar-spacer" />

        <StatusBadge
          state={serverState}
          pid={serverStatus.pid}
          uptime={serverStatus.uptime_s}
          error={serverStatus.error}
        />
      </div>

      {/* ── Middle: param table + command preview ── */}
      <div className="llm-middle">
        <div className="llm-middle-left">
          {config?.server_parameters && Object.keys(config.server_parameters).length > 0 ? (
            <ParamTable
              params={params}
              schema={config.server_parameters}
              onChange={paramChange}
            />
          ) : (
            <div className="llm-param-empty">
              {models.length === 0
                ? "No model configs found. Add YAML files to workspace/models/"
                : "Select a model to edit its parameters."}
            </div>
          )}
        </div>

        <div className="llm-middle-right">
          <CommandPreview command={command} workDir={workDir} />
        </div>
      </div>

      {/* ── Bottom: server log ── */}
      <div className="resize-handle-h" onMouseDown={startLogResize} />
      <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "2px 8px", fontSize: 9, color: "var(--text3)", fontFamily: "var(--font-mono)" }}>
        <span>Autopilot log strip:</span>
        <label style={{ display: "flex", alignItems: "center", gap: 4 }}>rows
          <NumSpin value={apLogRows} min={3} max={40} onChange={setApLogRows} /></label>
        <label style={{ display: "flex", alignItems: "center", gap: 4 }}>font
          <NumSpin value={apLogFont} min={7} max={16} onChange={setApLogFont} /></label>
      </div>
      <ServerLog lines={logLines} onClear={clearLog} height={logHeight} />
    </div>
  );
}
