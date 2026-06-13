import { useEffect, useRef } from "react";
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
      <div style={{ flex: 1, minHeight: 0, position: "relative", width: "100%", overflow: "visible" }}>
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
            stickyScroll: { enabled: false },
            find: {
              addExtraSpaceOnTop: false,
              autoFindInSelection: "never",
              seedSearchStringFromSelection: "always",
            },
          }}
        />
      </div>
    </div>
  );
}
