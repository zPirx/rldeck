import { useCallback, useEffect, useState } from "react";

const KEY     = "rldeck_last_trained_stack_v1";
const MAX     = 20;

function load(): string[] {
  try {
    const raw = localStorage.getItem(KEY);
    const p   = raw ? JSON.parse(raw) : [];
    return Array.isArray(p) ? p.filter((s: any) => typeof s === "string") : [];
  } catch { return []; }
}

function persist(s: string[]): void {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch {}
}

export function useLastTrainedStack() {
  const [stack, setStack] = useState<string[]>(load);

  useEffect(() => {
    const h = (e: StorageEvent) => { if (e.key === KEY) setStack(load()); };
    window.addEventListener("storage", h);
    return () => window.removeEventListener("storage", h);
  }, []);

  const push = useCallback((name: string | null | undefined) => {
    if (!name) return;
    setStack(prev => {
      const next = [name, ...prev.filter(n => n !== name)].slice(0, MAX);
      persist(next);
      return next;
    });
  }, []);

  const remove = useCallback((name: string | null | undefined) => {
    if (!name) return;
    setStack(prev => {
      if (!prev.includes(name)) return prev;
      const next = prev.filter(n => n !== name);
      persist(next);
      return next;
    });
  }, []);

  const top = stack.length > 0 ? stack[0] : null;

  const isTop = useCallback(
    (name: string | null | undefined) => !!(name && top === name),
    [top]
  );

  return { stack, top, push, remove, isTop };
}
