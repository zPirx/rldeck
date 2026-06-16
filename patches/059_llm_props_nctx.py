#!/usr/bin/env python3
"""patch059: GET /api/llm/server/props - surface real n_ctx for the context gauge denominator (degrades to None when server down)."""
import sys
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "apps/rldeck/api/routers/llm.py"
BAK = ROOT / "docs/.bak" / "llm.py.pre059.bak"

ANCHOR = '@router.post("/server/start")'

NEW_ROUTE = '''
@router.get("/server/props")
async def get_server_props():
    """patch059: surface real n_ctx from llama.cpp /props for the context gauge
    denominator. Degrades to n_ctx=None when the server is down (no 500)."""
    import json
    import asyncio
    import urllib.request

    base = os.environ.get("RLDECK_LLAMA_URL", "http://localhost:8080")

    def _fetch():
        with urllib.request.urlopen(f"{base}/props", timeout=3) as r:
            return json.loads(r.read().decode("utf-8"))

    try:
        data = await asyncio.to_thread(_fetch)
    except Exception:
        return {"running": False, "n_ctx": None}
    gen = data.get("default_generation_settings", {}) or {}
    n_ctx = gen.get("n_ctx", data.get("n_ctx"))
    return {"running": True, "n_ctx": n_ctx}


'''

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup at {BAK}")
            return
        TARGET.write_text(BAK.read_text())
        print(f"{CHECK} REVERTED llm.py from {BAK.name}")
        return

    src = TARGET.read_text()
    count = src.count(ANCHOR)
    if count != 1:
        print(f"{CROSS} ABORT (nothing written): anchor count {count} != 1 for {ANCHOR!r}")
        return
    if "/server/props" in src:
        print(f"{CROSS} ABORT (nothing written): /server/props already present (idempotent guard)")
        return

    new = src.replace(ANCHOR, NEW_ROUTE + ANCHOR, 1)

    try:
        ast.parse(new)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse failed: {e}")
        return

    added = new.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: would add GET /server/props (+{added} lines) to apps/rldeck/api/routers/llm.py")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: GET /server/props added to apps/rldeck/api/routers/llm.py (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
