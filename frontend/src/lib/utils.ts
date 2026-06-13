import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(n: number, decimals = 2): string {
  return n.toFixed(decimals);
}

export function logLevelClass(line: string): string {
  if (line.includes("ERROR") || line.includes("❌")) return "text-red-400";
  if (line.includes("WARNING") || line.includes("WARN")) return "text-yellow-400";
  if (line.includes("INFO")) return "text-slate-300";
  if (line.includes("DEBUG")) return "text-slate-500";
  return "text-slate-400";
}
