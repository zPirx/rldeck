// frontend/src/components/studio/WheelInput.tsx
// Number input with mousewheel adjustment and Shift/Ctrl modifier support.
// Attaches a non-passive wheel listener so e.preventDefault() works,
// preventing the parent scroll container from scrolling during value adjustment.

import React, { useRef, useEffect, useCallback } from "react";

interface WheelInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  step?: number;
  shiftStep?: number;
  ctrlShiftStep?: number;
  decimals?: number;
  onValueChange: (value: string) => void;
}

export function WheelInput({
  step = 1,
  shiftStep,
  ctrlShiftStep,
  decimals = 2,
  onValueChange,
  value,
  className,
  ...rest
}: WheelInputProps) {
  const ref = useRef<HTMLInputElement>(null);

  const adjust = useCallback((delta: number, shift: boolean, ctrlShift: boolean) => {
    const current = parseFloat(String(value ?? "0")) || 0;
    let s = step;
    if (ctrlShift && ctrlShiftStep !== undefined) s = ctrlShiftStep;
    else if (shift && shiftStep !== undefined) s = shiftStep;
    const next = current + delta * s;
    const str = decimals === 0
      ? String(Math.round(next))
      : next.toFixed(decimals).replace(/\.?0+$/, "");
    onValueChange(str);
  }, [value, step, shiftStep, ctrlShiftStep, decimals, onValueChange]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const handler = (e: WheelEvent) => {
      e.preventDefault();
      e.stopPropagation();
      const dir = e.deltaY < 0 ? 1 : -1;
      adjust(dir, e.shiftKey, e.ctrlKey && e.shiftKey);
    };
    el.addEventListener("wheel", handler, { passive: false });
    return () => el.removeEventListener("wheel", handler);
  }, [adjust]);

  return (
    <input onWheel={e => e.stopPropagation()}
      ref={ref}
      type="number"
      value={value}
      className={className}
      onChange={e => onValueChange(e.target.value)}
      {...rest}
    />
  );
}
