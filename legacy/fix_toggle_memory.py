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

DS_FILE = ROOT / "frontend" / "src" / "components" / "studio" / "DynamicStudioSection.tsx"

CONTENT = r'''import React, { useMemo, useRef } from "react";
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
  
  // Keep track of the last non-zero value for any toggled number field
  const lastValues = useRef<Record<string, number>>({});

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
        const rows = items.filter(i => i.type === "boolean" || i.type === "select" || i.type === "perception_type" || i.type === "extractor" || i.hasToggle);
        const grids = items.filter(i => (i.type === "number" || i.type === "text") && !i.hasToggle);

        return (
          <React.Fragment key={secName}>
            {secName !== "default" && <div className="studio-subsection-label">{secName}</div>}

            {rows.map(p => {
              let disabled = isDisabled(p.path, studioState.config);
              let opacity = disabled ? 0.4 : 1;
              if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                disabled = true; opacity = 0.4;
              }
              
              if (p.hasToggle) {
                  const val = getValue(p.path);
                  const numVal = parseFloat(val as string) || 0;
                  
                  // Store the value if it's not 0, so we can restore it later
                  if (numVal !== 0) {
                      lastValues.current[p.path] = numVal;
                  }
                  const isZero = numVal === 0;

                  return (
                    <div key={p.path} className="studio-row" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <StudioRowLabel path={p.path} label={p.label} />
                      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                        <button 
                          className={`toggle-switch ${!isZero ? "toggle-switch--on" : ""}`} 
                          onClick={() => setValue(p.path, isZero ? (lastValues.current[p.path] || p.step || 1) : 0)}
                        >
                            <span className="toggle-knob" />
                        </button>
                        <div style={{ opacity: isZero ? 0.4 : 1, pointerEvents: isZero ? "none" : "auto", transition: "opacity 0.2s" }}>
                           <div onWheel={e => handleWheel(e as any, p.path)}>
                             <WheelInput 
                               className="studio-input studio-input--sm" 
                               value={val ?? ""} 
                               onValueChange={v => setValue(p.path, v)} 
                               step={p.step} shiftStep={p.shiftStep} ctrlShiftStep={p.ctrlShiftStep} decimals={p.decimals} 
                             />
                           </div>
                        </div>
                      </div>
                    </div>
                  );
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

                  return (
                    <div key={p.path} className="studio-field" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <StudioFieldLabel path={p.path} label={p.label} />
                      {renderInput(p)}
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
'''
DS_FILE.write_text(CONTENT, encoding="utf-8")
print("DynamicStudioSection.tsx completely overwritten and fixed.")
