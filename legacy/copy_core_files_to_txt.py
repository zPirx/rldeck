import os

# organized from Orchestration -> Core -> Brains -> Perception -> Engine
TARGET_FILES = [
    # ── 1. ORCHESTRATION & REGISTRY (The Wiring) ──
    "src/training/session_builder.py",         # How the whole session is assembled
    "src/agents/agent_factory.py",             # How algorithms are turned into agents
    "src/core/component_registry.py",          # How string IDs map to classes

    # ── 2. CORE ABSTRACTIONS & SCHEMAS ──
    "src/core/base_agent.py",
    "src/core/base_agent_types.py",
    "src/core/base_algorithm.py",
    "src/core/protocols.py",
    "src/config/schema.py",                    # The Master Config Schema
    "src/models/model_configs.py",             # Network structure schemas
    "src/training/trainer_configs.py",         # Training loop schemas

    # ── 3. THE AGENTS (Algorithm Logic) ──
    # DQN & Rainbow
    "src/agents/dqn/dqn_agent.py",
    "src/agents/dqn/dqn_config.py",
    "src/agents/dqn/algorithms/ddqn_per.py",
    "src/agents/dqn/algorithms/rainbow.py",
    "src/agents/dqn/strategies/action_strategy.py",
    "src/agents/dqn/strategies/target_q_strategy.py",
    "src/agents/dqn/strategies/train_step_strategy.py",
    # PPO
    "src/agents/ppo/ppo_agent.py",
    "src/agents/ppo/ppo_algorithm.py",
    "src/agents/ppo/ppo_config.py",
    "src/agents/ppo/strategies/ppo_strategies.py",
    # MARL (Multi-Agent)
    "src/agents/marl/maddpg_agent.py",
    "src/agents/marl/maddpg_algorithm.py",
    "src/agents/marl/marl_agent_config.py",
    "src/agents/qmix/qmix_agent.py",
    "src/agents/qmix/qmix_algorithm.py",
    "src/agents/qmix/qmix_config.py",

    # ── 4. THE BRAIN (Neural Network Architectures) ──
    "src/models/model_factory.py",             # The entry point for NN creation
    "src/models/model_builders.py",            # Top-level NN assembly
    "src/models/architectures.py",             # Head logic (Dueling, C51, etc)
    "src/models/building_blocks.py",           # Specialized layers (NoisyNet, etc)
    "src/models/attention_mlp_model.py",       # Feature Attention logic

    # ── 5. PERCEPTION (Feature Extraction) ──
    "src/core/base_feature_extractor.py",
    "src/engine/features/composed_feature_extractor.py",
    "src/engine/features/attention_feature_extractor.py",
    "src/engine/features/scaling_wrapper_extractor.py",
    "src/engine/features/core_grid/extractor.py",
    "src/engine/features/snake_body/extractor.py",
    "src/engine/features/objective/extractor.py",
    "src/engine/features/multi_agent/extractor.py",

    # ── 6. EXPERIENCE STORAGE (Buffers) ──
    "src/core/replay_buffer.py",               # Python PER Buffer
    "src/core/n_step_transformer.py",          # Python N-Step logic
    "src/training/marl_replay_buffer.py",      # Multi-agent buffer
    "rldeck_engine/src/core/replay_buffer.rs", # Rust High-Perf Buffer
    "rldeck_engine/src/core/n_step.rs",        # Rust High-Perf N-Step

    # ── 7. THE TRAINING LOOPS ──
    "src/training/base_trainer.py",
    "src/training/on_policy_trainer.py",       # Primary loop (handles both policy types)
    "src/training/off_policy_trainer.py",
    "src/training/episode_runner.py",
    "src/training/metrics_manager.py",         # Metric calculation math
    "src/training/output_manager.py",
    "src/training/curriculum_manager.py",      # Difficulty scaling logic
    "src/training/adaptive_reward_manager.py", # Dynamic reward logic

    # ── 8. THE ENGINE & GAME RULES (The Environment) ──
    "src/engine/environments/rust_bridge.py",  # Bridge to Rust simulation
    "src/engine/environments/grid_world/grid_world_env.py",
    "src/engine/rulesets/snake/snake_ruleset.py",
    "src/engine/rulesets/snake/snake_ruleset_config.py",
    "rldeck_engine/src/games/snake/single.rs", # Rust Game Math (Single)
    "rldeck_engine/src/games/snake/multi.rs",  # Rust Game Math (Multi)
    "rldeck_engine/src/games/snake/config.rs"
]

OUTPUT_FILE = "rl_core_all.txt"

def merge_rl_files():
    print(f"Collecting RL core files into '{OUTPUT_FILE}'...\n")

    files_found = 0
    missing_files = []

    with open(OUTPUT_FILE, "w", encoding="utf-8") as outfile:
        for filepath in TARGET_FILES:
            if os.path.exists(filepath):
                print(f" ✓ Adding: {filepath}")
                outfile.write(f"\n{'='*80}\n")
                outfile.write(f"FILE: {filepath}\n")
                outfile.write(f"{'='*80}\n")

                try:
                    with open(filepath, "r", encoding="utf-8") as infile:
                        outfile.write(infile.read())
                except Exception as e:
                    outfile.write(f"\n[ERROR READING FILE: {e}]\n")

                outfile.write("\n\n")
                files_found += 1
            else:
                print(f" ⚠ Missing: {filepath}")
                missing_files.append(filepath)

    print(f"\n✅ Done! Combined {files_found} files into '{OUTPUT_FILE}'.")
    if missing_files:
        print(f"❌ {len(missing_files)} files were not found.")

if __name__ == "__main__":
    merge_rl_files()
