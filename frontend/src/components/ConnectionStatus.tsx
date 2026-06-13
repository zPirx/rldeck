// frontend/src/components/ConnectionStatus.tsx
//
// Offline / reconnecting banner. Shown when the WebSocket is down.
// Polls GET /health every 5s to distinguish "backend offline" from
// "WS proxy issue" so the user gets actionable context.

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

interface HealthResponse {
  ok:          boolean;
  trainer:     "running" | "idle";
  ws_clients:  number;
  active_run:  string | null;
  preset_name: string | null;
}

interface ConnectionStatusProps {
  connected:    boolean;
  reconnecting: boolean;
}

export function ConnectionStatus({ connected, reconnecting }: ConnectionStatusProps) {
  const [health, setHealth]     = useState<HealthResponse | null>(null);
  const [backendUp, setBackendUp] = useState(true);

  // Poll /health every 5s when disconnected
  useEffect(() => {
    if (connected) {
      setBackendUp(true);
      return;
    }
    let cancelled = false;

    const poll = async () => {
      try {
        const res = await fetch("/api/health", { signal: AbortSignal.timeout(3000) });
        if (!cancelled) {
          if (res.ok) {
            setHealth(await res.json());
            setBackendUp(true);
          } else {
            setBackendUp(false);
          }
        }
      } catch {
        if (!cancelled) setBackendUp(false);
      }
    };

    poll();
    const id = setInterval(poll, 5000);
    return () => { cancelled = true; clearInterval(id); };
  }, [connected]);

  if (connected) return null;

  const message = !backendUp
    ? "Backend offline — start uvicorn, then reload"
    : reconnecting
    ? "WebSocket disconnected — reconnecting…"
    : "Connecting to backend…";

  const hint = !backendUp
    ? "python -m uvicorn apps.rldeck.api.main:app --reload --port 8000"
    : null;

  return (
    <div
      className={cn("connection-status-banner", !backendUp && "connection-status-banner--error")}
      role="status"
      aria-live="polite"
    >
      <span className="connection-status-dot" />
      <span className="connection-status-message">{message}</span>
      {hint && (
        <code className="connection-status-hint">{hint}</code>
      )}
    </div>
  );
}
