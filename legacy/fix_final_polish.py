import re, sys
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

def wr(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"  wrote  {path.relative_to(ROOT)}")

# ════════════════════════════════════════════════════════════════════════════
# 1. Update params.ts with `hasToggle` support
# ════════════════════════════════════════════════════════════════════════════
print("=== 1: params.ts ===")
params_file = SRC / "lib" / "params.ts"
params_text = params_file.read_text(encoding="utf-8")

if "hasToggle?:" not in params_text:
    params_text = params_text.replace("tooltip:       string;", "tooltip:       string;\n  hasToggle?:    boolean;")
    
params_text = params_text.replace(
    'path: "agent.hyperparameters.noisy_layers", label: "NoisyNets Layers", category: "Algorithm & Network", section: "exploration", games: ["*"], type: "number", handler: "patchYaml", step: 1, decimals: 0, min: 0, tooltip: "Number of noisy linear layers. Replaces epsilon.", tunable: true, ipcKey: "noisy_layers"',
    'path: "agent.hyperparameters.noisy_layers", label: "NoisyNets Layers", category: "Algorithm & Network", section: "exploration", games: ["*"], type: "number", handler: "patchYaml", step: 1, decimals: 0, min: 0, tooltip: "Number of noisy linear layers. Replaces epsilon.", tunable: true, ipcKey: "noisy_layers", hasToggle: true'
)
wr(params_file, params_text)

# ════════════════════════════════════════════════════════════════════════════
# 2. Update DynamicStudioSection.tsx to render the toggle
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 2: DynamicStudioSection.tsx ===")
wr(SRC / "components" / "studio" / "DynamicStudioSection.tsx", r'''import React, { useMemo } from "react";
import { PARAM_REGISTRY } from "@/lib/params";
import { StudioSection } from "./StudioSection";
import { StudioRowLabel, StudioFieldLabel } from "./StudioLabel";
import { WheelInput } from "./WheelInput";
import { useParamDispatcher } from "@/hooks/useParamDispatcher";
import type { StudioState } from "./useStudioState";
import { isDisabled } from "@/lib/compatibility";

export function DynamicStudioSection({
  category, icon, defaultOpen = true, accent = false, studioState, activeGame
}: {
  category: string; icon?: React.ReactNode; defaultOpen?: boolean; accent?: boolean;
  studioState: StudioState; activeGame: string;
}) {
  const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);

  const params = useMemo(() => {
    return PARAM_REGISTRY.filter(p => p.category === category && (p.games.includes("*") || p.games.includes(activeGame)));
  }, [category, activeGame]);

  if (params.length === 0) return null;

  const sections = useMemo(() => {
    const map = new Map<string, typeof params>();
    for (const p of params) {
      const s = p.section || "default";
      if (!map.has(s)) map.set(s, []);
      map.get(s)!.push(p);
    }
    return Array.from(map.entries());
  }, [params]);

  const renderInput = (p: typeof params[0]) => {
    const val = getValue(p.path);

    if (p.type === "perception_type") {
      const options = p.options ?? [];
      const current = val ?? options[0];
      return (
        <div className="studio-pill-group">
          {options.map(opt => (
            <button key={opt} className={`studio-pill ${current === opt ? "studio-pill--active" : ""}`} onClick={() => setValue(p.path, opt)}>
              {opt.includes("Image") ? "Grid Image (CNN)" : "Feature Vectors"}
            </button>
          ))}
        </div>
      );
    }

    if (p.type === "extractor" || p.type === "boolean") {
      const on = val === "true" || val === true;
      return (
        <button className={`toggle-switch ${on ? "toggle-switch--on" : ""}`} onClick={() => setValue(p.path, on ? "false" : "true")}>
          <span className="toggle-knob" />
        </button>
      );
    }

    if (p.type === "select") {
      return (
        <div className="studio-pill-group">
          {p.options?.map(opt => (
            <button key={opt} className={`studio-pill ${val === opt ? "studio-pill--active" : ""}`} onClick={() => setValue(p.path, opt)}>{opt}</button>
          ))}
        </div>
      );
    }

    return (
      <div onWheel={e => handleWheel(e as any, p.path)}>
        <WheelInput
          className="studio-input"
          value={val ?? ""}
          onValueChange={v => setValue(p.path, v)}
          step={p.step} shiftStep={p.shiftStep} ctrlShiftStep={p.ctrlShiftStep} decimals={p.decimals}
        />
      </div>
    );
  };

  return (
    <StudioSection title={category} icon={icon} defaultOpen={defaultOpen} accent={accent}>
      {sections.map(([secName, items]) => {
        const rows = items.filter(i => i.type === "boolean" || i.type === "select" || i.type === "perception_type" || i.type === "extractor");
        const grids = items.filter(i => i.type === "number" || i.type === "text");

        return (
          <React.Fragment key={secName}>
            {secName !== "default" && <div className="studio-subsection-label">{secName.replace(/_/g, " ")}</div>}

            {rows.map(p => {
              let disabled = isDisabled(p.path, studioState.config);
              let opacity = disabled ? 0.4 : 1;
              if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                disabled = true; opacity = 0.4;
              }
              return (
                <div key={p.path} className="studio-row" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                  <StudioRowLabel path={p.path} label={p.label} />
                  {renderInput(p)}
                </div>
              );
            })}

            {grids.length > 0 && (
              <div className={grids.length >= 3 ? "studio-grid-3" : "studio-grid-2"}>
                {grids.map(p => {
                  let disabled = isDisabled(p.path, studioState.config);
                  let opacity = disabled ? 0.4 : 1;
                  if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                    disabled = true; opacity = 0.4;
                  }
                  
                  const val = getValue(p.path);
                  const isZero = val === "0" || val === 0 || !val;

                  return (
                    <div key={p.path} className="studio-field" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                        <StudioFieldLabel path={p.path} label={p.label} />
                        {p.hasToggle && (
                          <button
                            className={`toggle-switch ${!isZero ? "toggle-switch--on" : ""}`}
                            onClick={() => setValue(p.path, isZero ? (p.step || 1) : 0)}
                            style={{ transform: "scale(0.7)", transformOrigin: "right", margin: 0 }}
                          >
                            <span className="toggle-knob" />
                          </button>
                        )}
                      </div>
                      <div style={{ opacity: p.hasToggle && isZero ? 0.4 : 1, pointerEvents: p.hasToggle && isZero ? "none" : "auto", transition: "opacity 0.2s" }}>
                        {renderInput(p)}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </React.Fragment>
        );
      })}
    </StudioSection>
  );
}
''')

# ════════════════════════════════════════════════════════════════════════════
# 3. Fix YamlEditor.tsx (Controlled Component + Monaco Stacking Bug Fix)
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 3: YamlEditor.tsx ===")
wr(SRC / "components" / "workshop" / "YamlEditor.tsx", r'''import { useEffect, useRef } from "react";
import Editor, { type OnMount } from "@monaco-editor/react";

interface YamlEditorProps {
  value?: string;
  onChange?: (val: string) => void;
  conflicts?: { field: string; message: string }[];
  jumpToKey?: string | null;
  presetName?: string | null;
}

export function YamlEditor({ value = "", onChange, conflicts = [], jumpToKey, presetName }: YamlEditorProps) {
  const editorRef = useRef<any>(null);
  const monacoRef = useRef<any>(null);
  const decsRef = useRef<string[]>([]);

  const handleMount: OnMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;
  };

  // Prevent decoration stacking on re-render
  useEffect(() => {
    if (!editorRef.current || !monacoRef.current) return;
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    const model = editor.getModel();
    if (!model) return;

    const newDecs = conflicts.map(c => {
      const key = c.field.split('.').pop() || "";
      const matches = model.findMatches(`^\\s*${key}\\s*:`, false, true, false, null, true);
      const line = matches.length > 0 ? matches[0].range.startLineNumber : 1;

      return {
        range: new monaco.Range(line, 1, line, 1),
        options: {
          isWholeLine: true,
          className: "conflict-line-highlight",
          glyphMarginClassName: "conflict-glyph",
          hoverMessage: { value: `**Conflict:** ${c.message}` }
        }
      };
    });

    // The Magic Fix: Pass the old IDs array so Monaco deletes them before applying the new ones
    decsRef.current = editor.deltaDecorations(decsRef.current, newDecs);
  }, [conflicts, value]); // Re-run when YAML text changes so decorations move with the text

  // Handle jump-to-key from the UI
  useEffect(() => {
    if (!editorRef.current || !jumpToKey) return;
    const editor = editorRef.current;
    const model = editor.getModel();
    if (!model) return;

    const key = jumpToKey.split('.').pop() || "";
    const matches = model.findMatches(`^\\s*${key}\\s*:`, false, true, false, null, true);
    if (matches.length > 0) {
      editor.revealLineInCenter(matches[0].range.startLineNumber);
    }
  }, [jumpToKey, value]);

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="flex items-center justify-between px-3 py-1.5 bg-bg border-b border-border shrink-0">
        <span className="text-[10px] font-mono text-accent truncate">
          {presetName ? `${presetName.split('/').pop()}` : "no file selected"}
        </span>
      </div>
      <div className="flex-1 min-h-0 relative">
        <Editor
          height="100%"
          language="yaml"
          theme="vs-dark"
          value={value}
          onChange={(v) => onChange?.(v ?? "")}
          onMount={handleMount}
          options={{
            fontSize: 13,
            fontFamily: "Fira Code, monospace",
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            lineNumbers: "on",
            renderLineHighlight: "line",
            tabSize: 2,
            wordWrap: "off",
            padding: { top: 12 },
            glyphMargin: true, // Required to show the ⚠ warning icons on the left
            overviewRulerBorder: false,
          }}
        />
      </div>
    </div>
  );
}
''')

print("\n============================================================")
print("Done! NoisyNets toggle added, Monaco bug fixed, and YamlEditor restored.")
print("============================================================")
