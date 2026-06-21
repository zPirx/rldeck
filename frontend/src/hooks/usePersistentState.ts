import { useState, useEffect } from "react";

// Server-backed settings (data/user_config/settings.json via /api/settings).
// Drop-in for the old localStorage impl: same [state, set] signature, but values
// now survive a browser wipe / OS reboot. A module-level cache means all hooks
// share ONE GET; writes are full-blob read-modify-write (PUT replaces the file,
// so we always send the whole cache) and only fire on explicit set() - never on
// the load-driven hydrate, so defaults never clobber server state.

let _cache: Record<string, any> | null = null;
let _loaded = false;
const _pending: Record<string, any> = {};
let _inflight: Promise<void> | null = null;
let _putTimer: any = null;
let _attempts = 0;
const _subs = new Set<() => void>();

function ensureLoaded(): Promise<void> {
  if (_loaded) return Promise.resolve();
  if (!_inflight) {
    _inflight = fetch("/api/settings")
      .then((r) => r.json())
      .then((d) => {
        _cache = { ...(d || {}), ..._pending };
        _loaded = true;
        if (Object.keys(_pending).length) schedulePut();
        _subs.forEach((fn) => fn());
      })
      .catch(() => {
        // patch138: do NOT lock empty defaults on a failed load. On OS reboot
        // the backend may not serve /api/settings yet; one failed GET would
        // otherwise pin every key to its initialValue for the whole session
        // (sections re-open, LLM model + serverlog reset). Bounded retry.
        _inflight = null;
        if (_attempts++ < 12) {
          setTimeout(() => { ensureLoaded(); }, 700);
        } else {
          _cache = { ..._pending };
          _loaded = true;
        }
      });
  }
  return _inflight;
}

function schedulePut(): void {
  if (!_loaded) return;
  if (_putTimer) clearTimeout(_putTimer);
  _putTimer = setTimeout(() => {
    // PUT only the accumulated deltas; the backend deep-merges, so this writer
    // never clobbers keys it did not touch. Restore pending on failure.
    const delta = { ..._pending };
    if (!Object.keys(delta).length) return;
    for (const k of Object.keys(delta)) delete _pending[k];
    fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(delta),
    }).catch(() => { Object.assign(_pending, delta); });
  }, 400);
}

export function usePersistentState<T>(
  key: string,
  initialValue: T
): [T, (val: T | ((prev: T) => T)) => void] {
  const [state, setState] = useState<T>(initialValue);

  useEffect(() => {
    let alive = true;
    // Merge saved OBJECT values over the defaults so a field added to initialValue
    // later is never undefined on an already-persisted blob (scalars pass through).
    const merge = (v: any): T =>
      initialValue && typeof initialValue === "object" && !Array.isArray(initialValue) &&
      v && typeof v === "object" && !Array.isArray(v)
        ? ({ ...(initialValue as any), ...v } as T)
        : (v as T);
    ensureLoaded().then(() => {
      if (alive && _cache && key in _cache) setState(merge(_cache[key]));
    });
    const onChange = () => {
      if (_cache && key in _cache) setState(merge(_cache[key]));
    };
    _subs.add(onChange);
    return () => {
      alive = false;
      _subs.delete(onChange);
    };
  }, [key]);

  const set = (val: T | ((prev: T) => T)) => {
    setState((prev) => {
      const next = typeof val === "function" ? (val as (p: T) => T)(prev) : val;
      _pending[key] = next;
      if (_cache) _cache[key] = next;
      schedulePut();
      _subs.forEach((fn) => fn());
      return next;
    });
  };

  return [state, set];
}
