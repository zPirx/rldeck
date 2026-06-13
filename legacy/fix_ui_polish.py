import re, sys
from pathlib import Path

def find_root():
    p = Path.cwd()
    for _ in range(8):
        if (p / "frontend" / "src").exists(): return p
        p = p.parent
    return None

ROOT = find_root()
if not ROOT:
    print("ERROR: cannot find rldeck root"); sys.exit(1)
SRC = ROOT / "frontend" / "src"

def wr(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"  wrote  {path.relative_to(ROOT)}")

# ════════════════════════════════════════════════════════════════════════════
# 1. Update params.ts (Rich Tooltips & Full Section Names)
# ════════════════════════════════════════════════════════════════════════════
print("=== 1: params.ts ===")
wr(SRC / "lib" / "params.ts", r'''// frontend/src/lib/params.ts
export type ParamHandler = "patchYaml" | "patchPerceptionParam" | "patchPerceptionType" | "toggleExtractor";

export interface ParamDef {
  path:          string;
  label:         string;
  category:      string;
  section?:      string;
  games:         string[];
  type:          "number" | "boolean" | "select" | "text" | "perception_type" | "extractor";
  handler:       ParamHandler;
  options?:      string[];
  step?:         number;
  shiftStep?:    number;
  ctrlShiftStep?: number;
  decimals?:     number;
  min?:          number;
  max?:          number;
  tooltip:       string;
  tunable?:      boolean;
  ipcKey?:       string;
  metricKey?:    string;
  hasToggle?:    boolean;
  dependsOn?:    { path: string; value: string };
}

export const PARAM_REGISTRY: ParamDef[] = [
  // ── Game & Environment ──
  { path: "game_setup.grid_size", label: "Grid Size", category: "Game & Environment", section: "Grid Setup", games: ["*"], type: "select", handler: "patchYaml", options: ["8x8", "10x10", "15x15", "20x20"], tooltip: "Width x height dimensions of the game board." },
  
  { path: "game_setup.ruleset_settings.reward_food", label: "Reward: Food", category: "Game & Environment", section: "Core Rewards", games: ["snake"], type: "number", handler: "patchYaml", step: 0.5, shiftStep: 5, decimals: 2, tooltip: "Positive reward given to the agent when it successfully eats food.", tunable: true, ipcKey: "reward_food" },
  { path: "game_setup.ruleset_settings.reward_death", label: "Reward: Death", category: "Game & Environment", section: "Core Rewards", games: ["snake"], type: "number", handler: "patchYaml", step: 0.5, shiftStep: 5, decimals: 2, tooltip: "Negative penalty given to the agent when it dies (e.g., hits a wall or itself).", tunable: true, ipcKey: "reward_death" },
  { path: "game_setup.ruleset_settings.reward_step", label: "Reward: Step", category: "Game & Environment", section: "Core Rewards", games: ["snake"], type: "number", handler: "patchYaml", step: 0.01, shiftStep: 0.1, decimals: 3, tooltip: "Per-step reward (usually a tiny negative number) to encourage the agent to find food quickly rather than wandering aimlessly.", tunable: true, ipcKey: "reward_step" },
  { path: "game_setup.ruleset_settings.max_steps_food_factor", label: "Max Steps Factor", category: "Game & Environment", section: "Core Rewards", games: ["snake"], type: "number", handler: "patchYaml", step: 0.5, shiftStep: 2, decimals: 1, tooltip: "Multiplier for the grid area. The snake starves if it takes more than (W x H x factor) steps without eating.", tunable: true, ipcKey: "max_steps_food_factor" },
  
  { path: "game_setup.ruleset_settings.reward_closer", label: "Reward: Closer", category: "Game & Environment", section: "Heuristic Reward Shaping", games: ["snake"], type: "number", handler: "patchYaml", step: 0.005, decimals: 3, tooltip: "Small reward given if the agent's action moves it physically closer to the food.", tunable: true, ipcKey: "reward_closer" },
  { path: "game_setup.ruleset_settings.reward_further", label: "Reward: Further", category: "Game & Environment", section: "Heuristic Reward Shaping", games: ["snake"], type: "number", handler: "patchYaml", step: 0.005, decimals: 3, tooltip: "Small penalty given if the agent's action moves it further away from the food.", tunable: true, ipcKey: "reward_further" },
  { path: "game_setup.ruleset_settings.terminal_rewards_only", label: "Terminal Rewards Only", category: "Game & Environment", section: "Heuristic Reward Shaping", games: ["snake"], type: "boolean", handler: "patchYaml", tooltip: "If enabled, suppresses the closer/further rewards on the exact step the agent eats food to prevent double-rewarding.", tunable: true, ipcKey: "terminal_rewards_only" },
  { path: "game_setup.ruleset_settings.reward_survival_scaling", label: "Survival Bonus Scale", category: "Game & Environment", section: "Heuristic Reward Shaping", games: ["snake"], type: "number", handler: "patchYaml", step: 0.005, decimals: 4, min: 0, tooltip: "A survival bonus that scales up as the snake's body takes up more of the grid area. 0 means disabled.", tunable: true, ipcKey: "reward_survival_scaling" },
  
  { path: "game_setup.ruleset_settings.potential_based_shaping", label: "PBRS Shaping", category: "Game & Environment", section: "Potential-Based Reward Shaping", games: ["snake"], type: "boolean", handler: "patchYaml", tooltip: "Enable mathematical Potential-Based Reward Shaping (PBRS) which guarantees optimal policies aren't altered by the shaping rewards." },
  { path: "game_setup.ruleset_settings.pbrs_scale_factor", label: "PBRS Scale", category: "Game & Environment", section: "Potential-Based Reward Shaping", games: ["snake"], type: "number", handler: "patchYaml", step: 0.05, decimals: 2, min: 0, tooltip: "The multiplier scale factor for the PBRS difference calculation.", dependsOn: { path: "game_setup.ruleset_settings.potential_based_shaping", value: "true" } },
  
  { path: "training.curriculum.enabled", label: "Curriculum Enabled", category: "Game & Environment", section: "Curriculum Learning", games: ["*"], type: "boolean", handler: "patchYaml", tooltip: "Enable Curriculum Learning to gradually increase difficulty (e.g., spawn the snake larger) as the agent learns." },
  { path: "training.curriculum.rolling_window", label: "Rolling Window", category: "Game & Environment", section: "Curriculum Learning", games: ["*"], type: "number", handler: "patchYaml", step: 10, decimals: 0, min: 1, tooltip: "The number of recent episodes to average when checking if the agent passes the promotion threshold.", dependsOn: { path: "training.curriculum.enabled", value: "true" } },
  { path: "training.curriculum.promotion_window", label: "Promo Window", category: "Game & Environment", section: "Curriculum Learning", games: ["*"], type: "number", handler: "patchYaml", step: 10, decimals: 0, min: 1, tooltip: "How many episodes the agent must consistently score above the threshold before advancing to the next stage.", dependsOn: { path: "training.curriculum.enabled", value: "true" } },
  { path: "curriculum_stage", label: "Curriculum Stage", category: "Game & Environment", section: "Curriculum Learning", games: ["*"], type: "number", handler: "patchYaml", step: 1, decimals: 0, min: -1, tooltip: "The current active curriculum stage. Can be live-tuned to manually force difficulty up or down.", tunable: true, ipcKey: "curriculum_stage", metricKey: "curriculum_stage" },

  // ── Perception ──
  { path: "__perception_type__", label: "Input Mode", category: "Perception", section: "Neural Network Input Mode", games: ["*"], type: "perception_type", handler: "patchPerceptionType", options: ["CoreGrid-v1", "GridAsImage-v1"], tooltip: "Choose how the agent sees the game: Feature Vectors (hand-crafted numerical arrays) or Grid Image (raw pixels processed by a CNN)." },
  { path: "__extractor_CoreGrid-v1__", label: "Core Grid Extractor", category: "Perception", section: "Feature Extractors", games: ["snake"], type: "extractor", handler: "toggleExtractor", tooltip: "Basic vector features like raycasts for wall distances, current direction, and immediate danger.", dependsOn: { path: "__perception_type__", value: "CoreGrid-v1" } },
  { path: "__extractor_SnakeBody-v1__", label: "Snake Body Extractor", category: "Perception", section: "Feature Extractors", games: ["snake"], type: "extractor", handler: "toggleExtractor", tooltip: "Vector features related to the snake's own body, like tail distance and available space.", dependsOn: { path: "__perception_type__", value: "CoreGrid-v1" } },
  { path: "__extractor_Objective-v1__", label: "Objective Extractor", category: "Perception", section: "Feature Extractors", games: ["snake"], type: "extractor", handler: "toggleExtractor", tooltip: "Vector features related to the food, such as relative normalized position and angle.", dependsOn: { path: "__perception_type__", value: "CoreGrid-v1" } },
  
  { path: "use_pathfinding_to_tail_exists", label: "Tail Pathfinding", category: "Perception", section: "Vector Parameters", games: ["snake"], type: "boolean", handler: "patchPerceptionParam", tooltip: "Calculates a real-time BFS to determine if a clear path to the snake's tail exists. Very helpful for endgame survival.", dependsOn: { path: "__perception_type__", value: "CoreGrid-v1" } },
  { path: "use_fading_body", label: "Fading Body", category: "Perception", section: "CNN Parameters", games: ["snake"], type: "boolean", handler: "patchPerceptionParam", tooltip: "Colors older body segments progressively darker in the CNN image to give the network a sense of direction.", dependsOn: { path: "__perception_type__", value: "GridAsImage-v1" } },
  { path: "use_coord_conv", label: "CoordConv", category: "Perception", section: "CNN Parameters", games: ["snake"], type: "boolean", handler: "patchPerceptionParam", tooltip: "Appends explicit X and Y coordinate channels to the CNN grid, helping convolutional networks understand spatial positioning.", dependsOn: { path: "__perception_type__", value: "GridAsImage-v1" } },

  // ── Algorithm & Network ──
  { path: "agent.algorithm", label: "Algorithm", category: "Algorithm & Network", section: "Core Algorithm", games: ["*"], type: "select", handler: "patchYaml", options: ["dqn", "ddqn_per", "rainbow", "ppo", "maddpg", "qmix"], tooltip: "The primary Reinforcement Learning algorithm driving the agent." },
  
  { path: "agent.hyperparameters.num_atoms", label: "C51 Atoms", category: "Algorithm & Network", section: "C51 Distributional RL", games: ["*"], type: "number", handler: "patchYaml", step: 1, shiftStep: 10, decimals: 0, min: 2, tooltip: "The number of discrete bins used to model the probability distribution of future rewards.", dependsOn: { path: "agent.algorithm", value: "rainbow" } },
  { path: "agent.hyperparameters.v_min", label: "V-min", category: "Algorithm & Network", section: "C51 Distributional RL", games: ["*"], type: "number", handler: "patchYaml", step: 1, shiftStep: 5, decimals: 1, tooltip: "The minimum expected value bound for the C51 distribution.", dependsOn: { path: "agent.algorithm", value: "rainbow" } },
  { path: "agent.hyperparameters.v_max", label: "V-max", category: "Algorithm & Network", section: "C51 Distributional RL", games: ["*"], type: "number", handler: "patchYaml", step: 1, shiftStep: 5, decimals: 1, tooltip: "The maximum expected value bound for the C51 distribution.", dependsOn: { path: "agent.algorithm", value: "rainbow" } },
  
  { path: "agent.hyperparameters.noisy_layers", label: "NoisyNets", category: "Algorithm & Network", section: "Exploration", games: ["*"], type: "number", handler: "patchYaml", step: 1, decimals: 0, min: 0, tooltip: "Replaces traditional epsilon-greedy with Noisy Linear layers that learn to add mathematical noise to the network's weights for intrinsic exploration.", tunable: true, ipcKey: "noisy_layers", hasToggle: true },
  { path: "agent.hyperparameters.epsilon_start", label: "Epsilon Start", category: "Algorithm & Network", section: "Exploration", games: ["*"], type: "number", handler: "patchYaml", step: 0.05, decimals: 2, min: 0, max: 1, tooltip: "Initial chance (0.0 to 1.0) of taking a completely random action.", dependsOn: { path: "agent.hyperparameters.noisy_layers", value: "0" } },
  { path: "agent.hyperparameters.epsilon_end", label: "Epsilon End", category: "Algorithm & Network", section: "Exploration", games: ["*"], type: "number", handler: "patchYaml", step: 0.01, decimals: 3, min: 0, max: 1, tooltip: "The minimum floor that the exploration rate will decay to.", tunable: true, ipcKey: "epsilon", metricKey: "epsilon", dependsOn: { path: "agent.hyperparameters.noisy_layers", value: "0" } },
  { path: "agent.hyperparameters.epsilon_decay_rate", label: "Epsilon Decay Rate", category: "Algorithm & Network", section: "Exploration", games: ["*"], type: "number", handler: "patchYaml", step: 0.0001, decimals: 5, min: 0, max: 1, tooltip: "The multiplier applied to epsilon after every episode. E.g., 0.999 means it keeps 99.9% of its value.", tunable: true, ipcKey: "epsilon_decay_rate", dependsOn: { path: "agent.hyperparameters.noisy_layers", value: "0" } },
  
  { path: "agent.hyperparameters.learning_rate", label: "Learning Rate", category: "Algorithm & Network", section: "Core Hyperparameters", games: ["*"], type: "number", handler: "patchYaml", step: 0.0001, shiftStep: 0.001, decimals: 6, min: 0, tooltip: "The step size of the neural network optimizer. Lower is more stable but slower.", tunable: true, ipcKey: "learning_rate" },
  { path: "agent.hyperparameters.gamma", label: "Gamma (y)", category: "Algorithm & Network", section: "Core Hyperparameters", games: ["*"], type: "number", handler: "patchYaml", step: 0.01, decimals: 3, min: 0, max: 1, tooltip: "Discount factor for future rewards. 0.99 favors long-term planning, 0.5 favors immediate gratification.", tunable: true, ipcKey: "gamma" },
  { path: "agent.hyperparameters.n_step", label: "N-Step Returns", category: "Algorithm & Network", section: "Core Hyperparameters", games: ["*"], type: "number", handler: "patchYaml", step: 1, decimals: 0, min: 1, tooltip: "How many steps into the future the agent looks to assign rewards before bootstrapping its own value estimate.", tunable: true, ipcKey: "n_step" },
  { path: "agent.hyperparameters.target_network_update_tau", label: "Target Tau", category: "Algorithm & Network", section: "Core Hyperparameters", games: ["*"], type: "number", handler: "patchYaml", step: 0.01, decimals: 3, min: 0, max: 1, tooltip: "Soft-update factor for syncing the Target Network. 1.0 means an instant hard copy." },
  
  { path: "agent.hyperparameters.per_alpha", label: "PER Alpha", category: "Algorithm & Network", section: "Prioritized Experience Replay", games: ["*"], type: "number", handler: "patchYaml", step: 0.05, decimals: 2, min: 0, max: 1, tooltip: "How heavily to prioritize drawing surprising experiences from memory (0 = uniform random, 1 = strict priority)." },
  { path: "agent.hyperparameters.per_beta_start", label: "PER Beta Start", category: "Algorithm & Network", section: "Prioritized Experience Replay", games: ["*"], type: "number", handler: "patchYaml", step: 0.05, decimals: 2, min: 0, max: 1, tooltip: "Initial factor to correct the mathematical bias introduced by prioritized sampling." },
  { path: "agent.hyperparameters.per_beta_steps", label: "PER Beta Steps", category: "Algorithm & Network", section: "Prioritized Experience Replay", games: ["*"], type: "number", handler: "patchYaml", step: 100000, decimals: 0, min: 1, tooltip: "How many steps it takes for Beta to linearly anneal to 1.0." },

  // ── Training Budget ──
  { path: "training.num_episodes", label: "Num Episodes", category: "Training Budget", section: "Training Duration", games: ["*"], type: "number", handler: "patchYaml", step: 1000, shiftStep: 5000, decimals: 0, min: 1, tooltip: "The total target number of episodes to complete the run.", tunable: true, ipcKey: "total_episodes", metricKey: "episode_total" },
  
  { path: "training.parallelism.enabled", label: "Parallelism Enabled", category: "Training Budget", section: "Environment Parallelism", games: ["*"], type: "boolean", handler: "patchYaml", tooltip: "Spawns multiple game environments in Rust to collect training data in parallel simultaneously." },
  { path: "training.parallelism.num_envs", label: "N Environments", category: "Training Budget", section: "Environment Parallelism", games: ["*"], type: "number", handler: "patchYaml", step: 4, shiftStep: 16, decimals: 0, min: 1, tooltip: "The number of parallel environments to run.", dependsOn: { path: "training.parallelism.enabled", value: "true" } },
  
  { path: "training.device", label: "Device", category: "Training Budget", section: "Hardware Execution", games: ["*"], type: "select", handler: "patchYaml", options: ["gpu", "cpu", "auto"], tooltip: "Force execution on CPU or GPU. Auto will pick GPU if CUDA is available." },
  { path: "training.mixed_precision", label: "Mixed Precision", category: "Training Budget", section: "Hardware Execution", games: ["*"], type: "boolean", handler: "patchYaml", tooltip: "Use float16 precision for faster GPU matrix math and lower VRAM usage." },
  
  { path: "training.batch_size", label: "Batch Size", category: "Training Budget", section: "Memory & Optimization", games: ["*"], type: "number", handler: "patchYaml", step: 32, shiftStep: 128, decimals: 0, min: 1, tooltip: "The number of experiences pulled from the replay buffer per neural network optimization step." },
  { path: "training.train_frequency_steps", label: "Train Frequency", category: "Training Budget", section: "Memory & Optimization", games: ["*"], type: "number", handler: "patchYaml", step: 1, shiftStep: 10, decimals: 0, min: 1, tooltip: "How many environment steps the agent takes in the game before triggering a neural network optimization step.", tunable: true, ipcKey: "train_frequency_steps" },
  { path: "training.min_buffer_for_training", label: "Min Buffer Size", category: "Training Budget", section: "Memory & Optimization", games: ["*"], type: "number", handler: "patchYaml", step: 1000, shiftStep: 10000, decimals: 0, min: 1, tooltip: "The run will sit in a 'Warming Up' phase filling the memory buffer with random actions until it hits this threshold." },
  { path: "training.replay_buffer.type", label: "Buffer Type", category: "Training Budget", section: "Memory & Optimization", games: ["*"], type: "select", handler: "patchYaml", options: ["uniform", "prioritized"], tooltip: "Choose the data structure for the Replay Buffer." },
  { path: "training.replay_buffer.size", label: "Max Buffer Size", category: "Training Budget", section: "Memory & Optimization", games: ["*"], type: "number", handler: "patchYaml", step: 10000, shiftStep: 50000, decimals: 0, min: 1, tooltip: "The absolute maximum number of experiences held in RAM before the oldest ones are pushed out." },
];

export const ALL_TUNABLE_PARAMS = PARAM_REGISTRY.filter(p => p.tunable);
export const PARAM_MAP: Record<string, ParamDef> = {};
PARAM_REGISTRY.forEach(p => { PARAM_MAP[p.path] = p; });
''')

# ════════════════════════════════════════════════════════════════════════════
# 2. Update DynamicStudioSection.tsx (Render hasToggle on its own row)
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 2: DynamicStudioSection.tsx ===")
wr(SRC / "components" / "studio" / "DynamicStudioSection.tsx", r'''import React, { useMemo } from "react";
import { PARAM_REGISTRY } from "@/lib/params";
import { StudioSection } from "./StudioSection";
import { StudioRowLabel, StudioFieldLabel } from "./StudioLabel";
import { WheelInput } from "./WheelInput";
import { useParamDispatcher } from "@/hooks/useParamDispatcher";
import type { StudioState } from "./useStudioState";
import { isDisabled } from "@/lib/compatibility";

export function DynamicStudioSection({
  category, icon, defaultOpen = true, accent = false, studioState, activeGame
}: {
  category: string; icon?: React.ReactNode; defaultOpen?: boolean; accent?: boolean;
  studioState: StudioState; activeGame: string;
}) {
  const { getValue, setValue, handleWheel } = useParamDispatcher(studioState);

  const params = useMemo(() => {
    return PARAM_REGISTRY.filter(p => p.category === category && (p.games.includes("*") || p.games.includes(activeGame)));
  }, [category, activeGame]);

  if (params.length === 0) return null;

  const sections = useMemo(() => {
    const map = new Map<string, typeof params>();
    for (const p of params) {
      const s = p.section || "default";
      if (!map.has(s)) map.set(s, []);
      map.get(s)!.push(p);
    }
    return Array.from(map.entries());
  }, [params]);

  const renderInput = (p: typeof params[0]) => {
    const val = getValue(p.path);

    if (p.type === "perception_type") {
      const options = p.options ?? [];
      const current = val ?? options[0];
      return (
        <div className="studio-pill-group">
          {options.map(opt => (
            <button key={opt} className={`studio-pill ${current === opt ? "studio-pill--active" : ""}`} onClick={() => setValue(p.path, opt)}>
              {opt.includes("Image") ? "Grid Image (CNN)" : "Feature Vectors"}
            </button>
          ))}
        </div>
      );
    }

    if (p.type === "extractor" || p.type === "boolean") {
      const on = val === "true" || val === true;
      return (
        <button className={`toggle-switch ${on ? "toggle-switch--on" : ""}`} onClick={() => setValue(p.path, on ? "false" : "true")}>
          <span className="toggle-knob" />
        </button>
      );
    }

    if (p.type === "select") {
      return (
        <div className="studio-pill-group">
          {p.options?.map(opt => (
            <button key={opt} className={`studio-pill ${val === opt ? "studio-pill--active" : ""}`} onClick={() => setValue(p.path, opt)}>{opt}</button>
          ))}
        </div>
      );
    }

    return (
      <div onWheel={e => handleWheel(e as any, p.path)}>
        <WheelInput
          className="studio-input"
          value={val ?? ""}
          onValueChange={v => setValue(p.path, v)}
          step={p.step} shiftStep={p.shiftStep} ctrlShiftStep={p.ctrlShiftStep} decimals={p.decimals}
        />
      </div>
    );
  };

  return (
    <StudioSection title={category} icon={icon} defaultOpen={defaultOpen} accent={accent}>
      {sections.map(([secName, items]) => {
        // hasToggle numbers (like NoisyNets) are treated as rows so they get full width!
        const rows = items.filter(i => i.type === "boolean" || i.type === "select" || i.type === "perception_type" || i.type === "extractor" || i.hasToggle);
        const grids = items.filter(i => (i.type === "number" || i.type === "text") && !i.hasToggle);

        return (
          <React.Fragment key={secName}>
            {secName !== "default" && <div className="studio-subsection-label">{secName}</div>}

            {rows.map(p => {
              let disabled = isDisabled(p.path, studioState.config);
              let opacity = disabled ? 0.4 : 1;
              if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                disabled = true; opacity = 0.4;
              }
              
              // Special Layout for numbers with a toggle (NoisyNets)
              if (p.hasToggle) {
                  const val = getValue(p.path);
                  const isZero = val === "0" || val === 0 || !val;
                  return (
                    <div key={p.path} className="studio-row" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <StudioRowLabel path={p.path} label={p.label} />
                      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                        <button className={`toggle-switch ${!isZero ? "toggle-switch--on" : ""}`} onClick={() => setValue(p.path, isZero ? (p.step || 1) : 0)}>
                            <span className="toggle-knob" />
                        </button>
                        <div style={{ opacity: isZero ? 0.4 : 1, pointerEvents: isZero ? "none" : "auto", transition: "opacity 0.2s" }}>
                           <div onWheel={e => handleWheel(e as any, p.path)}>
                             <WheelInput className="studio-input studio-input--sm" value={val ?? ""} onValueChange={v => setValue(p.path, v)} step={p.step} shiftStep={p.shiftStep} ctrlShiftStep={p.ctrlShiftStep} decimals={p.decimals} />
                           </div>
                        </div>
                      </div>
                    </div>
                  );
              }

              // Standard row
              return (
                <div key={p.path} className="studio-row" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                  <StudioRowLabel path={p.path} label={p.label} />
                  {renderInput(p)}
                </div>
              );
            })}

            {grids.length > 0 && (
              <div className={grids.length >= 3 ? "studio-grid-3" : "studio-grid-2"}>
                {grids.map(p => {
                  let disabled = isDisabled(p.path, studioState.config);
                  let opacity = disabled ? 0.4 : 1;
                  if (p.dependsOn && getValue(p.dependsOn.path) !== String(p.dependsOn.value)) {
                    disabled = true; opacity = 0.4;
                  }

                  return (
                    <div key={p.path} className="studio-field" style={{ opacity, pointerEvents: disabled ? "none" : "auto", transition: "opacity 0.2s" }}>
                      <StudioFieldLabel path={p.path} label={p.label} />
                      {renderInput(p)}
                    </div>
                  );
                })}
              </div>
            )}
          </React.Fragment>
        );
      })}
    </StudioSection>
  );
}
''')

# ════════════════════════════════════════════════════════════════════════════
# 3. Fix PresetStudio.tsx (Monaco Flexbox 100% Height)
# ════════════════════════════════════════════════════════════════════════════
print("\n=== 3: PresetStudio.tsx ===")
ps_file = SRC / "components" / "studio" / "PresetStudio.tsx"
ps_text = ps_file.read_text(encoding="utf-8")

if 'className="studio-yaml-panel" style={{ width: `${100 - splitPos}%` }}' in ps_text:
    ps_text = ps_text.replace(
        'className="studio-yaml-panel" style={{ width: `${100 - splitPos}%` }}',
        'className="studio-yaml-panel" style={{ width: `${100 - splitPos}%`, height: "100%" }}'
    )
    wr(ps_file, ps_text)
else:
    print("  PresetStudio already has height: 100%")

print("\n============================================================")
print("Done! The UI polish is applied.")
print("Next: Inspect the UI. If it is flawless, we are ready for the Autopilot Bridge.")
print("============================================================")
