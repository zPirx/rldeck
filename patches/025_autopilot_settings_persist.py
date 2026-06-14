#!/usr/bin/env python3
"""Patch 025: persist inferenceOpts (incl. input_rows) to localStorage + Restore-defaults button."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"frontend/src/components/workshop/AutopilotPanel.tsx"
BAK  = ROOT/"docs/.bak/AutopilotPanel.tsx.pre025.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - AutopilotPanel.tsx from %s" % BAK.name); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
if "patch025" in src: abort("already applied")
EDITS = [
    ("function AutopilotPanelBase({ isRunning, width, onCollapse, onExpand }: Props) {\n",
     "const DEFAULT_INFERENCE: InferenceOpts = {\n"
     "  temperature: 0.6, top_p: 0.95, max_tokens: 4096, enable_thinking: false, thinking_budget: -1,\n"
     "  input_rows: 2, include_tools: true, include_thinking: true,\n"
     "};\n"
     "\n"
     "function AutopilotPanelBase({ isRunning, width, onCollapse, onExpand }: Props) {\n"),
    ("  const [inferenceOpts, setInferenceOpts] = useState<InferenceOpts>({\n"
     "    temperature: 0.6, top_p: 0.95, max_tokens: 4096, enable_thinking: false, thinking_budget: -1,\n"
     "    input_rows: 2, include_tools: true, include_thinking: true,\n"
     "  });\n",
     "  const [inferenceOpts, setInferenceOpts] = useState<InferenceOpts>(() => {\n"
     "    try {\n"
     "      const saved = localStorage.getItem(\"rldeck_ap_inference\");\n"
     "      return saved ? { ...DEFAULT_INFERENCE, ...JSON.parse(saved) } : DEFAULT_INFERENCE;\n"
     "    } catch { return DEFAULT_INFERENCE; }\n"
     "  });\n"),
    ("  // Persist sound settings\n"
     "  useEffect(() => {\n"
     "    try { localStorage.setItem(\"rldeck_ap_sound\", JSON.stringify(soundSettings)); } catch {}\n"
     "  }, [soundSettings]);\n",
     "  // Persist sound settings\n"
     "  useEffect(() => {\n"
     "    try { localStorage.setItem(\"rldeck_ap_sound\", JSON.stringify(soundSettings)); } catch {}\n"
     "  }, [soundSettings]);\n"
     "\n"
     "  // patch025: persist inference/panel settings (input rows, thinking, etc.)\n"
     "  useEffect(() => {\n"
     "    try { localStorage.setItem(\"rldeck_ap_inference\", JSON.stringify(inferenceOpts)); } catch {}\n"
     "  }, [inferenceOpts]);\n"),
    ("      <div className=\"ap-inference-header\" onClick={() => setOpen(false)} style={{ cursor: \"pointer\" }}>\n"
     "        <Settings size={10} />\n"
     "        <span>Settings</span>\n"
     "        <ChevronDown size={11} style={{ marginLeft: \"auto\" }} />\n"
     "      </div>\n",
     "      <div className=\"ap-inference-header\" onClick={() => setOpen(false)} style={{ cursor: \"pointer\" }}>\n"
     "        <Settings size={10} />\n"
     "        <span>Settings</span>\n"
     "        <button\n"
     "          className=\"ap-session-btn\"\n"
     "          style={{ marginLeft: \"auto\", fontSize: 8, padding: \"0 4px\" }}\n"
     "          title=\"Restore default settings\"\n"
     "          onClick={(e) => { e.stopPropagation(); onChange(DEFAULT_INFERENCE); }}\n"
     "        >\n"
     "          Reset\n"
     "        </button>\n"
     "        <ChevronDown size={11} style={{ marginLeft: 6 }} />\n"
     "      </div>\n"),
]
for old, new in EDITS:
    n = src.count(old)
    if n != 1: abort("anchor x%d (want 1): %r" % (n, old[:46]))
    src = src.replace(old, new, 1)
if DRY:
    print("would apply 4 edits (DEFAULT_INFERENCE, localStorage init, persist effect, Reset btn)")
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - AutopilotPanel.tsx: settings persist + Reset (.bak -> %s)" % BAK.name)
