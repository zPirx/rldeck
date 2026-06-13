#!/usr/bin/env python3
"""Run: conda run -n rldeck python debug_start.py"""
import urllib.request, urllib.error, json, sys

preset = sys.argv[1] if len(sys.argv) > 1 else "webui_test_v1"

# 1. Check the preset resolves
try:
    url = f"http://localhost:8000/api/train/presets/{preset}/yaml"
    with urllib.request.urlopen(url, timeout=5) as r:
        body = json.loads(r.read())
        print(f"Preset YAML keys: {list(body.keys()) if isinstance(body, dict) else 'raw:' + str(body)[:200]}")
except Exception as e:
    print(f"Preset fetch failed: {e}")

# 2. Call /api/train/start and capture full error body
try:
    url = f"http://localhost:8000/api/train/start?preset_name={preset}"
    req = urllib.request.Request(url, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        print(f"Start OK: {r.read().decode()}")
except urllib.error.HTTPError as e:
    body = e.read().decode()
    print(f"HTTP {e.code} from /api/train/start:")
    try:
        detail = json.loads(body)
        print(json.dumps(detail, indent=2))
    except Exception:
        print(body[:2000])
except Exception as e:
    print(f"Request error: {e}")
