// frontend/src/lib/compatibility.ts
// Conflict rules for the Studio UI.

export interface StudioConfig {
  algorithm:           string;
  noisy_layers:        number;
  dueling:             boolean;
  c51:                 boolean;
  per_enabled:         boolean;
  parallelism_enabled: boolean;
  // Per-extractor presence (replaces binary perception field)
  has_danger_sensor:   boolean;
  has_food_sensor:     boolean;
  has_body_sensor:     boolean;
  has_grid_image:      boolean;
  has_opponent_sensor: boolean;
  has_attention_input: boolean;
  // Derived helpers
  perception: "vectors" | "image";  // "image" when GridImage-v1 is active
  attention:  boolean;               // true when AttentionInput-v1 is active
}

export interface Conflict {
  field:    string;
  reason:   string;
  severity: "error" | "warning" | "info";
}

export interface CompatibilityRule {
  id:        string;
  level:     1 | 2 | 3;
  title:     string;
  condition: (c: StudioConfig) => boolean;
  disables:  string[];
  reason:    string;
}

function levelToSeverity(level: 1 | 2 | 3): Conflict["severity"] {
  if (level === 1) return "error";
  if (level === 2) return "warning";
  return "info";
}

export const RULES: CompatibilityRule[] = [

  // ── Level 1: hard errors ─────────────────────────────────────────────────

  {
    id:    "ppo_with_dqn_params",
    level: 1,
    title: "PPO with DQN-specific parameters",
    condition: c => c.algorithm === "ppo",
    disables: [
      "per_alpha", "per_beta_start", "per_beta_steps",
      "noisy_layers", "epsilon_start", "epsilon_end", "epsilon_decay_rate",
      "dueling", "num_atoms", "v_min", "v_max",
      "n_step", "target_network_update_tau", "target_update_freq_steps",
    ],
    reason: "PPO is on-policy — no replay buffer, no epsilon-greedy, no DQN heads.",
  },

  {
    id:    "c51_outside_rainbow",
    level: 1,
    title: "C51 parameters outside Rainbow",
    condition: c => c.algorithm !== "rainbow" && c.c51,
    disables: ["num_atoms", "v_min", "v_max"],
    reason: "C51 distributional RL is only available with Rainbow.",
  },

  {
    id:    "unregistered_algorithm",
    level: 1,
    title: "Algorithm not registered",
    condition: c => !["ddqn_per", "rainbow", "maddpg", "ppo", "qmix"].includes(c.algorithm),
    disables: [],
    reason: "Valid algorithms: ddqn_per, rainbow, maddpg, ppo, qmix.",
  },

  {
    id:    "image_with_attention",
    level: 1,
    title: "Grid Image with Attention Input",
    condition: c => c.has_grid_image && c.has_attention_input,
    disables: ["__extractor_AttentionInput-v1__"],
    reason: "Attention requires flat feature vectors and cannot process CNN spatial features.",
  },

  // ── Level 2: well-known foot-guns ────────────────────────────────────────

  {
    id:    "rainbow_with_vec_env_and_per",
    level: 2,
    title: "Rainbow + parallelism + PER",
    condition: c => c.algorithm === "rainbow" && c.parallelism_enabled && c.per_enabled,
    disables: [],
    reason: "Hard target updates across parallel workers corrupt the C51 projection.",
  },

  // ── Level 3: informational ────────────────────────────────────────────────

  {
    id:    "hybrid_mode_active",
    level: 3,
    title: "Hybrid perception (CNN + vectors)",
    condition: c => c.has_grid_image && (c.has_danger_sensor || c.has_food_sensor || c.has_body_sensor),
    disables: [],
    reason: "Hybrid mode: grid image + vector sensors active. Requires a network builder that supports dict inputs.",
  },

];

export function getDisabledReason(fieldKey: string, config: StudioConfig): string | null {
  for (const rule of RULES) {
    if (rule.condition(config) && rule.disables.includes(fieldKey)) return rule.reason;
  }
  return null;
}

export function isDisabled(fieldKey: string, config: StudioConfig): boolean {
  return getDisabledReason(fieldKey, config) !== null;
}

export function getConflicts(config: StudioConfig): Conflict[] {
  const conflicts: Conflict[] = [];
  for (const rule of RULES) {
    if (rule.condition(config)) {
      const severity = levelToSeverity(rule.level);
      if (rule.disables.length === 0) {
        conflicts.push({ field: rule.title, reason: rule.reason, severity });
      } else {
        for (const field of rule.disables) {
          conflicts.push({ field, reason: rule.reason, severity });
        }
      }
    }
  }
  return conflicts;
}

export function detectYamlConflicts(yamlObj: any): { field: string; message: string }[] {
  const conflicts: { field: string; message: string }[] = [];
  const hp   = yamlObj?.agent?.hyperparameters ?? {};
  const algo = yamlObj?.agent?.algorithm ?? "";

  if (algo === "ppo") {
    for (const f of ["per_alpha", "per_beta_start", "num_atoms", "noisy_layers", "epsilon_start", "dueling"]) {
      if (hp[f] !== undefined) {
        conflicts.push({ field: `agent.hyperparameters.${f}`, message: `PPO is on-policy — '${f}' has no effect.` });
      }
    }
  }
  if (algo !== "rainbow") {
    for (const f of ["num_atoms", "v_min", "v_max"]) {
      if (hp[f] !== undefined) {
        conflicts.push({ field: `agent.hyperparameters.${f}`, message: `'${f}' is Rainbow-only.` });
      }
    }
  }
  const validAlgos = ["ddqn_per", "rainbow", "maddpg", "ppo", "qmix"];
  if (algo && !validAlgos.includes(algo)) {
    conflicts.push({ field: "agent.algorithm", message: `Algorithm '${algo}' is not registered.` });
  }
  return conflicts;
}
