import React, { useState, useEffect, useCallback, useRef } from "react";
import {
  Search, RefreshCw, Trash2, ChevronRight, ChevronDown,
  Play, Plus, Save, GripVertical, Square, Zap, FolderPlus, Calendar,
  Copy, RotateCcw,
} from "lucide-react";
import { Save as SaveIcon, Pencil as PencilIcon } from "lucide-react";
import { usePersistentState } from "@/hooks/usePersistentState";
import { useModifiedPresets } from "@/hooks/useModifiedPresets";
import { useLastTrainedStack } from "@/hooks/useLastTrainedStack";
import { cn } from "@/lib/utils";
import { ConfirmDialog } from "../ConfirmDialog";
import { AddParamsOverlay } from "./AddParamsOverlay";
import { PARAM_REGISTRY, PARAM_MAP } from "@/lib/params";
import type { ParamDef } from "@/lib/params";
import { useParamDispatcher } from "@/hooks/useParamDispatcher";
import type { QuickParamGroup } from "@/hooks/useLayout";
import { extractValue } from "../studio/utils";
import type { StudioState } from "../studio/useStudioState";

// ── Helpers ───────────────────────────────────────────────────────────────

/** Extract the extractor key from a __extractor_KEY__ path */
function extractorKey(path: string): string {
  return path.replace(/^__extractor_/, "").replace(/__$/, "");
}

/** Read the current perception type from YAML (first entry in perception list) */
function readPerceptionType(yaml: string): string {
  const m = yaml.match(/perception[\s\S]*?\n\s*-\s*type:\s*["']?([\w.-]+)["']?/);
  return m ? m[1] : "CoreGrid-v1";
}

// ── WheelZone ─────────────────────────────────────────────────────────────
function WheelZone({ path, onWheel, children }: {
  path: string; onWheel: (e: WheelEvent) => void; children: React.ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const handler = (e: WheelEvent) => { e.preventDefault(); e.stopPropagation(); onWheel(e); };
    el.addEventListener("wheel", handler, { passive: false });
    return () => el.removeEventListener("wheel", handler);
  }, [onWheel]);
  return (
    <div ref={ref} style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", minWidth: 80, height: "100%" }}>
      {children}
    </div>
  );
}

// ── PresetManager ─────────────────────────────────────────────────────────
export function PresetManager({
  selectedPreset, onSelectPreset, onLoadPreset,
  onStartRun, onStopRun, onFinishRun, isRunning,
  width, onWidthChange,
  quickParamGroups, onQuickParamGroupsChange,
  qpHeight, onQpHeightChange,
  studioState,
  activeGame,
  trainingPreset,
}: {
  selectedPreset: string | null;
  onSelectPreset: (n: string) => void;
  onLoadPreset:   (n: string) => void;
  onStartRun:     () => void;
  onStopRun:      () => void;
  onFinishRun:    () => void;
  isRunning:      boolean;
  width:          number;
  onWidthChange:  (w: number) => void;
  quickParamGroups:           QuickParamGroup[];
  onQuickParamGroupsChange:   (g: QuickParamGroup[]) => void;
  qpHeight:       number;
  activeGame:     string;
  onQpHeightChange: (h: number) => void;
  studioState:    StudioState;
  activeGame:     string;
  trainingPreset: string | null;
}) {
  const [presets,           setPresets]           = useState<any[]>([]);
  const [filtered,          setFiltered]          = useState<any[]>([]);
  const [loadingPresets,    setLoadingPresets]     = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [search,            setSearch]            = usePersistentState("rldeck_pre_search", "");
  const [showDate,          setShowDate]          = usePersistentState<boolean>("rldeck_preset_show_date", true);
  const [editingPath,       setEditingPath]       = useState<string | null>(null);
  const [editingGroup,      setEditingGroup]      = useState<string | null>(null);
  const [editValue,         setEditValue]         = useState("");
  const [notification,      setNotification]      = useState<string | null>(null);
  const [showAddParams,     setShowAddParams]     = useState(false);
  const [saving,            setSaving]            = useState(false);
  const [presetSortKey,     setPresetSortKey]     = usePersistentState<"name"|"modified">("rldeck_pre_sortkey", "name");
  const [presetSortDir,     setPresetSortDir]     = usePersistentState<"asc"|"desc">("rldeck_pre_sortdir", "asc");

  const [dragState,     setDragState]     = useState<{type:"group"|"param"; gIdx:number; pIdx?:number}|null>(null);
  const [dragOverState, setDragOverState] = useState<{type:"group"|"param"; gIdx:number; pIdx?:number}|null>(null);

  const resizeDragging = useRef(false);
  const resizeStartX   = useRef(0);
  const resizeStartW   = useRef(width);
  const qpDragging     = useRef(false);
  const qpStartY       = useRef(0);
  const qpStartH       = useRef(qpHeight);

  const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);
  const { isModified, markModified, clearModified } = useModifiedPresets();
  const { top: lastTrainedTop, remove: removeLastTrained } = useLastTrainedStack();

  useEffect(() => {
    if (studioState.dirty && selectedPreset) markModified(selectedPreset);
  }, [studioState.dirty, selectedPreset, markModified]);

  const notify = (msg: string) => {
    setNotification(msg);
    setTimeout(() => setNotification(null), 1800);
  };

  // ── Preset list ────────────────────────────────────────────────────────
  const fetchPresets = useCallback(async () => {
    setLoadingPresets(true);
    try {
      const data = await fetch("/api/train/presets").then(r => r.json()).catch(() => []);
      const filtered = Array.isArray(data) ? data.filter((p: any) => p && p.name !== "ad_hoc_run") : [];
      setPresets(filtered);
    } finally { setTimeout(() => setLoadingPresets(false), 400); }
  }, []);

  useEffect(() => { fetchPresets(); }, [fetchPresets]);
  useEffect(() => {
    window.addEventListener("preset-saved", fetchPresets);
    return () => window.removeEventListener("preset-saved", fetchPresets);
  }, [fetchPresets]);

  useEffect(() => {
    let res = [...presets];
    if (search) res = res.filter(p => p.name.toLowerCase().includes(search.toLowerCase()));
    res.sort((a, b) => {
      const av = presetSortKey === "modified" ? (a.modified ?? "") : a.name;
      const bv = presetSortKey === "modified" ? (b.modified ?? "") : b.name;
      const cmp = av.localeCompare(bv);
      return presetSortDir === "asc" ? cmp : -cmp;
    });
    setFiltered(res);
  }, [presets, search, presetSortKey, presetSortDir]);

  const togglePresetSort = (key: "name"|"modified") => {
    if (presetSortKey === key) setPresetSortDir(d => d === "asc" ? "desc" : "asc");
    else { setPresetSortKey(key); setPresetSortDir("asc"); }
  };

  // ── Dispatcher: getValue ───────────────────────────────────────────────
  

  // ── Dispatcher: setValue ───────────────────────────────────────────────
  

  // ── Wheel scroll ───────────────────────────────────────────────────────
  

  // ── Preset CRUD ────────────────────────────────────────────────────────
  const handleDeletePreset = async () => {
    if (!selectedPreset) return;
    const res = await fetch(`/api/train/presets/${selectedPreset.split("/").map(encodeURIComponent).join("/")}`, { method: "DELETE" });
    if (res.ok) {
      clearModified(selectedPreset);
      removeLastTrained(selectedPreset);
      notify(`Deleted: ${selectedPreset}`);
      onSelectPreset("");
      fetchPresets();
    }
    setShowDeleteConfirm(false);
  };

  const handleManualSave = async () => {
    setSaving(true);
    await studioState.save();
    if (selectedPreset) clearModified(selectedPreset);
    notify("Preset Saved");
    window.dispatchEvent(new Event("preset-saved"));
    setTimeout(() => setSaving(false), 500);
  };

  // ── DND ────────────────────────────────────────────────────────────────
  const handleDragStart = (e: React.DragEvent, type: "group"|"param", gIdx: number, pIdx?: number) => {
    e.stopPropagation(); setDragState({ type, gIdx, pIdx });
  };
  const handleDragEnter = (e: React.DragEvent, type: "group"|"param", gIdx: number, pIdx?: number) => {
    e.preventDefault(); e.stopPropagation(); setDragOverState({ type, gIdx, pIdx });
  };
  const handleDrop = (e: React.DragEvent, type: "group"|"param", gIdx: number, pIdx?: number) => {
    e.preventDefault(); e.stopPropagation();
    if (!dragState) return;
    const ng = JSON.parse(JSON.stringify(quickParamGroups));
    if (dragState.type === "group" && type === "group") {
      const [r] = ng.splice(dragState.gIdx, 1);
      ng.splice(gIdx, 0, r);
    } else if (dragState.type === "param") {
      const path = ng[dragState.gIdx].paths.splice(dragState.pIdx!, 1)[0];
      if (type === "group") { ng[gIdx].paths.unshift(path); ng[gIdx].isOpen = true; }
      else                  { ng[gIdx].paths.splice(pIdx!, 0, path); ng[gIdx].isOpen = true; }
    }
    onQuickParamGroupsChange(ng);
    setDragState(null); setDragOverState(null);
  };
  const handleDragEnd = () => { setDragState(null); setDragOverState(null); };

  const toggleGroup = (gIdx: number) => {
    const ng = JSON.parse(JSON.stringify(quickParamGroups));
    ng[gIdx].isOpen = !ng[gIdx].isOpen;
    onQuickParamGroupsChange(ng);
  };
  const deleteGroup = (gIdx: number) => {
    const ng = JSON.parse(JSON.stringify(quickParamGroups));
    ng.splice(gIdx, 1);
    onQuickParamGroupsChange(ng);
  };
  const addFolder = () => {
    const id = "g_" + Date.now();
    onQuickParamGroupsChange([...quickParamGroups, { id, name: "New Folder", isOpen: true, paths: [] }]);
    setEditingGroup(id); setEditValue("New Folder");
  };

  // ── Resize handlers ────────────────────────────────────────────────────
  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!resizeDragging.current) return;
      onWidthChange(Math.min(900, Math.max(180, resizeStartW.current + (e.clientX - resizeStartX.current))));
    };
    const onUp = () => { resizeDragging.current = false; document.body.style.cursor = ""; };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, []);

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!qpDragging.current) return;
      onQpHeightChange(Math.min(800, Math.max(80, qpStartH.current + (qpStartY.current - e.clientY))));
    };
    const onUp = () => { qpDragging.current = false; document.body.style.cursor = ""; };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, []);

  // ── AddParams save handler ─────────────────────────────────────────────
  // New paths are routed into the group whose name matches their category,
  // or into the first group if no match. Deselected paths are removed.
  const allPinnedPaths = quickParamGroups.flatMap((g: QuickParamGroup) => g.paths);

  const handleAddParamsSave = (newPaths: string[]) => {
    const ng: QuickParamGroup[] = JSON.parse(JSON.stringify(quickParamGroups));
    const newSet  = new Set(newPaths);
    const already = new Set(ng.flatMap((g: QuickParamGroup) => g.paths));

    // Remove deselected paths from all groups
    for (const g of ng) g.paths = g.paths.filter((p: string) => newSet.has(p));

    // Add newly selected paths to the best-matching group (by category name)
    for (const path of newPaths) {
      if (already.has(path)) continue;
      const def  = PARAM_MAP[path];
      const cat  = def?.category ?? "";
      const dest = ng.find((g: QuickParamGroup) => g.name === cat)
                ?? ng.find((g: QuickParamGroup) => cat.toLowerCase().includes(g.name.toLowerCase()))
                ?? ng[0];
      if (dest) { dest.paths.push(path); dest.isOpen = true; }
      else ng.push({ id: "g_" + Date.now(), name: cat || "Parameters", isOpen: true, paths: [path] });
      already.add(path);
    }

    onQuickParamGroupsChange(ng);
  };

  const labelFor = (path: string) => PARAM_MAP[path]?.label ?? path.split(".").pop() ?? path;

  // ── Render a single param row control ─────────────────────────────────
  const renderControl = (path: string) => {
    const def = PARAM_MAP[path] as ParamDef | undefined;
    const val = getValue(path);

    // perception_type — dropdown of input modes
    if (def?.type === "perception_type") {
      const options = def.options ?? ["CoreGrid-v1", "GridAsImage-v1"];
      const current = val ?? options[0];
      const display = current.includes("Image") ? "Grid Image (CNN)" : "Feature Vectors";
      return (
        <select
          className="qp-input"
          value={current}
          onClick={e => e.stopPropagation()}
          onChange={e => { e.stopPropagation(); setValue(path, e.target.value); }}
          style={{ fontSize: 10, padding: "1px 2px", background: "var(--surface3)", border: "1px solid var(--border2)", borderRadius: 3 }}
        >
          <option value="CoreGrid-v1">Feature Vectors</option>
          <option value="GridAsImage-v1">Grid Image (CNN)</option>
        </select>
      );
    }

    // extractor toggle
    if (def?.type === "extractor") {
      const on = val === "true";
      return (
        <button
          className={cn("toggle-switch", on && "toggle-switch--on")}
          onClick={e => { e.stopPropagation(); setValue(path, on ? "false" : "true"); }}
          style={{ transform: "scale(0.85)", transformOrigin: "right" }}
        >
          <span className="toggle-knob" />
        </button>
      );
    }

    // select
    if (def?.type === "select") {
      const opts = def.options ?? [];
      return (
        <select
          className="qp-input"
          value={val ?? ""}
          onClick={e => e.stopPropagation()}
          onChange={e => { e.stopPropagation(); setValue(path, e.target.value); }}
          style={{ fontSize: 10, padding: "1px 2px", background: "var(--surface3)", border: "1px solid var(--border2)", borderRadius: 3 }}
        >
          {(val && !opts.includes(String(val)) ? [...opts, String(val)] : opts)
            .map((o: string) => <option key={o} value={o}>{o}</option>)}
        </select>
      );
    }

    // boolean
    if (def?.type === "boolean" || val === "true" || val === "false") {
      const on = val === "true" || val === true;
      return (
        <button
          className={cn("toggle-switch", on && "toggle-switch--on")}
          onClick={e => { e.stopPropagation(); setValue(path, on ? "false" : "true"); }}
          style={{ transform: "scale(0.85)", transformOrigin: "right" }}
        >
          <span className="toggle-knob" />
        </button>
      );
    }

    // number / text — inline edit
    if (editingPath === path) {
      return (
        <input
          className="qp-input" autoFocus value={editValue}
          onChange={e => setEditValue(e.target.value)}
          onBlur={() => { setValue(path, editValue); setEditingPath(null); }}
          onKeyDown={e => {
            if (e.key === "Enter")  { setValue(path, editValue); setEditingPath(null); }
            if (e.key === "Escape") { setEditingPath(null); }
          }}
        />
      );
    }

    return (
      <span
        className="qp-value"
        onClick={() => { setEditingPath(path); setEditValue(String(val ?? "")); }}
      >
        {val ?? "—"}
      </span>
    );
  };

  // ── JSX ────────────────────────────────────────────────────────────────
  return (
    <div className="preset-manager" style={{ width }}>
      {notification && <div className="preset-notification">{notification}</div>}

      {/* Search toolbar */}
      <div className="preset-toolbar">
        <Search size={11} className="preset-search-icon" />
        <input className="preset-search-input" value={search} onChange={e => setSearch(e.target.value)} placeholder="Search..." />
        <button className="icon-btn" onClick={fetchPresets} disabled={loadingPresets}>
          <RefreshCw size={12} className={loadingPresets ? "spin" : ""} />
        </button>
      </div>

      {/* Preset table */}
      <div className="preset-table-wrap">
        <table className="preset-table">
          <thead>
            <tr>
              <th className="pt-th pt-th--name" onClick={() => togglePresetSort("name")} style={{ cursor: "pointer", userSelect: "none" }}>
                Preset {presetSortKey === "name" ? (presetSortDir === "asc" ? "↑" : "↓") : ""}
              </th>
              {showDate && (
                <th className="pt-th pt-th--date" onClick={() => togglePresetSort("modified")} style={{ cursor: "pointer", userSelect: "none", width: "130px" }}>
                  Modified {presetSortKey === "modified" ? (presetSortDir === "asc" ? "↑" : "↓") : ""}
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {filtered.map(p => {
              const modified  = isModified(p.name);
              const training  = trainingPreset === p.name;
              const lastTrain = lastTrainedTop === p.name && !training;
              return (
              <tr
                key={p.name}
                className={cn(
                  "pt-tr",
                  selectedPreset === p.name && "pt-tr--selected",
                  training  && "pt-tr--training",
                  lastTrain && "pt-tr--last-trained",
                )}
                onClick={() => onSelectPreset(p.name)}
                onDoubleClick={() => onLoadPreset(p.name)}
              >
                <td className="pt-td pt-td--name" title={p.name}>
                  {modified
                    ? <PencilIcon size={11} style={{ color: "var(--orange)", marginRight: 4, flexShrink: 0 }} />
                    : <SaveIcon   size={11} style={{ color: "var(--text3)",  marginRight: 4, flexShrink: 0 }} />}
                  {p.name.split("/").pop()}
                </td>
                {showDate && (
                  <td className="pt-td pt-td--date">{p.modified ? p.modified.slice(0, 19) : ""}</td>
                )}
              </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Actions bar */}
      <div className="preset-actions">
        <button
          className={cn("icon-btn", !showDate && "icon-btn--muted")}
          onClick={() => setShowDate(v => !v)}
          title={showDate ? "Hide date column" : "Show date column"}
        >
          <Calendar size={11} />
        </button>
        <div style={{ flex: 1 }} />
        <button
          className="preset-action-btn"
          title="Save preset"
          disabled={!selectedPreset || !isModified(selectedPreset)}
          onClick={handleManualSave}
        >
          <Save size={11} /> Save
        </button>
        <button
          className="preset-action-btn"
          title="Duplicate preset"
          disabled={!selectedPreset}
          onClick={async () => {
            if (!selectedPreset) return;
            const base = selectedPreset.split("/").pop() ?? selectedPreset;
            const newName = selectedPreset.replace(base, `${base}_copy`);
            const ok = await studioState.duplicate(newName);
            if (ok) { notify(`Duplicated as ${newName.split("/").pop()}`); fetchPresets(); }
          }}
        >
          <Copy size={11} /> Duplicate
        </button>
        <button
          className="preset-action-btn"
          title="Revert unsaved changes"
          disabled={!selectedPreset || !isModified(selectedPreset)}
          onClick={() => { studioState.revert(); if (selectedPreset) clearModified(selectedPreset); }}
        >
          <RotateCcw size={11} /> Revert
        </button>
        <button
          className="preset-action-btn preset-action-btn--danger"
          title="Delete preset"
          onClick={() => setShowDeleteConfirm(true)}
          disabled={!selectedPreset}
        >
          <Trash2 size={11} />
        </button>
      </div>

      {/* QP resize handle */}
      <div
        className="qp-resize-handle"
        onMouseDown={e => {
          qpDragging.current = true;
          qpStartY.current   = e.clientY;
          qpStartH.current   = qpHeight;
          document.body.style.cursor = "ns-resize";
        }}
      >
        <GripVertical size={12} style={{ transform: "rotate(90deg)", color: "var(--text3)" }} />
      </div>

      {/* Quick Params */}
      <div className="preset-quick-params" style={{ height: qpHeight, overflowY: "auto" }}>
        <div className="preset-section-header">
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span className="preset-section-title">Quick Parameters</span>
            {studioState.dirty && (
              <button
                className="icon-btn"
                style={{ padding: "0 4px", width: "auto", height: 18, color: "var(--accent)", borderColor: "var(--accent)", background: "var(--accent-dim)" }}
                onClick={handleManualSave}
              >
                {saving ? <RefreshCw size={10} className="spin" /> : <Save size={10} />}
              </button>
            )}
          </div>
          <div style={{ display: "flex", gap: 4 }}>
            <button className="preset-action-btn" style={{ padding: "2px 4px", fontSize: 9 }} onClick={addFolder} title="New Folder">
              <FolderPlus size={10} />
            </button>
            <button className="preset-action-btn" style={{ padding: "2px 6px", fontSize: 9 }} onClick={() => setShowAddParams(true)} title="Add Parameters">
              <Plus size={10} /> Add
            </button>
          </div>
        </div>

        {quickParamGroups.map((group: QuickParamGroup, gIdx: number) => (
          <div key={group.id} className="qp-folder">
            {/* Folder header */}
            <div
              className="qp-folder-header"
              draggable
              onDragStart={e => handleDragStart(e, "group", gIdx)}
              onDragEnter={e => handleDragEnter(e, "group", gIdx)}
              onDragOver={e => e.preventDefault()}
              onDrop={e => handleDrop(e, "group", gIdx)}
              onDragEnd={handleDragEnd}
              style={{
                borderTop:    dragOverState?.type === "group" && dragOverState.gIdx === gIdx && (dragState?.gIdx ?? 0) > gIdx  ? "2px solid var(--accent)" : "",
                borderBottom: dragOverState?.type === "group" && dragOverState.gIdx === gIdx && (dragState?.gIdx ?? 0) < gIdx  ? "2px solid var(--accent)" : "",
                opacity:      dragState?.type === "group" && dragState.gIdx === gIdx ? 0.4 : 1,
              }}
            >
              <GripVertical size={10} className="qp-folder-drag" />
              <button className="icon-btn" style={{ border: "none", padding: 0, width: 14, height: 14 }} onClick={() => toggleGroup(gIdx)}>
                {group.isOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              </button>
              {editingGroup === group.id ? (
                <input
                  className="qp-folder-name-input" autoFocus value={editValue}
                  onChange={e => setEditValue(e.target.value)}
                  onBlur={() => {
                    const ng = JSON.parse(JSON.stringify(quickParamGroups));
                    ng[gIdx].name = editValue;
                    onQuickParamGroupsChange(ng);
                    setEditingGroup(null);
                  }}
                  onKeyDown={e => {
                    if (e.key === "Enter")  e.currentTarget.blur();
                    if (e.key === "Escape") setEditingGroup(null);
                  }}
                />
              ) : (
                <span className="qp-folder-name" onDoubleClick={() => { setEditingGroup(group.id); setEditValue(group.name); }}>
                  {group.name}
                </span>
              )}
              <button className="icon-btn" style={{ border: "none", width: 16, height: 16 }} onClick={() => deleteGroup(gIdx)}>
                <Trash2 size={10} />
              </button>
            </div>

            {/* Param rows */}
            {group.isOpen && group.paths.map((path: string, pIdx: number) => (
              <div
                key={path} className="qp-row"
                draggable
                onDragStart={e => handleDragStart(e, "param", gIdx, pIdx)}
                onDragEnter={e => handleDragEnter(e, "param", gIdx, pIdx)}
                onDragOver={e => e.preventDefault()}
                onDrop={e => handleDrop(e, "param", gIdx, pIdx)}
                onDragEnd={handleDragEnd}
                style={{
                  borderTop:    dragOverState?.type === "param" && dragOverState.gIdx === gIdx && dragOverState.pIdx === pIdx && (dragState?.gIdx !== gIdx || (dragState?.pIdx ?? 0) > pIdx) ? "2px solid var(--accent)" : "",
                  borderBottom: dragOverState?.type === "param" && dragOverState.gIdx === gIdx && dragOverState.pIdx === pIdx && (dragState?.gIdx !== gIdx || (dragState?.pIdx ?? 0) < pIdx) ? "2px solid var(--accent)" : "",
                  opacity:      dragState?.type === "param" && dragState.gIdx === gIdx && dragState.pIdx === pIdx ? 0.4 : 1,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 6, flex: 1, minWidth: 0 }}>
                  <div style={{ cursor: "grab", display: "flex", padding: "2px 0" }} onClick={e => e.stopPropagation()}>
                    <GripVertical size={10} style={{ color: "var(--text3)" }} />
                  </div>
                  <span
                    className="qp-label"
                    title={PARAM_MAP[path]?.tooltip}
                    style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
                  >
                    {labelFor(path)}
                  </span>
                </div>
                <WheelZone path={path} onWheel={e => handleWheel(e, path)}>
                  {renderControl(path)}
                </WheelZone>
              </div>
            ))}
          </div>
        ))}
      </div>

      {/* Launch buttons */}
      <div className="preset-launch-group">
        <button
          className={cn("preset-launch-btn", (isRunning || !selectedPreset) && "preset-launch-btn--disabled")}
          onClick={onStartRun}
          disabled={isRunning || !selectedPreset}
        >
          <Play size={12} /> {isRunning ? "Training..." : "Start Run"}
        </button>
        <div className="preset-stop-row">
          <button className="preset-stop-btn preset-stop-btn--finish"    onClick={onFinishRun} disabled={!isRunning}><Square size={11} /> Finish</button>
          <button className="preset-stop-btn preset-stop-btn--interrupt" onClick={onStopRun}   disabled={!isRunning}><Zap    size={11} /> Interrupt</button>
        </div>
      </div>

      {/* Resize handle */}
      <div
        className="preset-resize-handle"
        onMouseDown={e => {
          resizeDragging.current = true;
          resizeStartX.current   = e.clientX;
          resizeStartW.current   = width;
          document.body.style.cursor = "ew-resize";
        }}
      />

      {showDeleteConfirm && (
        <ConfirmDialog
          message={`Delete "${selectedPreset}"?`}
          confirmLabel="Delete" variant="danger"
          onConfirm={handleDeletePreset}
          onCancel={() => setShowDeleteConfirm(false)}
        />
      )}

      {showAddParams && (
        <AddParamsOverlay
          catalog={PARAM_REGISTRY.filter(p => p.games.includes("*") || p.games.includes(activeGame))}
          pinnedPaths={allPinnedPaths}
          onSave={handleAddParamsSave}
          onClose={() => setShowAddParams(false)}
        />
      )}
    </div>
  );
}
