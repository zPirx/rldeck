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
# 1. YamlEditor.tsx (Fix Monaco "Thin Line" Bug)
# ════════════════════════════════════════════════════════════════════════════
print("=== 1: YamlEditor.tsx ===")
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

    decsRef.current = editor.deltaDecorations(decsRef.current, newDecs);
  }, [conflicts, value]);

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
    <div style={{ display: "flex", flexDirection: "column", flex: 1, height: "100%", minHeight: 0, width: "100%" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "6px 12px", background: "var(--surface2)", borderBottom: "1px solid var(--border)", flexShrink: 0 }}>
        <span style={{ fontSize: "10px", fontFamily: "var(--font-mono)", color: "var(--accent)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {presetName ? `${presetName.split('/').pop()}` : "no file selected"}
        </span>
      </div>
      <div style={{ flex: 1, minHeight: 0, position: "relative", width: "100%" }}>
        <Editor
          height="100%"
          width="100%"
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
            glyphMargin: true,
            overviewRulerBorder: false,
          }}
        />
      </div>
    </div>
  );
}
''')

# ════════════════════════════════════════════════════════════════════════════
# 2. useStudioState.ts (Fix Path URL Encoding)
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 2: useStudioState.ts ===")
state_file = SRC / "components" / "studio" / "useStudioState.ts"
state_text = state_file.read_text(encoding="utf-8")

# Fix load
state_text = state_text.replace(
    'fetch(`/api/train/presets/${encodeURIComponent(presetName)}/yaml`)',
    'fetch(`/api/train/presets/${presetName.split("/").map(encodeURIComponent).join("/")}/yaml`)'
)
# Fix save
state_text = state_text.replace(
    'fetch(`/api/train/presets/${encodeURIComponent(presetName)}/yaml`, {',
    'fetch(`/api/train/presets/${presetName.split("/").map(encodeURIComponent).join("/")}/yaml`, {'
)
# Fix duplicate
state_text = state_text.replace(
    'fetch(`/api/train/presets/${encodeURIComponent(newName)}/yaml`, {',
    'fetch(`/api/train/presets/${newName.split("/").map(encodeURIComponent).join("/")}/yaml`, {'
)
wr(state_file, state_text)


# ════════════════════════════════════════════════════════════════════════════
# 3. PresetManager.tsx (Fix Path URL Encoding for Deletions)
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 3: PresetManager.tsx ===")
pm_file = SRC / "components" / "workshop" / "PresetManager.tsx"
pm_text = pm_file.read_text(encoding="utf-8")

pm_text = pm_text.replace(
    'fetch(`/api/train/presets/${encodeURIComponent(selectedPreset)}`, { method: "DELETE" });',
    'fetch(`/api/train/presets/${selectedPreset.split("/").map(encodeURIComponent).join("/")}`, { method: "DELETE" });'
)
wr(pm_file, pm_text)


# ════════════════════════════════════════════════════════════════════════════
# 4. DynamicStudioSection.tsx (Fix NoisyNets Memory Toggle)
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 4: DynamicStudioSection.tsx ===")
ds_file = SRC / "components" / "studio" / "DynamicStudioSection.tsx"
ds_text = ds_file.read_text(encoding="utf-8")

if "const lastValues = React.useRef" not in ds_text:
    ds_text = ds_text.replace(
        'const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);',
        'const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);\n  const lastValues = React.useRef<Record<string, number>>({});'
    )

ds_text = ds_text.replace(
"""                  const val = getValue(p.path);
                  const isZero = val === "0" || val === 0 || !val;

                  return (
                    <div key={p.path} className="studio-field" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                        <StudioFieldLabel path={p.path} label={p.label} />
                        {p.hasToggle && (
                          <button
                            className={`toggle-switch ${!isZero ? "toggle-switch--on" : ""}`}
                            onClick={() => setValue(p.path, isZero ? (p.step || 1) : 0)}""",
"""                  const val = getValue(p.path);
                  const numVal = parseFloat(val as string) || 0;
                  if (numVal !== 0) lastValues.current[p.path] = numVal;
                  const isZero = numVal === 0;

                  return (
                    <div key={p.path} className="studio-field" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                        <StudioFieldLabel path={p.path} label={p.label} />
                        {p.hasToggle && (
                          <button
                            className={`toggle-switch ${!isZero ? "toggle-switch--on" : ""}`}
                            onClick={() => setValue(p.path, isZero ? (lastValues.current[p.path] || p.step || 1) : 0)}"""
)
wr(ds_file, ds_text)


print("\n============================================================")
print("Done! Monaco is full height, URL bugs are fixed, and NoisyNets remembers its previous value.")
print("============================================================")
