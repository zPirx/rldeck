import { useState, useRef, useEffect } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/utils";

interface TooltipProps {
  text: string;
  children: React.ReactNode;
  position?: "top" | "bottom";
  align?: "center" | "left" | "right";
}

export function Tooltip({ text, children, position = "top", align = "center" }: TooltipProps) {
  const [visible, setVisible] = useState(false);
  const [coords, setCoords] = useState({ top: 0, left: 0 });
  const wrapperRef = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>();

  const show = () => {
    timer.current = setTimeout(() => {
      if (wrapperRef.current) {
        const rect = wrapperRef.current.getBoundingClientRect();
        let top = position === "top" ? rect.top - 5 : rect.bottom + 5;
        let left = align === "center" ? rect.left + rect.width / 2
                 : align === "left" ? rect.left : rect.right;

        setCoords({ top, left });
        setVisible(true);
      }
    }, 120);
  };

  const hide = () => { clearTimeout(timer.current); setVisible(false); };

  useEffect(() => { return () => clearTimeout(timer.current); },[]);

  return (
    <div className="tooltip-wrap" ref={wrapperRef} onMouseEnter={show} onMouseLeave={hide}>
      {children}
      {visible && createPortal(
        <div
          className={cn("tooltip-bubble", `tooltip-bubble--${position}`, `tooltip-bubble--${align}`)}
          style={{ position: 'fixed', top: coords.top, left: coords.left, zIndex: 99999 }}
        >
          {text}
        </div>,
        document.body
      )}
    </div>
  );
}
