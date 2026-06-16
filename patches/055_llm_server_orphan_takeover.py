#!/usr/bin/env python3
"""patch055: LLM panel orphan take-over - /server/start kills any running
llama-server (orphan incl.) then respawns so our Popen owns stdout (logs flow);
panel keeps Start enabled + relabels to Restart when orphaned. Gotcha: ASCII-exact
multi-line anchors; time/psutil already imported in llm.py."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAKDIR = ROOT / "docs" / ".bak"
PY  = ROOT / "apps/rldeck/api/routers/llm.py"
TSX = ROOT / "frontend/src/components/LLMServerTab.tsx"

EDITS = [
    (PY,
     '    if server_state.process and server_state.process.poll() is None:\n'
     '        raise HTTPException(status_code=400, detail="Server is already running.")\n',
     '    # patch055: take over instead of refusing - kill any running llama-server\n'
     '    # (ours OR an externally-started orphan) so our Popen owns stdout (logs flow).\n'
     '    _existing, _ = get_llama_process()\n'
     '    if _existing:\n'
     '        try:\n'
     '            _po = psutil.Process(_existing.pid)\n'
     '            for _ch in _po.children(recursive=True):\n'
     '                try: _ch.terminate()\n'
     '                except psutil.NoSuchProcess: pass\n'
     '            _po.terminate()\n'
     '            _, _alive = psutil.wait_procs([_po], timeout=5)\n'
     '            for _s in _alive:\n'
     '                try: _s.kill()\n'
     '                except psutil.NoSuchProcess: pass\n'
     '        except Exception:\n'
     '            pass\n'
     '        server_state.process = None\n'
     '        time.sleep(0.5)\n'),
    (TSX,
     '  uptime_s:  number | null;\n'
     '  error?:    string;\n',
     '  uptime_s:  number | null;\n'
     '  orphaned?: boolean;\n'
     '  error?:    string;\n'),
    (TSX,
     '          className={cn("llm-action-btn llm-action-btn--start", isRunning && "llm-action-btn--disabled")}\n'
     '          onClick={startServer}\n'
     '          disabled={isRunning || !command}\n'
     '          title={!command ? "Select a model first" : "Start llama.cpp server"}\n',
     '          className={cn("llm-action-btn llm-action-btn--start", (isRunning && !serverStatus.orphaned) && "llm-action-btn--disabled")}\n'
     '          onClick={startServer}\n'
     '          disabled={!command || (isRunning && !serverStatus.orphaned)}\n'
     '          title={!command ? "Select a model first" : (serverStatus.orphaned ? "Restart - capture logs (external server running)" : "Start llama.cpp server")}\n'),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    BAKDIR.mkdir(parents=True, exist_ok=True)

    if mode == "--revert":
        n = 0
        for path in {e[0] for e in EDITS}:
            bak = BAKDIR / (path.name + ".pre055.bak")
            if bak.exists():
                shutil.copy2(bak, path); n += 1
                print("  restored", path.name)
        print("\u2705 REVERTED (%d files)" % n)
        return

    new = {}
    for path in {e[0] for e in EDITS}:
        if not path.exists():
            print("\u274c ABORT (nothing written): missing %s" % path); sys.exit(1)
        new[path] = path.read_text()
    for (path, old, repl) in EDITS:
        c = new[path].count(old)
        print("  %-22s anchor count=%d (want 1)" % (path.name, c))
        if c != 1:
            print("\u274c ABORT (nothing written): anchor x%d in %s" % (c, path.name)); sys.exit(1)
        new[path] = new[path].replace(old, repl, 1)

    try:
        ast.parse(new[PY])
        print("  ast.parse llm.py OK")
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): ast.parse llm.py: %s" % e); sys.exit(1)

    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK")
        return

    for path, text in new.items():
        shutil.copy2(path, BAKDIR / (path.name + ".pre055.bak"))
        path.write_text(text)
        print("  patched %s (.bak saved)" % path.name)
    print("\u2705 APPLIED (2 files: llm.py, LLMServerTab.tsx)")

if __name__ == "__main__":
    main()
