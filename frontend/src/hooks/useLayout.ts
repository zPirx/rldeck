import { useState, useCallback, useEffect } from "react";

export interface ColWidths { [key: string]: number }

export interface QuickParamGroup {
  id: string; name: string; isOpen: boolean; paths: string[];
}

export interface LayoutState {
  colWidths: ColWidths; presetWidth: number; autopilotWidth: number;
  autopilotExpanded: boolean; galleryHeight: number; visibleCols: string[];
  logPosition: "right" | "bottom"; logCollapsed: boolean;
  quickParamGroups: QuickParamGroup[]; selectedPreset: string | null;
  selectedRunId: string | null; qpHeight: number; tuningPanelHeight: number;
  tuningPinnedPaths: string[];
}

const DEFAULT_QP_GROUPS: QuickParamGroup[] =[
  { id: "g_algo", name: "Algorithm & Network", isOpen: true, paths: ["agent.algorithm", "agent.hyperparameters.learning_rate", "agent.hyperparameters.gamma", "agent.hyperparameters.n_step", "agent.hyperparameters.epsilon_start", "agent.hyperparameters.noisy_layers"] },
  { id: "g_budget", name: "Training Budget", isOpen: true, paths:["training.num_episodes", "training.train_frequency_steps", "training.summary_log_interval_episodes", "training.device", "training.mixed_precision", "training.batch_size", "training.min_buffer_for_training", "training.parallelism.enabled", "training.parallelism.num_envs"] },
  { id: "g_game", name: "Game & Environment", isOpen: true, paths:["game_setup.grid_size", "game_setup.ruleset_params.reward_food", "game_setup.ruleset_params.reward_death", "game_setup.ruleset_settings.terminal_rewards_only", "game_setup.ruleset_settings.reward_survival_scaling", "training.curriculum.enabled"] },
  { id: "g_perc", name: "Perception", isOpen: true, paths: ["use_pathfinding_to_tail_exists", "use_coord_conv", "use_fading_body"] }
];

const DEFAULTS: LayoutState = {
  presetWidth: 280, autopilotWidth: 300, autopilotExpanded: false, galleryHeight: 260,
  visibleCols: ["algo", "grid", "spark"], logPosition: "right", logCollapsed: false,
  colWidths: {}, selectedPreset: null, selectedRunId: null, qpHeight: 240,
  tuningPanelHeight: 300, quickParamGroups: DEFAULT_QP_GROUPS,
  tuningPinnedPaths:[
    "agent.hyperparameters.learning_rate", "agent.hyperparameters.epsilon_end", "training.train_frequency_steps", "training.num_episodes",
    "game_setup.ruleset_settings.reward_closer", "game_setup.ruleset_settings.reward_further", "game_setup.ruleset_settings.terminal_rewards_only", "game_setup.ruleset_settings.reward_survival_scaling"
  ],
};

const STORAGE_KEY = "rldeck_layout_v12"; // Bumped to force reset

function load(): LayoutState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...DEFAULTS };
    const stored = JSON.parse(raw);
    const merged = { ...DEFAULTS, ...stored };
    if (!merged.quickParamGroups || !Array.isArray(merged.quickParamGroups) || merged.quickParamGroups.length === 0) {
       merged.quickParamGroups = DEFAULT_QP_GROUPS;
    }
    return merged;
  } catch { return { ...DEFAULTS }; }
}

function save(state: LayoutState): void {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch {}
}

export function useLayout() {
  const [layout, setLayout] = useState<LayoutState>(load);
  const update = useCallback((patch: Partial<LayoutState>) => {
    setLayout(prev => { const next = { ...prev, ...patch }; save(next); return next; });
  },[]);
  useEffect(() => { save(layout); },[]);
  return { layout, update };
}
