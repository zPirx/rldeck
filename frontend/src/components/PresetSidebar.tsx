// src/components/PresetSidebar.tsx
import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Preset } from "@/types";

interface PresetSidebarProps {
  selected: string | null;
  onSelect: (name: string) => void;
}

export function PresetSidebar({ selected, onSelect }: PresetSidebarProps) {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [query, setQuery] = useState("");

  useEffect(() => {
    fetch("/api/train/presets")
      .then((r) => r.json())
      .then((data: Preset[]) => setPresets(data))
      .catch(console.error);
  }, []);

  const filtered = presets.filter((p) =>
    p.name.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <aside className="w-64 flex flex-col bg-surface border-r border-border shrink-0">
      {/* Header */}
      <div className="px-3 py-2 border-b border-border">
        <p className="text-[10px] font-bold uppercase tracking-widest text-muted mb-2">
          Presets
        </p>
        <div className="flex items-center gap-2 px-2 py-1.5 rounded bg-bg border border-border">
          <Search size={11} className="text-muted shrink-0" />
          <input
            className="bg-transparent text-[11px] font-mono text-slate-300 outline-none w-full placeholder:text-muted"
            placeholder="filter…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto p-2 flex flex-col gap-0.5">
        {filtered.length === 0 && (
          <p className="text-[10px] text-muted px-2 py-3">No presets found.</p>
        )}
        {filtered.map((p) => (
          <button
            key={p.name}
            onClick={() => onSelect(p.name)}
            className={cn(
              "text-left px-3 py-1.5 rounded text-[11px] font-mono truncate border transition-colors",
              selected === p.name
                ? "text-accent bg-accent/5 border-accent/20"
                : "text-slate-400 border-transparent hover:bg-slate-800 hover:text-slate-200"
            )}
            title={p.name}
          >
            {p.name}
          </button>
        ))}
      </div>
    </aside>
  );
}
