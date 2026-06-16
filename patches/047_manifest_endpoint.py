#!/usr/bin/env python3
"""patch 047: GET /api/autopilot/manifest over store_cleanup.context_manifest (panel data path); no second data path."""
import sys, shutil, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHK, CRS, MAG = "\u2705", "\u274c", "\U0001f50d"

EDITS = [
    {
        "file": ROOT / "apps/rldeck/api/services/autopilot_manager.py",
        "anchor": "    async def _tool_context_manifest(self, args: Dict[str, Any]) -> Dict[str, Any]:",
        "insert": (
            "    def get_context_manifest(self) -> List[Dict[str, Any]]:\n"
            "        \"\"\"Public read for GET /api/autopilot/manifest (panel data path).\"\"\"\n"
            "        from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest\n"
            "        return context_manifest(self._session_id)\n"
            "\n"
        ),
    },
    {
        "file": ROOT / "apps/rldeck/api/routers/autopilot.py",
        "anchor": "@router.get(\"/system_prompt\")",
        "insert": (
            "@router.get(\"/manifest\")\n"
            "async def get_manifest():\n"
            "    \"\"\"Per-turn context manifest (state/dedup/pin) - the ONE data path the\n"
            "    Context Management panel reads. Reuses store_cleanup.context_manifest.\"\"\"\n"
            "    return {\"items\": get_manager().get_context_manifest()}\n"
            "\n\n"
        ),
    },
]


def build():
    plans = []
    for e in EDITS:
        f = e["file"]
        if not f.exists():
            print(f"{CRS} ABORT (nothing written): missing {f}")
            return None
        text = f.read_text()
        n = text.count(e["anchor"])
        if n != 1:
            print(f"{CRS} ABORT (nothing written): anchor x{n} != 1 in {f.name}: {e['anchor'][:48]}")
            return None
        new = text.replace(e["anchor"], e["insert"] + e["anchor"], 1)
        try:
            ast.parse(new)
        except SyntaxError as ex:
            print(f"{CRS} ABORT (nothing written): ast.parse failed {f.name}: {ex}")
            return None
        plans.append((f, text, new, e["insert"].count("\n")))
    return plans


def main(mode):
    if mode == "--revert":
        for e in EDITS:
            f = e["file"]
            bak = BAK / f"{f.name}.pre047.bak"
            if not bak.exists():
                print(f"{CRS} ABORT (nothing written): no backup {bak.name}")
                return 1
            shutil.copy2(bak, f)
            print(f"{CHK} reverted {f.name} <- {bak.name}")
        print(f"{CHK} REVERTED")
        return 0

    plans = build()
    if plans is None:
        return 1

    if mode == "--dry-run":
        for f, _, _, added in plans:
            print(f"{MAG} {f.name}: anchor x1, ast.parse OK, +{added} lines")
        print(f"{CHK} DRY RUN OK")
        return 0

    BAK.mkdir(parents=True, exist_ok=True)
    for f, old, new, added in plans:
        shutil.copy2(f, BAK / f"{f.name}.pre047.bak")
        f.write_text(new)
        print(f"{CHK} {f.name}: +{added} lines (backup {f.name}.pre047.bak)")
    print(f"{CHK} APPLIED")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "--apply"))
