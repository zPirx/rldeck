// src/components/Header.tsx
import { useState } from "react";
import { Play, Square, Wifi, WifiOff, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import type { TrainingStatus } from "@/types";

interface HeaderProps {
  status: TrainingStatus;
  connected: boolean;
  selectedPreset: string | null;
  onStart: () => Promise<void>;
  onStop: () => Promise<void>;
}

export function Header({
  status,
  connected,
  selectedPreset,
  onStart,
  onStop,
}: HeaderProps) {
  const isRunning = status.status === "running";
  const [stopping, setStopping] = useState(false);
  const [starting, setStarting] = useState(false);

  const handleStart = async () => {
    setStarting(true);
    try { await onStart(); } finally { setStarting(false); }
  };

  const handleStop = async () => {
    setStopping(true);
    try { await onStop(); } finally {
      // Keep spinner until WebSocket confirms idle
      setTimeout(() => setStopping(false), 3000);
    }
  };

  return (
    <header className="h-14 flex items-center justify-between px-6 bg-surface border-b border-border shrink-0">
      <div className="flex items-center gap-4">
        <h1 className="text-2xl font-bold tracking-tighter italic">
          <span className="text-accent text-glow">rl</span>
          <span className="text-white">deck</span>
        </h1>

        <div className="flex items-center gap-2 px-3 py-1 rounded-md text-[10px] font-mono bg-bg border border-border">
          <span
            className={cn(
              "w-2 h-2 rounded-full transition-colors",
              isRunning ? "bg-accent glow-accent animate-pulse" : "bg-muted"
            )}
          />
          <span className={isRunning ? "text-accent" : "text-muted"}>
            {stopping ? "STOPPING…" : isRunning ? `TRAINING · ${status.active_run ?? ""}` : "IDLE"}
          </span>
        </div>

        <div className={cn("flex items-center gap-1 text-[10px] font-mono",
          connected ? "text-muted" : "text-danger")}>
          {connected ? <Wifi size={12} /> : <WifiOff size={12} />}
          {connected ? "connected" : "reconnecting…"}
        </div>
      </div>

      <div className="flex items-center gap-2">
        {!isRunning && !stopping ? (
          <button
            onClick={handleStart}
            disabled={!selectedPreset || starting}
            className={cn(
              "flex items-center gap-1.5 px-4 py-1.5 rounded text-xs font-bold transition-all",
              selectedPreset && !starting
                ? "bg-accent text-black hover:brightness-110"
                : "bg-surface text-muted border border-border cursor-not-allowed opacity-50"
            )}
          >
            {starting ? <Loader2 size={12} className="animate-spin" /> : <Play size={12} />}
            {starting ? "STARTING…" : "START RUN"}
          </button>
        ) : (
          <button
            onClick={handleStop}
            disabled={stopping}
            className={cn(
              "flex items-center gap-1.5 px-4 py-1.5 rounded text-xs font-bold transition-all",
              stopping
                ? "bg-danger/50 text-white/50 cursor-not-allowed"
                : "bg-danger text-white hover:brightness-110"
            )}
          >
            {stopping ? <Loader2 size={12} className="animate-spin" /> : <Square size={12} />}
            {stopping ? "STOPPING…" : "ABORT"}
          </button>
        )}
      </div>
    </header>
  );
}
