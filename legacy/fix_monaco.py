import sys
from pathlib import Path

def find_root():
    p = Path.cwd()
    for _ in range(8):
        if (p / "frontend" / "src").exists(): return p
        p = p.parent
    return None

ROOT = find_root()
if not ROOT:
    print("ERROR: cannot find rldeck root"); sys.exit(1)
SRC = ROOT / "frontend" / "src"

# 1. Overwrite PresetStudio.tsx entirely to guarantee correct props
ps_file = SRC / "components" / "studio" / "PresetStudio.tsx"
ps_text = r'''import React, { useState, useRef, useCallback } from "react";
import { Save, Zap, Square, AlertTriangle, Copy, RotateCcw, Grid3x3, Eye, Brain, Timer } from "lucide-react";
import { cn } from "@/lib/utils";
import { useStudioState } from "./useStudioState";
import { ConflictBadge } from "./ConflictBadge";
import { YamlEditor } from "../workshop/YamlEditor";
import { DynamicStudioSection } from "./DynamicStudioSection";
import { getConflicts, detectYamlConflicts } from "@/lib/compatibility";
import type { StudioState } from "./useStudioState";

interface Props {
  selectedPreset: string | null;
  studioState: StudioState;
  isRunning: boolean;
  activeGame: string;
  onStartRun: (overrides?: Record<string, any>) => void;
  onStopRun: () => void;
}

export function PresetStudio({ selectedPreset, studioState, isRunning, activeGame, onStartRun, onStopRun }: Props) {
  const { yaml, setYaml, config, parseError, dirty, lastPatchedKey, save, duplicate, autofix, revert } = studioState;
  const [splitPos, setSplitPos] = useState(55);
  const [saving, setSaving] = useState(false);
  const [duplicating, setDupl] = useState(false);
  const draggingRef = useRef(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const compatConflicts = getConflicts(config);
  const yamlConflicts = detectYamlConflicts({});
  const allConflicts = [...compatConflicts.map(c => ({ field: c.field, message: c.reason })), ...yamlConflicts];

  const startDrag = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    draggingRef.current = true;
    const onMove = (m: MouseEvent) => {
      if (!draggingRef.current || !containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      setSplitPos(Math.max(25, Math.min(75, ((m.clientX - rect.left) / rect.width) * 100)));
    };
    const onUp = () => { draggingRef.current = false; window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); document.body.style.cursor = ""; };
    document.body.style.cursor = "ew-resize";
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  }, []);

  const handleSave = async () => { setSaving(true); await save(); setTimeout(() => setSaving(false), 800); window.dispatchEvent(new Event("preset-saved")); };
  const handleDuplicate = async () => { if (!selectedPreset) return; const base = selectedPreset.split("/").pop() ?? selectedPreset; const newName = selectedPreset.replace(base, `${base}_copy`); setDupl(true); const ok = await duplicate(newName); setDupl(false); if (ok) window.dispatchEvent(new Event("runs-changed")); };

  if (!selectedPreset) return <div className="studio-empty"><div className="studio-empty-icon">🛠️</div><div className="studio-empty-text">Select a preset to open the Studio</div></div>;

  return (
    <div className="preset-studio" ref={containerRef}>
      <div className="studio-split">
        <div className="studio-gui-panel" style={{ width: `${splitPos}%` }}>
          <div className="studio-gui-scroll">
            {parseError && <div className="studio-parse-error"><AlertTriangle size={12} /> YAML parse error — {parseError}</div>}
            
            <DynamicStudioSection category="Game & Environment" icon={<Grid3x3 size={12}/>} studioState={studioState} activeGame={activeGame} />
            <DynamicStudioSection category="Perception" icon={<Eye size={12}/>} studioState={studioState} activeGame={activeGame} />
            <DynamicStudioSection category="Algorithm & Network" icon={<Brain size={12}/>} accent studioState={studioState} activeGame={activeGame} />
            <DynamicStudioSection category="Training Budget" icon={<Timer size={12}/>} studioState={studioState} activeGame={activeGame} />
          </div>
        </div>
        
        <div className="studio-divider" onMouseDown={startDrag} />
        
        <div className="studio-yaml-panel" style={{ width: `${100 - splitPos}%` }}>
          {dirty && <div className="studio-yaml-dirty-banner"><span className="studio-dirty-dot" /> unsaved changes</div>}
          <div className="studio-yaml-body" style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
            <YamlEditor 
              value={yaml} 
              onChange={setYaml} 
              conflicts={allConflicts} 
              jumpToKey={lastPatchedKey} 
              presetName={selectedPreset} 
            />
          </div>
        </div>
      </div>
      
      <div className="studio-bottom-bar">
        <ConflictBadge conflicts={compatConflicts} onAutofix={autofix} />
        <div style={{ flex: 1 }} />
        <span className="studio-preset-name">{selectedPreset.split("/").pop()}</span>
        <button className="studio-btn studio-btn--ghost" onClick={handleDuplicate} disabled={duplicating}><Copy size={11} /> {duplicating ? "Copying…" : "Duplicate"}</button>
        <button className="studio-btn studio-btn--ghost" onClick={revert} disabled={!dirty}><RotateCcw size={11} /> Revert</button>
        <button className={cn("studio-btn studio-btn--ghost", saving && "studio-btn--saving")} onClick={handleSave} disabled={!dirty}><Save size={11} /> {saving ? "Saved!" : "Save"}</button>
        {isRunning ? <button className="studio-btn studio-btn--stop" onClick={onStopRun}><Square size={11} /> Stop</button> : <button className="studio-btn studio-btn--start" onClick={() => onStartRun()} disabled={!selectedPreset}><Zap size={11} /> Start Run →</button>}
      </div>
    </div>
  );
}
'''
ps_file.write_text(ps_text, encoding="utf-8")
print("  Overwrote PresetStudio.tsx (Forced YamlEditor props)")

print("Done! Editor should instantly render your preset.")
