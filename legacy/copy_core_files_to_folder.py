import os
import shutil

# The specific files containing the RL logic, buffer systems, and scoring
TARGET_FILES =[
    # ── Core RL Abstractions ──
    "src/core/base_agent.py",
    "src/core/base_agent_types.py",
    "src/core/base_algorithm.py",
    "src/core/protocols.py",

    # ── DQN & Rainbow (Off-Policy) ──
    "src/agents/dqn/dqn_agent.py",
    "src/agents/dqn/dqn_config.py",
    "src/agents/dqn/algorithms/ddqn_per.py",
    "src/agents/dqn/algorithms/rainbow.py",
    "src/agents/dqn/strategies/action_strategy.py",
    "src/agents/dqn/strategies/target_q_strategy.py",
    "src/agents/dqn/strategies/train_step_strategy.py",

    # ── PPO (On-Policy) ──
    "src/agents/ppo/ppo_agent.py",
    "src/agents/ppo/ppo_algorithm.py",
    "src/agents/ppo/ppo_config.py",
    "src/agents/ppo/strategies/ppo_strategies.py",

    # ── MARL (Multi-Agent) ──
    "src/agents/marl/maddpg_agent.py",
    "src/agents/marl/maddpg_algorithm.py",
    "src/agents/marl/marl_agent_config.py",
    "src/agents/qmix/qmix_agent.py",
    "src/agents/qmix/qmix_algorithm.py",
    "src/agents/qmix/qmix_config.py",

    # ── Replay Buffers & N-Step Returns ──
    "src/core/replay_buffer.py",
    "src/core/n_step_transformer.py",
    "src/training/marl_replay_buffer.py",
    "rldeck_engine/src/core/replay_buffer.rs",
    "rldeck_engine/src/core/n_step.rs",

    # ── Training Loops ──
    "src/training/base_trainer.py",
    "src/training/on_policy_trainer.py",
    "src/training/off_policy_trainer.py",
    "src/training/episode_runner.py",
    "src/training/trainer_configs.py",

    # ── Scoring, Rewards & Difficulty ──
    "src/training/adaptive_reward_manager.py",
    "src/training/curriculum_manager.py",
    "src/engine/rulesets/snake/snake_ruleset.py",
    "src/engine/rulesets/snake/snake_ruleset_config.py",
    "rldeck_engine/src/games/snake/single.rs",
    "rldeck_engine/src/games/snake/multi.rs",
    "rldeck_engine/src/games/snake/config.rs"
]

OUTPUT_DIR = "rl_core_files"

def collect_rl_files():
    print(f"Preparing to collect RL core files into '{OUTPUT_DIR}/'...\n")

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        print(f"📁 Created directory: {OUTPUT_DIR}/")

    success_count = 0
    missing_files =[]

    for filepath in TARGET_FILES:
        if os.path.exists(filepath):
            # Create a path that preserves subdirectories inside the output folder
            dest_path = os.path.join(OUTPUT_DIR, filepath)
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            shutil.copy2(filepath, dest_path)
            print(f" ✓ Copied: {filepath}")
            success_count += 1
        else:
            missing_files.append(filepath)
            print(f" ⚠ Not found: {filepath}")

    print(f"\n✅ Finished. Copied {success_count} files.")
    if missing_files:
        print(f"❌ {len(missing_files)} files were missing and could not be copied.")

if __name__ == "__main__":
    collect_rl_files()
