#!/usr/bin/env python3
"""070: POST /api/autopilot/compact (compact-now) + single _build_connector path. Gotcha: leave loop's LLMError import (still used)."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "apps/rldeck/api/routers/autopilot.py"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "autopilot.py.pre070.bak"

CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

HELPER = (
    'def _build_connector(llm_endpoint: str):\n'
    '    """Single LLM-connector construction path - shared by the agent loop\n'
    '    and the /compact endpoint (one build algorithm, not two)."""\n'
    '    from src.services.llm.adapters.llama_cpp_adapter import LlamaCppAdapter\n'
    '    from src.services.llm.llm_connector import LLMConnector\n'
    '    return LLMConnector(adapter=LlamaCppAdapter(server_url=llm_endpoint))\n'
    '\n\n'
)

COMPACT_ROUTE = (
    '@router.post("/compact")\n'
    'async def compact_now():\n'
    '    """Force a compaction fold NOW (autopilot-header \'compact now\' button).\n'
    '    Reuses maybe_compact_history - NOT a second fold path."""\n'
    '    import os\n'
    '    manager = get_manager()\n'
    '    settings_raw = None\n'
    '    try:\n'
    '        settings_path = "workspace/sessions/.ui_settings.json"\n'
    '        if os.path.exists(settings_path):\n'
    '            with open(settings_path) as f:\n'
    '                settings_raw = json.load(f)\n'
    '    except Exception:\n'
    '        settings_raw = None\n'
    '    llm_endpoint = (settings_raw or {}).get("llm_endpoint", "http://127.0.0.1:8080")\n'
    '    connector = _build_connector(llm_endpoint)\n'
    '    await manager.maybe_compact_history(connector, None)\n'
    '    return {"ok": True}\n'
    '\n\n'
)

EDITS = [
    ("insert _build_connector helper",
     "async def _run_agent_loop(",
     HELPER + "async def _run_agent_loop(", 1),
    ("repoint loop to shared builder",
     "    adapter   = LlamaCppAdapter(server_url=llm_endpoint)\n    connector = LLMConnector(adapter=adapter)",
     "    connector = _build_connector(llm_endpoint)", 1),
    ("add POST /compact route",
     '@router.get("/summaries")',
     COMPACT_ROUTE + '@router.get("/summaries")', 1),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET)
        print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}"); return

    src = TARGET.read_text()
    out = src
    for label, old, new, want in EDITS:
        got = out.count(old)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): '{label}' anchor x{got}, expected x{want}"); return
        out = out.replace(old, new)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse failed: {e}"); return

    added = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 3/3 anchors matched, ast.parse OK, +{added} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 3 edits, +{added} lines (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
