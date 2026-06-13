import { useCallback, useEffect, useState } from "react";

const KEY = "rldeck_modified_presets_v1";

function load(): Record<string, boolean> {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : {};
  } catch { return {}; }
}

function persist(s: Record<string, boolean>): void {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch {}
}

export function useModifiedPresets() {
  const [state, setState] = useState<Record<string, boolean>>(load);

  useEffect(() => {
    const h = (e: StorageEvent) => { if (e.key === KEY) setState(load()); };
    window.addEventListener("storage", h);
    return () => window.removeEventListener("storage", h);
  }, []);

  const isModified = useCallback(
    (name: string | null | undefined) => !!(name && state[name]),
    [state]
  );

  const markModified = useCallback((name: string | null | undefined) => {
    if (!name) return;
    setState(prev => {
      if (prev[name]) return prev;
      const next = { ...prev, [name]: true };
      persist(next);
      return next;
    });
  }, []);

  const clearModified = useCallback((name: string | null | undefined) => {
    if (!name) return;
    setState(prev => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      persist(next);
      return next;
    });
  }, []);

  return { isModified, markModified, clearModified };
}
