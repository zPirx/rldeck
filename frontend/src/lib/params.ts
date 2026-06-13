// frontend/src/lib/params.ts
import schemaData from "./parameter_schema.json";

export type ParamHandler = "patchYaml" | "patchPerceptionParam" | "patchPerceptionType" | "toggleExtractor";

export interface ParamDef {
  path:          string;
  label:         string;
  category:      string;
  section?:      string;
  games:         string[];
  type:          "number" | "boolean" | "select" | "text" | "perception_type" | "extractor";
  handler:       ParamHandler;
  options?:      string[];
  step?:         number;
  shiftStep?:    number;
  ctrlShiftStep?: number;
  decimals?:     number;
  min?:          number;
  max?:          number;
  tooltip:       string;
  tunable?:      boolean;
  ipcKey?:       string;
  metricKey?:    string;
  hasToggle?:    boolean;
  dependsOn?:    { path: string; value: string };
}

export const PARAM_REGISTRY: ParamDef[] = schemaData as ParamDef[];

export const ALL_TUNABLE_PARAMS = PARAM_REGISTRY.filter(p => p.tunable);
export const PARAM_MAP: Record<string, ParamDef> = {};
PARAM_REGISTRY.forEach(p => { PARAM_MAP[p.path] = p; });
