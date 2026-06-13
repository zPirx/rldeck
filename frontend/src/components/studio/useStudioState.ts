// frontend/src/components/studio/useStudioState.ts
import { useState, useCallback, useEffect, useRef } from "react";
import type { StudioConfig } from "@/lib/compatibility";
import { detectYamlConflicts } from "@/lib/compatibility";

function parseYamlToConfig(yamlText: string): { config: StudioConfig; error: string | null } {
  const get = (key: string, fallback: string = "") => {
    const m = yamlText.match(new RegExp(`^[ \t]*${key}[ \t]*:[ \t]*(.+)`, "m"));
    if (!m) return fallback;
    return m[1].split("#")[0].trim().replace(/^["'"]|["'"]$/g, "");
  };

  const hasExtractor = (name: string) =>
    yamlText.includes(`type: "${name}"`) ||
    yamlText.includes(`type: '${name}'`) ||
    yamlText.includes(`type: ${name}`);

  try {
    const config: StudioConfig = {
      algorithm:           get("algorithm") || "rainbow",
      noisy_layers:        Number(get("noisy_layers") || 0),
      dueling:             yamlText.includes("dueling_head"),
      c51:                 yamlText.includes("c51_head") || Number(get("num_atoms") || 0) > 1,
      per_enabled:         get("type") === "prioritized" || yamlText.includes("per_alpha"),
      parallelism_enabled: (() => {
        const lines = yamlText.split("\n");
        let depth = 0;
        for (const line of lines) {
          const isTop = line.length > 0 && !/^[ \t]/.test(line);
          if (isTop) { depth = /^training[ \t]*:/.test(line) ? 1 : 0; continue; }
          if (depth === 1 && /^[ \t]+parallelism[ \t]*:/.test(line)) { depth = 2; continue; }
          if (depth === 2 && /^[ \t]+enabled[ \t]*:[ \t]*true/.test(line)) return true;
          if (depth === 2 && /^[ \t]+enabled[ \t]*:/.test(line)) return false;
        }
        return false;
      })(),
      // Per-extractor presence flags
      has_danger_sensor:   hasExtractor("DangerSensor-v1"),
      has_food_sensor:     hasExtractor("FoodSensor-v1"),
      has_body_sensor:     hasExtractor("BodySensor-v1"),
      has_grid_image:      hasExtractor("GridImage-v1"),
      has_opponent_sensor: hasExtractor("OpponentSensor-v1"),
      has_attention_input: hasExtractor("AttentionInput-v1"),
      // Derived: image present at all
      perception: hasExtractor("GridImage-v1") ? "image" : "vectors",
      // Derived: attention architecture
      attention: hasExtractor("AttentionInput-v1"),
    };
    return { config, error: null };
  } catch (e: any) {
    return {
      config: {
        algorithm: "rainbow", noisy_layers: 0, dueling: false, c51: false,
        per_enabled: false, parallelism_enabled: false,
        has_danger_sensor: false, has_food_sensor: false, has_body_sensor: false,
        has_grid_image: false, has_opponent_sensor: false, has_attention_input: false,
        perception: "vectors", attention: false,
      },
      error: e.message,
    };
  }
}


/** Replace a scalar value by dot-path key.
 * Walks lines tracking indentation depth to find and update the right key.
 * Handles 1–4 level paths. Strips garbage dotted-key lines from prior bugs.
 * For list-item params (use_fading_body etc.) use patchListItemParam instead.
 */
function setYamlValue(yaml: string, key: string, value: string | number | boolean): string {
  const valStr = String(value);
  const parts  = key.split(".");

  // Strip any garbage "some.dotted.key: val" lines from previous broken runs
  const escaped = key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  yaml = yaml.replace(new RegExp(`^${escaped}[ \t]*:.*$`, "gm"), "").replace(/\n{3,}/g, "\n\n");

  if (parts.length === 1) {
    // Simple key — may be at any indent level (e.g. inside a block)
    const re = new RegExp(`(^[ \t]*${parts[0]}[ \t]*:[ \t]*)(.+)`, "m");
    if (re.test(yaml)) return yaml.replace(re, `$1${valStr}`);
    // Not found — append at end (will be at wrong indent but visible)
    return yaml.trimEnd() + `\n${key}: ${valStr}\n`;
  }

  // Multi-part: line-walk with depth tracking
  // Build matchers for each level
  const matchers = parts.map((p, i) => {
    const esc = p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    if (i === 0) return new RegExp(`^${esc}[ \t]*:`);           // top-level: no leading space
    return new RegExp(`^[ \t]+${esc}[ \t]*:`);                  // indented
  });
  const leafMatcher = new RegExp(`^([ \t]+${parts[parts.length-1].replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}[ \t]*:[ \t]*).+`);

  const lines  = yaml.split("\n");
  const result: string[] = [];
  let depth    = 0;
  let replaced = false;

  for (const line of lines) {
    if (!replaced) {
      const isTop     = line.length > 0 && !/^[ \t]/.test(line);
      const isBlank   = line.trim() === "";

      // Depth reset: any top-level non-blank line that isn't our target resets depth
      if (isTop) {
        if (matchers[0].test(line)) {
          depth = 1;
          result.push(line);
          continue;
        } else {
          depth = 0;
        }
      }

      if (!isBlank && depth > 0) {
        // Check if we advance depth
        if (depth < parts.length - 1 && matchers[depth].test(line)) {
          depth++;
          result.push(line);
          continue;
        }
        // Check if we're at the right depth to replace the leaf
        if (depth === parts.length - 1 && leafMatcher.test(line)) {
          result.push(line.replace(leafMatcher, `$1${valStr}`));
          replaced = true;
          continue;
        }
      }
    }
    result.push(line);
  }

  if (!replaced) {
    // Key path not found. Try to insert into an existing ancestor block
    // before falling back to appending a new top-level block.
    //
    // Strategy: find the deepest ancestor that already exists, then insert
    // the remaining path inside it at the correct indentation.
    //
    // Example: training: exists but training.parallelism does not.
    //   → find "training:" line, scan to end of its block, insert there.
    const lines2 = result; // result already contains all lines at this point
    let insertIdx = -1;
    let insertIndent = "";

    // Walk from the deepest ancestor down to root to find where to insert
    for (let depth2 = parts.length - 2; depth2 >= 0; depth2--) {
      const anchorRe = depth2 === 0
        ? new RegExp(`^${parts[0].replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}[ \t]*:`)
        : new RegExp(`^[ \t]+${parts[depth2].replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}[ \t]*:`);

      let anchorLine = -1;
      for (let i = 0; i < lines2.length; i++) {
        if (anchorRe.test(lines2[i])) { anchorLine = i; break; }
      }
      if (anchorLine === -1) continue;

      // Found the ancestor at anchorLine. Find end of its block.
      const anchorIndent = (lines2[anchorLine].match(/^([ \t]*)/) ?? ["",""])[1].length;
      let blockEnd = lines2.length;

      // Detect child indentation by finding the first non-blank indented child line
      let childIndentStr = "  ".repeat(anchorIndent / 2 + 1); // fallback: one extra level
      for (let i = anchorLine + 1; i < lines2.length; i++) {
        const l = lines2[i];
        if (l.trim() === "") continue;
        const li = (l.match(/^([ \t]*)/) ?? ["",""])[1].length;
        if (li <= anchorIndent) { blockEnd = i; break; }
        // First real child — use its indentation as the base child indent
        if (li > anchorIndent) {
          childIndentStr = (l.match(/^([ \t]+)/) ?? ["",""])[1];
          // Keep scanning to find blockEnd
          for (let j = i + 1; j < lines2.length; j++) {
            const ll = lines2[j];
            if (ll.trim() === "") continue;
            const lli = (ll.match(/^([ \t]*)/) ?? ["",""])[1].length;
            if (lli <= anchorIndent) { blockEnd = j; break; }
          }
          break;
        }
      }

      // Build the remaining path from depth2+1 onwards using detected child indent
      const toInsert: string[] = [];
      let ci = childIndentStr;
      for (let i = depth2 + 1; i < parts.length - 1; i++) {
        toInsert.push(`${ci}${parts[i]}:`);
        ci += "  ";
      }
      toInsert.push(`${ci}${parts[parts.length - 1]}: ${valStr}`);

      lines2.splice(blockEnd, 0, ...toInsert);
      insertIdx = blockEnd;
      break;
    }

    if (insertIdx === -1) {
      // No ancestor found — append as new top-level block
      result.push("");
      let indent = "";
      for (let i = 0; i < parts.length - 1; i++) {
        result.push(`${indent}${parts[i]}:`);
        indent += "  ";
      }
      result.push(`${indent}${parts[parts.length - 1]}: ${valStr}`);
    }
  }

  return result.join("\n");
}

/** Patch a key inside an agent.perception list item's params block.
 * e.g. patchListItemParam(yaml, "use_fading_body", true)
 * Finds the first perception entry that has a params: block and sets the key there.
 */
function patchListItemParam(yaml: string, key: string, value: string | number | boolean): string {
  const valStr = String(value);
  const lines  = yaml.split(/\r?\n/);
  const result: string[] =[];

  let inPerception  = false;
  let inParams      = false;
  let replaced      = false;
  let paramsIndent  = "";
  let emptyLineBuffer: string[] =[];

  const keyRe = new RegExp(`^([ \t]+${key}[ \t]*:[ \t]*).+`);

  for (const line of lines) {
    if (!replaced) {
      const isTop = line.length > 0 && !/^[ \t]/.test(line);
      if (isTop) {
        inPerception = /^perception[ \t]*:/.test(line) || /^agent[ \t]*:/.test(line);
        if (!inPerception) inParams = false;
      }
      if (!inPerception && /^[ \t]+perception[ \t]*:/.test(line)) inPerception = true;

      // DETECT AND FIX EMPTY PARAMS {}
      const emptyParamsMatch = line.match(/^([ \t]+)params[ \t]*:[ \t]*\{\}[ \t]*(#.*)?$/);
      if (inPerception && emptyParamsMatch) {
        paramsIndent = emptyParamsMatch[1];
        if (emptyLineBuffer.length > 0) {
          result.push(...emptyLineBuffer);
          emptyLineBuffer =[];
        }
        result.push(`${paramsIndent}params:`);
        result.push(`${paramsIndent}  ${key}: ${valStr}`);
        replaced = true;
        continue;
      }

      if (inPerception && /^[ \t]+params[ \t]*:/.test(line)) {
        inParams = true;
        paramsIndent = line.match(/^([ \t]+)/)?.[1] ?? "        ";
        if (emptyLineBuffer.length > 0) {
          result.push(...emptyLineBuffer);
          emptyLineBuffer =[];
        }
        result.push(line);
        continue;
      }

      if (inParams && keyRe.test(line)) {
        if (emptyLineBuffer.length > 0) {
          result.push(...emptyLineBuffer);
          emptyLineBuffer =[];
        }
        result.push(line.replace(keyRe, `$1${valStr}`));
        replaced = true;
        continue;
      }

      if (inParams && line.trim() !== "") {
        const lineIndent = line.match(/^([ \t]*)/)?.[1].length ?? 0;
        if (lineIndent <= paramsIndent.length) {
          result.push(`${paramsIndent}  ${key}: ${valStr}`);
          replaced = true;
          inParams = false;
          if (emptyLineBuffer.length > 0) {
            result.push(...emptyLineBuffer);
            emptyLineBuffer =[];
          }
          result.push(line);
          continue;
        }
      }

      if (inParams && line.trim() === "") {
        emptyLineBuffer.push(line);
        continue;
      }
    }

    if (emptyLineBuffer.length > 0) {
      result.push(...emptyLineBuffer);
      emptyLineBuffer =[];
    }
    result.push(line);
  }

  if (!replaced && inParams) {
    result.push(`${paramsIndent}  ${key}: ${valStr}`);
    replaced = true;
  }

  if (!replaced) {
    const insertRe = /^([ \t]+)(-[ \t]*type:[ \t]*["']?[\w.-]+["']?)/m;
    if (insertRe.test(yaml)) {
      return yaml.replace(insertRe, `$1$2\n$1  params:\n$1    ${key}: ${valStr}`);
    }
    return yaml.trimEnd() + `\n        ${key}: ${valStr}\n`;
  }

  return result.join("\n");
}

/** Toggle a feature extractor type in the perception list */
function toggleExtractorInYaml(yaml: string, extKey: string, enable: boolean): string {
  const hasIt =
    yaml.includes(`type: "${extKey}"`) ||
    yaml.includes(`type: '${extKey}'`) ||
    yaml.includes(`type: ${extKey}`);

  if (enable && hasIt) return yaml;
  if (!enable && !hasIt) return yaml;

  if (!enable) {
    const lines = yaml.split("\n");
    const result: string[] = [];
    const typeRe = new RegExp(`^([ \t]*)-[ \t]*type:[ \t]*["']?${extKey}["']?[ \t]*(#.*)?$`);
    let skipDepth: number | null = null;
    for (const line of lines) {
      if (skipDepth !== null) {
        const indent = line.match(/^([ \t]*)/)?.[1].length ?? 0;
        if (line.trim() === "" || indent > skipDepth) continue;
        skipDepth = null;
      }
      const m = line.match(typeRe);
      if (m) { skipDepth = m[1].length; continue; }
      result.push(line);
    }
    return result.join("\n");
  } else {
    // Insert new extractor in canonical ORDER position
    const ORDER = [
      "DangerSensor-v1",
      "FoodSensor-v1",
      "BodySensor-v1",
      "OpponentSensor-v1",
      "GridImage-v1",
      "AttentionInput-v1",
    ];
    const newIdx = ORDER.indexOf(extKey);

    const lines = yaml.split("\n");
    const result: string[] = [];
    let inserted = false;
    let inPerception = false;
    let perceptionIndent = "    ";

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (!inserted) {
        const percMatch = line.match(/^([ \t]*)perception[ \t]*:/);
        if (percMatch) {
          inPerception = true;
          perceptionIndent = percMatch[1] + "  ";
          result.push(line);
          continue;
        }
        if (inPerception) {
          const isBlank  = line.trim() === "";
          const indent   = line.match(/^([ \t]*)/)?.[1].length ?? 0;
          const baseIndent = perceptionIndent.length;
          const isEntry  = !isBlank && /^[ \t]*-[ \t]*type:/.test(line);

          if (!isBlank && indent < baseIndent) {
            // Exited perception block without finding a good slot — append at end of block
            result.push(`${perceptionIndent}- type: "${extKey}"`);
            result.push(`${perceptionIndent}  params: {}`);
            inserted = true;
            inPerception = false;
          } else if (isEntry) {
            // Found an existing entry — check if we should insert before it
            const entryType = line.match(/type:[ \t]*["']?([\w.-]+)["']?/)?.[1] ?? "";
            const entryIdx  = ORDER.indexOf(entryType);
            if (newIdx < entryIdx || entryIdx === -1) {
              result.push(`${perceptionIndent}- type: "${extKey}"`);
              result.push(`${perceptionIndent}  params: {}`);
              inserted = true;
            }
          }
        }
      }
      result.push(line);
    }

    if (!inserted) {
      result.push(`${perceptionIndent}- type: "${extKey}"`);
      result.push(`${perceptionIndent}  params: {}`);
    }
    return result.join("\n");
  }
}

export type StudioState = ReturnType<typeof useStudioState>;
export function useStudioState(presetName: string | null) {
  const [yaml, setYamlRaw] = useState<string>("");
  const [parseError, setParseError] = useState<string | null>(null);
  const [config, setConfig] = useState<StudioConfig>({
    algorithm: "rainbow", perception: "vectors", noisy_layers: 0,
    attention: false, dueling: false, c51: false,
    per_enabled: false, parallelism_enabled: false,
  });
  const [conflicts, setConflicts] = useState<{ field: string; message: string }[]>([]);
  const [dirty, setDirty] = useState(false);
  const [lastPatchedKey, setLastPatchedKey] = useState<string | null>(null);
  // Guard: suppress dirty flag while a preset load is in-flight
  const loadingRef = useRef(false);

  const applyText = useCallback((text: string) => {
    const { config: parsed, error } = parseYamlToConfig(text);
    setConfig(parsed);
    setParseError(error);
    setConflicts(detectYamlConflicts({}));
  }, []);

  const loadPreset = useCallback(() => {
    if (!presetName) { setYamlRaw(""); setDirty(false); return; }
    loadingRef.current = true;
    fetch(`/api/train/presets/${presetName.split("/").map(encodeURIComponent).join("/")}/yaml`)
      .then(r => r.json())
      .then(data => {
        const text: string = data.yaml ?? "";
        setYamlRaw(text);
        setDirty(false);
        applyText(text);
      })
      .catch(() => {})
      .finally(() => {
        // Allow a tick for React to flush the setDirty(false) before re-enabling
        setTimeout(() => { loadingRef.current = false; }, 0);
      });
  }, [presetName, applyText]);

  useEffect(() => {
    loadPreset();
  },[loadPreset]);

  const setYaml = useCallback((text: string) => {
    setYamlRaw(text);
    if (!loadingRef.current) setDirty(true);
    applyText(text);
  }, [applyText]);

  const patchYaml = useCallback((key: string, value: string | number | boolean) => {
    setYamlRaw(prev => {
      const next = setYamlValue(prev, key, value);
      applyText(next);
      return next;
    });
    setLastPatchedKey(key);
    if (!loadingRef.current) setDirty(true);
  }, [applyText]);

  const patchPerceptionParam = useCallback((key: string, value: string | number | boolean) => {
    setYamlRaw(prev => {
      const next = patchListItemParam(prev, key, value);
      applyText(next);
      return next;
    });
    setLastPatchedKey(key);
    setDirty(true);
  }, [applyText]);

  // Patch perception extractor type (avoids matching agent.type)
  const patchPerceptionType = useCallback((newType: string) => {
    setYamlRaw(prev => {
      // Replace the type value of the FIRST entry in the perception list
      // Works regardless of whether perception is top-level or under agent:
      const next = prev.replace(
        /([ \t]*perception[ \t]*:[\s\S]*?\n[ \t]*-[ \t]*type:[ \t]*)([^\n]+)/,
        `$1${newType}`
      );
      applyText(next);
      return next;
    });
    setLastPatchedKey("perception");
    setDirty(true);
  }, [applyText]);

  // Toggle a feature extractor on/off
  const toggleExtractor = useCallback((extKey: string, enable: boolean) => {
    setYamlRaw(prev => {
      const next = toggleExtractorInYaml(prev, extKey, enable);
      applyText(next);
      return next;
    });
    setLastPatchedKey(extKey);
    setDirty(true);
  }, [applyText]);

  const save = useCallback(async (): Promise<boolean> => {
    if (!presetName) return false;
    try {
      const res = await fetch(`/api/train/presets/${presetName.split("/").map(encodeURIComponent).join("/")}/yaml`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ yaml }),
      });
      if (res.ok) { setDirty(false); return true; }
    } catch {}
    return false;
  }, [presetName, yaml]);

  const duplicate = useCallback(async (newName: string): Promise<boolean> => {
    if (!presetName) return false;
    try {
      const res = await fetch(`/api/train/presets/${newName.split("/").map(encodeURIComponent).join("/")}/yaml`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ yaml }),
      });
      return res.ok;
    } catch {}
    return false;
  }, [presetName, yaml]);

  const autofix = useCallback(() => {
    let fixed = yaml;
    if (config.noisy_layers > 0) {
      ["epsilon_start", "epsilon_end", "epsilon_decay_rate"].forEach(k => {
        fixed = fixed.replace(new RegExp(`^[ \t]*${k}[ \t]*:.*\n?`, "m"), "");
      });
    }

    // Auto-fix DQN unsupported features
    if (config.algorithm === "dqn") {
       ["per_alpha", "per_beta_start", "per_beta_steps", "noisy_layers"].forEach(k => {
         fixed = fixed.replace(new RegExp(`^[ \t]*${k}[ \t]*:.*\n?`, "m"), "");
       });
    }

    // Auto-fix non-Rainbow C51 features
    if (config.algorithm !== "rainbow") {
       ["num_atoms", "v_min", "v_max"].forEach(k => {
         fixed = fixed.replace(new RegExp(`^[ \t]*${k}[ \t]*:.*\n?`, "m"), "");
       });
    }

    setYaml(fixed);
  }, [yaml, config, setYaml]);

  return {
    yaml, setYaml, config, patchYaml, patchPerceptionType, toggleExtractor, patchPerceptionParam,
    parseError, conflicts, dirty, lastPatchedKey, save, duplicate, autofix, revert: loadPreset,
  };
}
