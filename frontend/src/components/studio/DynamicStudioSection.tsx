import React, { useMemo, useRef } from "react";
import { PARAM_REGISTRY } from "@/lib/params";
import type { ParamDef } from "@/lib/params";
import { StudioSection } from "./StudioSection";
import { StudioRowLabel, StudioFieldLabel } from "./StudioLabel";
import { WheelInput } from "./WheelInput";
import { useParamDispatcher } from "@/hooks/useParamDispatcher";
import type { StudioState } from "./useStudioState";
import { isDisabled } from "@/lib/compatibility";

// Extractor sections rendered as a pipeline in the Perception category
const EXTRACTOR_SECTIONS = [
  "DangerSensor-v1",
  "FoodSensor-v1",
  "BodySensor-v1",
  "GridImage-v1",
  "OpponentSensor-v1",
];

function isExtractorToggle(p: ParamDef): boolean {
  return p.type === "extractor";
}

function isSubParam(p: ParamDef): boolean {
  return p.handler === "patchPerceptionParam" && !!p.dependsOn;
}

// ── Perception Pipeline Section ───────────────────────────────────────────────
function PerceptionPipeline({ studioState, activeGame }: { studioState: StudioState; activeGame: string }) {
  const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);
  const lastValues = useRef<Record<string, number>>({});

  const allParams = useMemo(() =>
    PARAM_REGISTRY.filter(p =>
      p.category === "Perception" &&
      (p.games.includes("*") || p.games.includes(activeGame))
    ),
    [activeGame]
  );

  const renderBoolInput = (p: ParamDef, depth: number = 0) => {
    const val = getValue(p.path);
    const on  = val === "true" || val === true;
    const disabled = isDisabled(p.path, studioState.config);

    // Check dependsOn against current extractor state
    let depDisabled = false;
    if (p.dependsOn) {
      const depVal = getValue(p.dependsOn.path);
      depDisabled  = depVal !== String(p.dependsOn.value);
    }
    const fullyDisabled = disabled || depDisabled;
    const indent        = depth * 16;

    return (
      <div
        key={p.path}
        className="studio-row"
        style={{
          paddingLeft: indent + 8,
          opacity: fullyDisabled ? 0.35 : 1,
          pointerEvents: fullyDisabled ? "none" : "auto",
          transition: "opacity 0.15s",
        }}
      >
        <StudioRowLabel path={p.path} label={p.label} />
        <button
          className={`toggle-switch ${on ? "toggle-switch--on" : ""}`}
          onClick={() => setValue(p.path, on ? "false" : "true")}
        >
          <span className="toggle-knob" />
        </button>
      </div>
    );
  };

  return (
    <StudioSection title="Perception Pipeline" defaultOpen={true}>
      {EXTRACTOR_SECTIONS.map(sectionName => {
        const toggleParam = allParams.find(
          p => p.section === sectionName && p.type === "extractor"
        );
        const subParams   = allParams.filter(
          p => p.section === sectionName && p.type !== "extractor"
        );

        if (!toggleParam) return null;

        const extractorOn = getValue(toggleParam.path) === "true";
        const disabled    = isDisabled(toggleParam.path, studioState.config);

        return (
          <div key={sectionName} style={{ borderBottom: "1px solid var(--border)", marginBottom: 2 }}>
            {/* Extractor toggle row */}
            <div
              className="studio-row"
              style={{
                opacity: disabled ? 0.35 : 1,
                pointerEvents: disabled ? "none" : "auto",
                background: extractorOn ? "rgba(0,229,160,0.04)" : "transparent",
                transition: "all 0.15s",
              }}
            >
              <div style={{ display: "flex", flexDirection: "column", gap: 1 }}>
                <StudioRowLabel path={toggleParam.path} label={toggleParam.label} />
                <span style={{ fontSize: 9, color: "var(--text3)", lineHeight: 1.3 }}>
                  {toggleParam.tooltip}
                </span>
              </div>
              <button
                className={`toggle-switch ${extractorOn ? "toggle-switch--on" : ""}`}
                onClick={() => setValue(toggleParam.path, extractorOn ? "false" : "true")}
              >
                <span className="toggle-knob" />
              </button>
            </div>

            {/* Sub-params — only shown when extractor is active */}
            {extractorOn && subParams.length > 0 && (
              <div style={{ background: "var(--surface2)", paddingBottom: 4 }}>
                {subParams.map(p => renderBoolInput(p, 1))}
              </div>
            )}
          </div>
        );
      })}
    </StudioSection>
  );
}


// ── Generic section (non-Perception) ─────────────────────────────────────────
export function DynamicStudioSection({
  category, icon, defaultOpen = true, accent = false, studioState, activeGame
}: {
  category: string; icon?: React.ReactNode; defaultOpen?: boolean; accent?: boolean;
  studioState: StudioState; activeGame: string;
}) {
  const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);
  const lastValues = useRef<Record<string, number>>({});

  // Perception category gets the pipeline renderer
  if (category === "Perception") {
    return <PerceptionPipeline studioState={studioState} activeGame={activeGame} />;
  }

  const params = useMemo(() =>
    PARAM_REGISTRY.filter(p =>
      p.category === category &&
      (p.games.includes("*") || p.games.includes(activeGame))
    ),
    [category, activeGame]
  );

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

  const renderInput = (p: ParamDef) => {
    const val = getValue(p.path);

    if (p.type === "perception_type") {
      const options = p.options ?? [];
      const current = val ?? options[0];
      return (
        <div className="studio-pill-group">
          {options.map(opt => (
            <button
              key={opt}
              className={`studio-pill ${current === opt ? "studio-pill--active" : ""}`}
              onClick={() => setValue(p.path, opt)}
            >
              {opt.includes("Image") ? "Grid Image (CNN)" : "Feature Vectors"}
            </button>
          ))}
        </div>
      );
    }

    if (p.type === "extractor" || p.type === "boolean") {
      const on = val === "true" || val === true;
      return (
        <button className={`toggle-switch ${on ? "toggle-switch--on" : ""}`}
          onClick={() => setValue(p.path, on ? "false" : "true")}>
          <span className="toggle-knob" />
        </button>
      );
    }

    if (p.type === "select") {
      return (
        <div className="studio-pill-group">
          {p.options?.map(opt => (
            <button key={opt}
              className={`studio-pill ${val === opt ? "studio-pill--active" : ""}`}
              onClick={() => setValue(p.path, opt)}>
              {opt}
            </button>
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
          step={p.step} shiftStep={p.shiftStep}
          ctrlShiftStep={p.ctrlShiftStep} decimals={p.decimals}
        />
      </div>
    );
  };

  return (
    <StudioSection title={category} icon={icon} defaultOpen={defaultOpen} accent={accent}>
      {sections.map(([secName, items]) => {
        const rows  = items.filter(i =>
          i.type === "boolean" || i.type === "select" ||
          i.type === "perception_type" || i.type === "extractor" || i.hasToggle
        );
        const grids = items.filter(i =>
          (i.type === "number" || i.type === "text") && !i.hasToggle
        );

        return (
          <React.Fragment key={secName}>
            {secName !== "default" && (
              <div className="studio-subsection-label">{secName}</div>
            )}

            {rows.map(p => {
              let disabled = isDisabled(p.path, studioState.config);
              if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                disabled = true;
              }
              const opacity = disabled ? 0.4 : 1;

              if (p.hasToggle) {
                const val    = getValue(p.path);
                const numVal = parseFloat(val as string) || 0;
                if (numVal !== 0) lastValues.current[p.path] = numVal;
                const isZero = numVal === 0;
                return (
                  <div key={p.path} className="studio-row"
                    style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                    <StudioRowLabel path={p.path} label={p.label} />
                    <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                      <button className={`toggle-switch ${!isZero ? "toggle-switch--on" : ""}`}
                        onClick={() => setValue(p.path, isZero ? (lastValues.current[p.path] || p.step || 1) : 0)}>
                        <span className="toggle-knob" />
                      </button>
                      <div style={{ opacity: isZero ? 0.4 : 1, pointerEvents: isZero ? "none" : "auto" }}>
                        <div onWheel={e => handleWheel(e as any, p.path)}>
                          <WheelInput className="studio-input studio-input--sm"
                            value={val ?? ""} onValueChange={v => setValue(p.path, v)}
                            step={p.step} shiftStep={p.shiftStep}
                            ctrlShiftStep={p.ctrlShiftStep} decimals={p.decimals}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                );
              }

              return (
                <div key={p.path} className="studio-row"
                  style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                  <StudioRowLabel path={p.path} label={p.label} />
                  {renderInput(p)}
                </div>
              );
            })}

            {grids.length > 0 && (
              <div className={grids.length >= 3 ? "studio-grid-3" : "studio-grid-2"}>
                {grids.map(p => {
                  let disabled = isDisabled(p.path, studioState.config);
                  if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                    disabled = true;
                  }
                  return (
                    <div key={p.path} className="studio-field"
                      style={{ opacity: disabled ? 0.4 : 1, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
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
