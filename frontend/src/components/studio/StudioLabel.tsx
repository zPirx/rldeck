import React from "react";
import { Tooltip } from "@/components/Tooltip";
import { PARAM_MAP } from "@/lib/params";

export function StudioFieldLabel({ path, label }: { path?: string, label: string }) {
  const tooltip = path ? PARAM_MAP[path]?.tooltip : undefined;
  if (!tooltip) return <label className="studio-field-label">{label}</label>;
  return (
    <Tooltip text={tooltip} position="top">
      <label className="studio-field-label" style={{ cursor: "help", borderBottom: "1px dotted var(--border2)", paddingBottom: 1 }}>{label}</label>
    </Tooltip>
  );
}

export function StudioRowLabel({ path, label }: { path?: string, label: string }) {
  const tooltip = path ? PARAM_MAP[path]?.tooltip : undefined;
  if (!tooltip) return <span className="studio-label">{label}</span>;
  return (
    <Tooltip text={tooltip} position="top" align="left">
      <span className="studio-label" style={{ cursor: "help", borderBottom: "1px dotted var(--border2)", paddingBottom: 1 }}>{label}</span>
    </Tooltip>
  );
}
