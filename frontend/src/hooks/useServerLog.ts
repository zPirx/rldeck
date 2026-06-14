// frontend/src/hooks/useServerLog.ts
// patch036: ONE module-level buffer + ONE poller for /api/llm/server/logs.
// Survives component unmount (tab switches) and avoids the delta-endpoint
// being split between two independent pollers. Both the autopilot strip and
// LLMServerTab subscribe to this.
import { useEffect, useState } from "react";

let buffer: string[] = [];
const subs = new Set<(b: string[]) => void>();
let started = false;

function emit() { for (const s of subs) s(buffer); }

function startPolling() {
  if (started) return;
  started = true;
  const poll = async () => {
    const data = await fetch("/api/llm/server/logs").then(r => r.json()).catch(() => null);
    if (data?.lines?.length) { buffer = [...buffer, ...data.lines].slice(-2000); emit(); }
  };
  poll();
  setInterval(poll, 800);
}

export function useServerLog(): [string[], () => void] {
  const [lines, setLines] = useState<string[]>(buffer);
  useEffect(() => {
    startPolling();
    const cb = (b: string[]) => setLines(b);
    subs.add(cb);
    setLines(buffer);  // sync persisted buffer immediately on (re)mount
    return () => { subs.delete(cb); };
  }, []);
  const clear = () => { buffer = []; emit(); };
  return [lines, clear];
}
