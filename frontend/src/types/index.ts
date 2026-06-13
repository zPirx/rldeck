// src/types/index.ts
import type { MetricPayload as HookMP, TrainingStatus as HookTS, ChartPoint as HookCP } from "../hooks/useMetricsSocket";

export interface Preset {
  name: string;
  path?: string;
  tags?: string[];
}

export type TrainingStatus = HookTS;
export type MetricPayload = HookMP;
export type ChartPoint = HookCP;

export interface LogsPayload {
  type: "logs";
  lines: string[];
}

export interface StatusPayload extends HookTS {
  type: "status";
}

export interface HeartbeatPayload {
  type: "heartbeat";
}

export interface RunFinishedPayload {
  type: "run_finished";
}

export type WsMessage =
  | MetricPayload
  | LogsPayload
  | StatusPayload
  | HeartbeatPayload
  | RunFinishedPayload;
