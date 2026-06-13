// frontend/src/hooks/useParamDispatcher.ts
import { useCallback } from "react";
import { PARAM_MAP } from "@/lib/params";
import type { ParamDef } from "@/lib/params";
import type { StudioState } from "@/components/studio/useStudioState";
import { extractValue } from "@/components/studio/utils";

function extractorKey(path: string): string {
  return path.replace(/^__extractor_/, "").replace(/__$/, "");
}

function readPerceptionType(yaml: string): string {
  const m = yaml.match(/perception[\s\S]*?\n\s*-\s*type:\s*["']?([\w.-]+)["']?/);
  return m ? m[1] : "CoreGrid-v1";
}

export function useParamDispatcher(studioState: StudioState) {
  const getValue = useCallback((path: string): string | undefined => {
    if (!studioState.yaml) return undefined;
    const def = PARAM_MAP[path] as ParamDef | undefined;
    if (!def) {
      const val = extractValue(studioState.yaml, path, "");
      return val === "" ? undefined : val;
    }

    switch (def.handler) {
      case "toggleExtractor": {
        const key = extractorKey(path);
        const has = studioState.yaml.includes(`type: "${key}"`)
                 || studioState.yaml.includes(`type: '${key}'`)
                 || studioState.yaml.includes(`type: ${key}`);
        return has ? "true" : "false";
      }
      case "patchPerceptionType":
        return readPerceptionType(studioState.yaml);
      case "patchPerceptionParam": {
        const m = studioState.yaml.match(new RegExp(`^[ \\t]*${path}[ \\t]*:[ \\t]*(.*)`, "m"));
        return m ? m[1].split("#")[0].trim().replace(/^["']|["']$/g, "") : undefined;
      }
      case "patchYaml":
      default: {
        const val = extractValue(studioState.yaml, path, "");
        return val === "" ? undefined : val;
      }
    }
  }, [studioState.yaml]);

  const setValue = useCallback((path: string, val: string | number | boolean) => {
    const def = PARAM_MAP[path] as ParamDef | undefined;
    if (!def) { studioState.patchYaml(path, val); return; }

    switch (def.handler) {
      case "toggleExtractor":
        studioState.toggleExtractor(extractorKey(path), val === "true" || val === true);
        break;
      case "patchPerceptionType":
        studioState.patchPerceptionType(String(val));
        break;
      case "patchPerceptionParam":
        studioState.patchPerceptionParam(path, val);
        break;
      case "patchYaml":
      default:
        studioState.patchYaml(path, val);
        break;
    }
  }, [studioState]);

  const handleWheel = useCallback((e: React.WheelEvent | WheelEvent, path: string) => {
    const def = PARAM_MAP[path] as ParamDef | undefined;
    if (!def || def.type === "select" || def.type === "boolean" || def.type === "extractor" || def.type === "perception_type") return;

    const dir  = (e as WheelEvent).deltaY < 0 ? 1 : -1;
    const step = (e.ctrlKey && e.shiftKey) ? (def.ctrlShiftStep ?? def.step ?? 0.1)
               : e.shiftKey ? (def.shiftStep ?? def.step ?? 1)
               : (def.step ?? 1);

    const current = parseFloat(String(getValue(path) ?? "0")) || 0;
    const raw     = current + dir * step;
    const clamped = def.min !== undefined ? Math.max(def.min, def.max !== undefined ? Math.min(def.max, raw) : raw) : raw;
    const dec     = def.decimals ?? 2;
    const str     = dec === 0 ? String(Math.round(clamped)) : clamped.toFixed(dec).replace(/\.?0+$/, "");
    setValue(path, str);
  }, [getValue, setValue]);

  return { getValue, setValue, handleWheel };
}
