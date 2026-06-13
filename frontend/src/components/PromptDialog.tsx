import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

interface PromptDialogProps {
  title: string;
  message?: string;
  placeholder?: string;
  defaultValue?: string;
  confirmLabel?: string;
  cancelLabel?: string;
  onConfirm: (val: string) => void;
  onCancel: () => void;
}

export function PromptDialog({
  title, message, placeholder, defaultValue = "", confirmLabel = "Save", cancelLabel = "Cancel", onConfirm, onCancel,
}: PromptDialogProps) {
  const [val, setVal] = useState(defaultValue);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => { inputRef.current?.focus(); },[]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
      if (e.key === "Enter" && val.trim()) onConfirm(val.trim());
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onConfirm, onCancel, val]);

  return (
    <div className="confirm-backdrop" onClick={onCancel}>
      <div className="confirm-dialog" onClick={e => e.stopPropagation()} style={{ minWidth: 300 }}>
        <div className="confirm-content" style={{ textAlign: "left" }}>
          <div className="confirm-message" style={{ marginBottom: 8 }}>{title}</div>
          {message && <div className="confirm-detail" style={{ marginBottom: 12 }}>{message}</div>}
          <input
            ref={inputRef}
            className="st-input"
            style={{ width: "100%", fontSize: 12, padding: "8px 10px" }}
            placeholder={placeholder}
            value={val}
            onChange={e => setVal(e.target.value)}
          />
        </div>
        <div className="confirm-actions">
          <button className="confirm-btn confirm-btn--cancel" onClick={onCancel}>{cancelLabel}</button>
          <button className="confirm-btn confirm-btn--default" disabled={!val.trim()} onClick={() => onConfirm(val.trim())}>{confirmLabel}</button>
        </div>
      </div>
    </div>
  );
}
