// frontend/src/hooks/useColumnResize.ts
// Provides per-column width state with drag-to-resize handles.
// Persists to localStorage via useLayout.

import { useRef, useCallback, useEffect } from "react";

export interface ColWidths { [key: string]: number }

const DEFAULTS: ColWidths = {
  id: 70, preset: 150, algo: 100, grid: 56,
  spark: 76, score: 54, avg: 44, eps: 60,
  dur: 68, date: 88, st: 22,
};

export function useColumnResize(
  stored: ColWidths,
  onSave: (w: ColWidths) => void,
) {
  const widths = { ...DEFAULTS, ...stored };
  const dragging = useRef<{ col: string; startX: number; startW: number } | null>(null);

  const onMouseDown = useCallback((e: React.MouseEvent, col: string) => {
    e.preventDefault();
    dragging.current = { col, startX: e.clientX, startW: widths[col] ?? DEFAULTS[col] ?? 80 };
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  }, [widths]);

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (!dragging.current) return;
      const { col, startX, startW } = dragging.current;
      const newW = Math.max(40, startW + e.clientX - startX);
      onSave({ ...widths, [col]: newW });
    };
    const onUp = () => {
      if (!dragging.current) return;
      dragging.current = null;
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
  }, [widths, onSave]);

  return { widths, onMouseDown };
}
