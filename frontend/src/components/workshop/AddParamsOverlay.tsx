// frontend/src/components/workshop/AddParamsOverlay.tsx
import React, { useState, useMemo } from "react";
import { cn } from "@/lib/utils";
import { PARAM_REGISTRY } from "@/lib/params";
import type { ParamDef } from "@/lib/params";

// Canonical category order — mirrors Preset Studio top-to-bottom
const CATEGORY_ORDER = [
  "Game & Environment",
  "Perception",
  "Algorithm & Network",
  "Training Budget",
];

interface Props {
  catalog:     ParamDef[];
  pinnedPaths: string[];
  onSave:      (paths: string[]) => void;
  onClose:     () => void;
}

export function AddParamsOverlay({ catalog, pinnedPaths, onSave, onClose }: Props) {
  const [search,   setSearch]   = useState("");
  const [category, setCategory] = useState("All");
  const [selected, setSelected] = useState<Set<string>>(new Set(pinnedPaths));

  const categories = ["All", ...CATEGORY_ORDER];

  // Items filtered by active pill + search
  const filtered = useMemo(() => {
    return catalog.filter(p => {
      const matchCat    = category === "All" || p.category === category;
      const matchSearch = !search
        || p.label.toLowerCase().includes(search.toLowerCase())
        || p.path.toLowerCase().includes(search.toLowerCase())
        || (p.tooltip ?? "").toLowerCase().includes(search.toLowerCase());
      return matchCat && matchSearch;
    });
  }, [catalog, category, search]);

  // Build grouped structure: [{category, items}] in canonical order
  const groups = useMemo(() => {
    const map = new Map<string, ParamDef[]>();
    for (const cat of CATEGORY_ORDER) map.set(cat, []);
    for (const p of filtered) {
      if (!map.has(p.category)) map.set(p.category, []);
      map.get(p.category)!.push(p);
    }
    return [...map.entries()]
      .filter(([, items]) => items.length > 0)
      .map(([cat, items]) => ({ cat, items }));
  }, [filtered]);

  const toggle = (path: string) => {
    setSelected(prev => {
      const next = new Set(prev);
      next.has(path) ? next.delete(path) : next.add(path);
      return next;
    });
  };

  const handleSave = () => {
    // Return paths in canonical PARAM_REGISTRY order
    const ordered = catalog.filter(p => selected.has(p.path)).map(p => p.path);
    onSave(ordered);
    onClose();
  };

  // Type badge colour
  const typeBadgeStyle = (type: string): React.CSSProperties => {
    const map: Record<string, string> = {
      number:          "var(--blue)",
      boolean:         "var(--accent)",
      select:          "var(--violet)",
      text:            "var(--text3)",
      extractor:       "var(--orange)",
      perception_type: "var(--pink)",
    };
    return { color: map[type] ?? "var(--text3)", fontSize: 8, fontFamily: "var(--font-mono)", opacity: 0.8, flexShrink: 0 };
  };

  return (
    <div className="overlay-backdrop" onClick={onClose}>
      <div className="add-params-overlay" onClick={e => e.stopPropagation()}>

        {/* Header */}
        <div className="overlay-header">
          <span className="overlay-title">Add / Remove Quick Parameters</span>
          <button className="icon-btn" onClick={onClose}>&#x2715;</button>
        </div>

        {/* Search + category pills */}
        <div className="overlay-filters">
          <input
            className="filter-input"
            style={{ width: "100%", paddingTop: 6, paddingBottom: 6 }}
            placeholder="Search parameters&#x2026;"
            value={search}
            onChange={e => setSearch(e.target.value)}
            autoFocus
          />
          <div className="overlay-cat-pills">
            {categories.map(cat => (
              <button
                key={cat}
                className={cn("pill", category === cat && "pill--active")}
                onClick={() => setCategory(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {/* Parameter list with sticky section headers */}
        <div className="overlay-param-list">
          {groups.length === 0 && (
            <div style={{ padding: 20, textAlign: "center", color: "var(--text3)", fontSize: 11 }}>
              No parameters match.
            </div>
          )}

          {groups.map(({ cat, items }) => (
            <React.Fragment key={cat}>
              {/* Sticky section separator — only shown in "All" view or when
                  multiple categories would appear (i.e. search hits across sections) */}
              {(category === "All" || groups.length > 1) && (
                <div className="overlay-section-header">{cat}</div>
              )}

              {items.map(p => {
                const on = selected.has(p.path);
                return (
                  <div
                    key={p.path}
                    className={cn("overlay-param-row", on && "overlay-param-row--selected")}
                    onClick={() => toggle(p.path)}
                  >
                    <div className={cn("overlay-check", on && "overlay-check--on")}>
                      {on && <span style={{ fontSize: 9, fontWeight: 700 }}>&#x2713;</span>}
                    </div>
                    <div className="overlay-param-info">
                      <span className="overlay-param-label">{p.label}</span>
                      <span className="overlay-param-path">{p.path}</span>
                    </div>
                    <span style={typeBadgeStyle(p.type)}>{p.type}</span>
                  </div>
                );
              })}
            </React.Fragment>
          ))}
        </div>

        {/* Footer */}
        <div className="overlay-footer">
          <span className="overlay-hint">
            {selected.size} parameter{selected.size !== 1 ? "s" : ""} selected
          </span>
          <button className="action-btn action-btn--ghost" onClick={onClose}>Cancel</button>
          <button className="action-btn action-btn--primary" onClick={handleSave}>Save</button>
        </div>
      </div>
    </div>
  );
}
