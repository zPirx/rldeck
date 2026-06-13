#!/usr/bin/env python3
"""
rldeck WebSocket connection test.
Run with: conda run -n rldeck python debug_ws.py

Tests the actual WS connection to the running server and checks
why metrics + logs are not arriving.
"""

import sys
import asyncio
import json
import time
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
sys.path.insert(0, str(ROOT))

PASS = "  ✓"
FAIL = "  ✗"
WARN = "  ⚠"

# ── Test 1: Can we reach the HTTP server at all? ──────────────────────────────

print("\n══ 1. HTTP server reachability ══════════════════════════════════")
try:
    import urllib.request
    with urllib.request.urlopen("http://localhost:8000/api/train/status", timeout=3) as r:
        body = r.read().decode()
        print(f"{PASS} HTTP /api/train/status → {body[:100]}")
except Exception as e:
    print(f"{FAIL} Cannot reach HTTP server: {e}")
    print("       Is uvicorn running? Start it first, then run this script.")
    sys.exit(1)

# ── Test 2: WebSocket connection + message reception ─────────────────────────

print("\n══ 2. WebSocket connection test ═════════════════════════════════")

async def test_websocket():
    try:
        import websockets
    except ImportError:
        print(f"{WARN} websockets package not installed, using raw HTTP upgrade test")
        return await test_ws_raw()

    try:
        async with websockets.connect("ws://localhost:8000/ws/metrics", open_timeout=5) as ws:
            print(f"{PASS} WebSocket connected")
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
                data = json.loads(msg)
                print(f"{PASS} First message received: type={data.get('type')} keys={list(data.keys())}")
            except asyncio.TimeoutError:
                print(f"{WARN} No message received within 3s (server connected but silent)")
            try:
                msg2 = await asyncio.wait_for(ws.recv(), timeout=3.0)
                data2 = json.loads(msg2)
                print(f"{PASS} Second message: type={data2.get('type')}")
            except asyncio.TimeoutError:
                print(f"{WARN} No second message within 3s")
    except Exception as e:
        print(f"{FAIL} WebSocket connection failed: {type(e).__name__}: {e}")

async def test_ws_raw():
    """Fallback: test WS upgrade via raw HTTP."""
    import urllib.request
    req = urllib.request.Request(
        "http://localhost:8000/ws/metrics",
        headers={"Upgrade": "websocket", "Connection": "Upgrade",
                 "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ==",
                 "Sec-WebSocket-Version": "13"},
    )
    try:
        with urllib.request.urlopen(req, timeout=3):
            pass
    except urllib.error.HTTPError as e:
        if e.code == 101:
            print(f"{PASS} WS upgrade handshake accepted (101 Switching Protocols)")
        else:
            print(f"{FAIL} WS upgrade returned HTTP {e.code}")
    except Exception as e:
        print(f"{FAIL} WS raw test: {e}")

asyncio.run(test_websocket())

# ── Test 3: Check what useMetricsSocket expects vs what server sends ──────────

print("\n══ 3. Frontend socket hook analysis ════════════════════════════")

hook_path = ROOT / "frontend" / "src" / "hooks" / "useMetricsSocket.ts"
if not hook_path.exists():
    print(f"{WARN} useMetricsSocket.ts not found at {hook_path}")
else:
    src = hook_path.read_text(encoding="utf-8")
    print(f"{PASS} useMetricsSocket.ts found ({len(src)} chars)")

    # Check what message types the hook handles
    import re
    types_handled = re.findall(r'type\s*[=:=!]+\s*["\'](\w+)["\']', src)
    types_handled = sorted(set(types_handled))
    print(f"       Handles message types: {types_handled}")

    # Check WebSocket URL
    ws_urls = re.findall(r'ws[s]?://[^\s"\']+|new WebSocket\([^)]+\)', src)
    print(f"       WebSocket URL(s): {ws_urls}")

    # Check reconnect logic
    if "reconnect" in src.lower() or "retry" in src.lower():
        print(f"{PASS} Has reconnect logic")
    else:
        print(f"{WARN} No obvious reconnect logic found")

    # Check if it handles 'logs' type
    if '"logs"' in src or "'logs'" in src:
        print(f"{PASS} Handles 'logs' message type")
    else:
        print(f"{FAIL} Does NOT handle 'logs' message type — training log will always be empty!")

    # Check if it handles 'status' type
    if '"status"' in src or "'status'" in src:
        print(f"{PASS} Handles 'status' message type")
    else:
        print(f"{WARN} Does not handle 'status' message type")

# ── Test 4: Check LogTerminal component ──────────────────────────────────────

print("\n══ 4. LogTerminal component analysis ════════════════════════════")

log_path = ROOT / "frontend" / "src" / "components" / "workshop" / "LogTerminal.tsx"
if not log_path.exists():
    print(f"{WARN} LogTerminal.tsx not found")
else:
    src = log_path.read_text(encoding="utf-8")
    print(f"{PASS} LogTerminal.tsx found ({len(src)} chars)")

    if "externalLogs" in src:
        print(f"{PASS} Accepts externalLogs prop")
    else:
        print(f"{FAIL} No externalLogs prop — logs from WebSocket never reach the terminal!")

    if "logs" in src and ("useState" in src or "useEffect" in src):
        print(f"{PASS} Has local log state")

# ── Test 5: Check WorkshopTab passes logs to LogTerminal ─────────────────────

print("\n══ 5. WorkshopTab → LogTerminal wiring ══════════════════════════")

workshop_path = ROOT / "frontend" / "src" / "components" / "workshop" / "WorkshopTab.tsx"
if workshop_path.exists():
    src = workshop_path.read_text(encoding="utf-8")
    if "externalLogs" in src and "logs" in src:
        print(f"{PASS} WorkshopTab passes logs to LogTerminal via externalLogs")
    elif "LogTerminal" in src and "logs" in src:
        print(f"{WARN} WorkshopTab has LogTerminal and logs but check prop name")
    else:
        print(f"{FAIL} WorkshopTab may not be passing logs to LogTerminal")

# ── Test 6: Check App.tsx passes logs from hook to WorkshopTab ───────────────

print("\n══ 6. App.tsx → WorkshopTab logs wiring ═════════════════════════")

app_path = ROOT / "frontend" / "src" / "App.tsx"
if app_path.exists():
    src = app_path.read_text(encoding="utf-8")

    if "logs" in src and "WorkshopTab" in src:
        # Check if logs from hook are passed to WorkshopTab
        import re
        workshop_calls = re.findall(r'<WorkshopTab[^/]*/>', src, re.DOTALL)
        if not workshop_calls:
            workshop_calls = re.findall(r'<WorkshopTab[\s\S]*?(?:/>|</WorkshopTab>)', src)
        for call in workshop_calls[:1]:
            print(f"       WorkshopTab props: {call[:200]}")
            if "logs" in call:
                print(f"{PASS} logs prop passed to WorkshopTab")
            else:
                print(f"{FAIL} 'logs' prop NOT passed to WorkshopTab!")
                print(f"       The hook returns logs but WorkshopTab never receives them.")
    else:
        print(f"{WARN} Could not find logs/WorkshopTab wiring in App.tsx")
else:
    print(f"{WARN} App.tsx not found")

# ── Test 7: Check useMetricsSocket returns logs ───────────────────────────────

print("\n══ 7. useMetricsSocket logs return value ════════════════════════")

hook_path2 = ROOT / "frontend" / "src" / "hooks" / "useMetricsSocket.ts"
if hook_path2.exists():
    src = hook_path2.read_text(encoding="utf-8")
    if "return" in src and "logs" in src:
        # Find the return statement
        import re
        returns = re.findall(r'return\s*\{([^}]+)\}', src)
        for r in returns:
            if "logs" in r or "metrics" in r:
                print(f"       Return object: {r.strip()[:200]}")
                if "logs" in r:
                    print(f"{PASS} Hook returns logs")
                else:
                    print(f"{FAIL} Hook does NOT return logs in its return value!")
    else:
        print(f"{WARN} Could not find return statement with logs")

print("\n══ Done ══════════════════════════════════════════════════════════\n")
print("Next step: share the output of this script.")
print("Key things to look for:")
print("  - Test 2: does the WS actually connect?")
print("  - Test 3: does the hook handle 'logs' type?")
print("  - Test 6: does App.tsx pass logs to WorkshopTab?")
print("  - Test 7: does useMetricsSocket return logs?\n")
