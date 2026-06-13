// frontend/src/components/studio/ConflictBadge.tsx
import React, { useState } from "react";
import { AlertTriangle } from "lucide-react";
import type { Conflict } from "@/lib/compatibility";

interface Props {
  conflicts: Conflict[];
  onAutofix?: () => void;
}

export function ConflictBadge({ conflicts, onAutofix }: Props) {
  const [expanded, setExpanded] = useState(false);
  if (conflicts.length === 0) return null;

  const errors   = conflicts.filter(c => c.severity === "error").length;
  const warnings = conflicts.filter(c => c.severity !== "error").length;

  return (
    <div className="conflict-badge-wrap">
      <button
        className={`conflict-badge ${errors > 0 ? "conflict-badge--error" : "conflict-badge--warn"}`}
        onClick={() => setExpanded(e => !e)}
        title="Click to see conflicts"
      >
        <AlertTriangle size={10} />
        {conflicts.length} conflict{conflicts.length !== 1 ? "s" : ""}
      </button>

      {expanded && (
        <div className="conflict-panel">
          <div className="conflict-panel-header">
            <span>Configuration Conflicts</span>
            {onAutofix && (
              <button className="conflict-autofix-btn" onClick={() => { onAutofix(); setExpanded(false); }}>
                Auto-fix all
              </button>
            )}
          </div>
          {conflicts.slice(0, 8).map((c, i) => (
            <div key={i} className={`conflict-item conflict-item--${c.severity}`}>
              <code className="conflict-field">{c.field}</code>
              <span className="conflict-reason">{c.reason}</span>
            </div>
          ))}
          {conflicts.length > 8 && (
            <div className="conflict-more">+{conflicts.length - 8} more</div>
          )}
        </div>
      )}
    </div>
  );
}
