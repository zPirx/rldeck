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
# 1. Restore YamlEditor Props in PresetStudio.tsx
# ════════════════════════════════════════════════════════════════════════════
print("=== 1: PresetStudio.tsx ===")
ps_file = SRC / "components" / "studio" / "PresetStudio.tsx"
ps_text = ps_file.read_text(encoding="utf-8")

bad_editor = "<YamlEditor presetName={selectedPreset} />"
good_editor = """<YamlEditor 
              value={yaml} 
              onChange={setYaml} 
              conflicts={allConflicts} 
              jumpToKey={lastPatchedKey} 
              presetName={selectedPreset} 
            />"""

if bad_editor in ps_text:
    ps_text = ps_text.replace(bad_editor, good_editor)
    wr(ps_file, ps_text)
else:
    print("  YamlEditor props already fixed.")

# ════════════════════════════════════════════════════════════════════════════
# 2. Persist Center Mode in WorkshopTab.tsx
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 2: WorkshopTab.tsx ===")
wt_file = SRC / "components" / "workshop" / "WorkshopTab.tsx"
wt_text = wt_file.read_text(encoding="utf-8")

bad_state = 'const [centerMode, setCenterMode] = useState<"dashboard" | "studio">("dashboard");'
good_state = 'const [centerMode, setCenterMode] = usePersistentState<"dashboard" | "studio">("rldeck_center_mode", "dashboard");'

if bad_state in wt_text:
    wt_text = wt_text.replace(bad_state, good_state)
    wr(wt_file, wt_text)
else:
    print("  CenterMode persistence already fixed.")

# ════════════════════════════════════════════════════════════════════════════
# 3. Deep Scrub Renderer Settings from all YAMLs
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 3: Scrubbing Renderer Settings ===")
removed_count = 0
targets = [ROOT / "configs" / "presets", ROOT / "configs" / "definitions"]

for target_dir in targets:
    if not target_dir.exists():
        continue
    
    # rglob("*.yaml") recursively finds everything in any subfolder
    for p in target_dir.rglob("*.yaml"):
        content = p.read_text(encoding="utf-8")
        if "renderer_settings:" in content or "renderer_config:" in content:
            lines = content.split('\n')
            out = []
            skip_indent = -1
            for line in lines:
                # Calculate indentation
                indent = len(line) - len(line.lstrip())
                
                # If we are currently skipping a block
                if skip_indent != -1:
                    # If it's a blank line or indented deeper, keep skipping
                    if line.strip() == "" or indent > skip_indent:
                        continue
                    # If we dropped back to the same or lesser indent, stop skipping
                    else:
                        skip_indent = -1
                
                # Check if this line starts the renderer block
                if "renderer_settings:" in line or "renderer_config:" in line:
                    skip_indent = indent
                    continue
                
                out.append(line)
            
            p.write_text('\n'.join(out), encoding="utf-8")
            removed_count += 1
            print(f"  Scrubbed: {p.relative_to(ROOT)}")

print(f"\nDone! Scrubbed renderer settings from {removed_count} YAML files.")
print("The Preset Studio and Monaco editor are now fully restored and persistent.")
