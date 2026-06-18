import { useEffect, useState } from "react";
import { Trash2, Star } from "lucide-react";

export function LoadLayoutDialog({ layouts, onLoad, onDelete, onCancel }: any) {
  const [defaultLayout, setDefaultLayout] = useState("");

  useEffect(() => {
    fetch("/api/settings").then(r => r.json()).then(d => setDefaultLayout(d.startup_layout || "")).catch(() => {});

    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onCancel]);

  const handleSetDefault = (name: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const newDef = defaultLayout === name ? "" : name;
    setDefaultLayout(newDef);
    fetch("/api/settings").then(r => r.json()).then(settings => {
      settings.startup_layout = newDef;
      return fetch("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(settings) });
    }).catch(() => {});
  };

  const layoutNames = Object.keys(layouts);

  return (
    <div className="confirm-backdrop" onClick={onCancel}>
      <div className="confirm-dialog" onClick={e => e.stopPropagation()} style={{ minWidth: 320, maxWidth: 400 }}>
        <div className="confirm-content" style={{ textAlign: "left" }}>
          <div className="confirm-message" style={{ marginBottom: 12 }}>Load Layout</div>
          {layoutNames.length === 0 ? (
            <div className="confirm-detail">No saved layouts found.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 4, maxHeight: 300, overflowY: "auto" }}>
              {layoutNames.map(name => (
                <div key={name} style={{ display: "flex", alignItems: "center", gap: 8, padding: "6px 8px", background: "var(--surface2)", borderRadius: 4, border: "1px solid var(--border2)" }}>
                  <span style={{ flex: 1, fontSize: 11, color: "var(--text)", fontFamily: "var(--font-mono)", cursor: "pointer" }} onClick={() => onLoad(name)}>
                    {name}
                  </span>

                  <button className="icon-btn" style={{ border: "none", color: defaultLayout === name ? "var(--accent)" : "var(--text3)", width: 24, height: 24 }} onClick={(e) => handleSetDefault(name, e)} title={defaultLayout === name ? "Current Startup Layout" : "Set as Startup Layout"}>
                    <Star size={12} fill={defaultLayout === name ? "currentColor" : "none"} />
                  </button>

                  <button className="icon-btn" style={{ border: "none", color: "var(--danger)", width: 24, height: 24 }} onClick={(e) => { e.stopPropagation(); onDelete(name); }} title="Delete Layout">
                    <Trash2 size={12} />
                  </button>
                  <button className="action-btn action-btn--primary" style={{ padding: "4px 10px" }} onClick={() => onLoad(name)}>Load</button>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="confirm-actions" style={{ marginTop: 8 }}>
          <button className="confirm-btn confirm-btn--cancel" onClick={onCancel}>Close</button>
        </div>
      </div>
    </div>
  );
}
