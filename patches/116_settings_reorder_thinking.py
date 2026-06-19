#!/usr/bin/env python3
"""116: reorder SettingsControls (thinking on top, UI bottom), fold inf-toggle into the budget slider, drop Top-P UI, relabel Compact."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre116.bak"

OLD = '''        {/* \u2500\u2500 Inference parameters \u2500\u2500 */}
        {[
          { label: "Temperature", key: "temperature" as const, min: 0,   max: 2,     step: 0.05 },
          { label: "Top-P",       key: "top_p"       as const, min: 0,   max: 1,     step: 0.05 },
          { label: "Max Tokens",  key: "max_tokens"  as const, min: 256, max: 16384, step: 256  },
          { label: "Compact at (tok)", key: "compact_threshold" as const, min: 2000, max: 60000, step: 1000 },
        ].map(p => (
          <div key={p.key} className="ap-inference-row">
            <span className="ap-inference-label">{p.label}</span>
            <input
              type="range" min={p.min} max={p.max} step={p.step}
              value={opts[p.key] as number}
              className="ap-inference-slider"
              onChange={e => onChange({ [p.key]: parseFloat(e.target.value) })}
            />
            <span className="ap-inference-val">{opts[p.key]}</span>
          </div>
        ))}

        {/* UI */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Input Rows</span>
          <input type="range" min={1} max={15} step={1}
            value={opts.input_rows}
            className="ap-inference-slider"
            onChange={e => onChange({ input_rows: parseInt(e.target.value) })}
          />
          <span className="ap-inference-val">{opts.input_rows}</span>
        </div>

        <div className="ap-inference-row">
          <span className="ap-inference-label">Chat Font</span>
          <input type="range" min={9} max={20} step={1}
            value={opts.chat_font_size}
            className="ap-inference-slider"
            onChange={e => onChange({ chat_font_size: parseInt(e.target.value) })}
          />
          <span className="ap-inference-val">{opts.chat_font_size}</span>
        </div>

        {/* Thinking mode */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Enable Thinking</span>
          <button
            className={cn("toggle-switch", opts.enable_thinking && "toggle-switch--on")}
            style={{ transform: "scale(0.85)", transformOrigin: "right" }}
            onClick={() => onChange({ enable_thinking: !opts.enable_thinking })}
          >
            <span className="toggle-knob" />
          </button>
        </div>

        {/* Thinking budget (only when thinking enabled) */}
        <div className="ap-inference-row" style={{
          backgroundColor: "var(--surface3)", borderRadius: 4, padding: "4px 8px", marginTop: 2,
          opacity: opts.enable_thinking ? 1 : 0.4,
          pointerEvents: opts.enable_thinking ? "auto" : "none",
          transition: "opacity 0.2s ease",
        }}>
          <span className="ap-inference-label" style={{ width: 80, fontSize: 8 }}>Thinking Budget</span>
          {opts.thinking_budget === -1 ? (
            <span className="ap-inference-val" style={{ flex: 1, textAlign: "left", color: "var(--text3)" }}>Unlimited</span>
          ) : (
            <input type="range" min={256} max={16384} step={256}
              value={opts.thinking_budget}
              className="ap-inference-slider"
              onChange={e => onChange({ thinking_budget: parseFloat(e.target.value) })}
            />
          )}
          {opts.thinking_budget !== -1 && <span className="ap-inference-val">{opts.thinking_budget}</span>}
          <label style={{ display: "flex", alignItems: "center", gap: 4, marginLeft: "auto", cursor: "pointer" }}>
            <span style={{ fontSize: 12, color: "var(--text3)", lineHeight: 1 }}>\u221e</span>
            <button
              className={cn("toggle-switch", opts.thinking_budget === -1 && "toggle-switch--on")}
              style={{ transform: "scale(0.7)", margin: 0 }}
              onClick={() => onChange({ thinking_budget: opts.thinking_budget === -1 ? 4096 : -1 })}
            >
              <span className="toggle-knob" />
            </button>
          </label>
        </div>'''

NEW = '''        {/* Thinking mode */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Enable Thinking</span>
          <button
            className={cn("toggle-switch", opts.enable_thinking && "toggle-switch--on")}
            style={{ transform: "scale(0.85)", transformOrigin: "right" }}
            onClick={() => onChange({ enable_thinking: !opts.enable_thinking })}
          >
            <span className="toggle-knob" />
          </button>
        </div>

        {/* Thinking budget (rightmost notch = unlimited) */}
        <div className="ap-inference-row" style={{
          backgroundColor: "var(--surface3)", borderRadius: 4, padding: "4px 8px", marginTop: 2,
          opacity: opts.enable_thinking ? 1 : 0.4,
          pointerEvents: opts.enable_thinking ? "auto" : "none",
          transition: "opacity 0.2s ease",
        }}>
          <span className="ap-inference-label" style={{ width: 80, fontSize: 8 }}>Thinking Budget</span>
          <input type="range" min={256} max={16384} step={256}
            value={opts.thinking_budget === -1 ? 16384 : opts.thinking_budget}
            className="ap-inference-slider"
            onChange={e => { const v = parseInt(e.target.value); onChange({ thinking_budget: v >= 16384 ? -1 : v }); }}
          />
          <span className="ap-inference-val">{opts.thinking_budget === -1 ? "\u221e" : opts.thinking_budget}</span>
        </div>

        {/* Inference parameters */}
        {[
          { label: "Compact at (tokens)", key: "compact_threshold" as const, min: 2000, max: 60000, step: 1000 },
          { label: "Max Tokens",  key: "max_tokens"  as const, min: 256, max: 16384, step: 256  },
          { label: "Temperature", key: "temperature" as const, min: 0,   max: 2,     step: 0.05 },
        ].map(p => (
          <div key={p.key} className="ap-inference-row">
            <span className="ap-inference-label">{p.label}</span>
            <input
              type="range" min={p.min} max={p.max} step={p.step}
              value={opts[p.key] as number}
              className="ap-inference-slider"
              onChange={e => onChange({ [p.key]: parseFloat(e.target.value) })}
            />
            <span className="ap-inference-val">{opts[p.key]}</span>
          </div>
        ))}

        {/* UI */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Input Rows</span>
          <input type="range" min={1} max={15} step={1}
            value={opts.input_rows}
            className="ap-inference-slider"
            onChange={e => onChange({ input_rows: parseInt(e.target.value) })}
          />
          <span className="ap-inference-val">{opts.input_rows}</span>
        </div>

        <div className="ap-inference-row">
          <span className="ap-inference-label">Chat Font</span>
          <input type="range" min={9} max={20} step={1}
            value={opts.chat_font_size}
            className="ap-inference-slider"
            onChange={e => onChange({ chat_font_size: parseInt(e.target.value) })}
          />
          <span className="ap-inference-val">{opts.chat_font_size}</span>
        </div>'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED AutopilotPanel.tsx from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1) -- cat -A 657,660 if tail differs" % n); return
    out = src.replace(OLD, NEW, 1)
    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: region reordered; thinking on top, budget-slider folds inf at max, Top-P dropped (%d lines). TS via Vite." % delta); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: settings reorder + budget-slider unlimited | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
