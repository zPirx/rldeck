// frontend/src/components/studio/StudioSection.tsx
import React, { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface Props {
  title: string;
  icon?: React.ReactNode;
  defaultOpen?: boolean;
  children: React.ReactNode;
  accent?: boolean;
}

export function StudioSection({ title, icon, defaultOpen = true, children, accent }: Props) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className={cn("studio-section", accent && "studio-section--accent")}>
      <button className="studio-section-header" onClick={() => setOpen(o => !o)}>
        {icon && <span className="studio-section-icon">{icon}</span>}
        <span className="studio-section-title">{title}</span>
        <span className="studio-section-chevron">
          {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        </span>
      </button>
      {open && <div className="studio-section-body">{children}</div>}
    </div>
  );
}
