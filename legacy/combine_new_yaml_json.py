import os
import io

# ─────────────────────────────────────────────────────────────────────────────
# rldeck — YAML/JSON config & preset aggregator
# Produces _combined_yaml_json.txt
# Contains all presets, run configs, and settings files.
# Upload when working on preset structure, config validation, or new presets.
# ─────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILENAME = "_combined_yaml_json.txt"

INCLUDE_EXTENSIONS = {'.yaml', '.yml', '.json', '.toml'}

EXCLUDE_DIRS = {
    '__pycache__', 'node_modules', '.git', 'target',
    'output',           # run output dirs — not presets
    'data',             # DB and temp files
    'workspace',        # session data
    'frontend/node_modules',
    'frontend/dist',
    'legacy', 'codedrop_backups',
}

EXCLUDE_FILES = {
    OUTPUT_FILENAME,
    os.path.basename(__file__),
    # JS/TS project files — not relevant for training config
    'package.json', 'package-lock.json', 'tsconfig.json',
    'tsconfig.node.json', 'tailwind.config.js', 'postcss.config.js',
    'vite.config.ts',
    # Rust
    'Cargo.lock', 'Cargo.toml',
    # Python project
    'pyproject.toml', 'setup.cfg',
    # Noise
    '.gitignore', 'tensorboard_errors.log',
}

# Files to skip if they exceed this size (e.g. huge run_config_resolved.json)
MAX_FILE_BYTES = 100_000  # 100KB

# Priority: presets first, then other configs
DIR_PRIORITY = [
    'presets',
    'apps/rldeck/api',
    'src/core',
    'src',
    'apps',
]


def rel(path):
    return os.path.relpath(path, PROJECT_ROOT).replace('\\', '/')


def is_excluded(name, path):
    if name.startswith('.') or name in EXCLUDE_FILES:
        return True
    r = rel(path)
    for ex in EXCLUDE_DIRS:
        if r == ex or r.startswith(ex + '/'):
            return True
    return False


def dir_priority_key(path):
    r = rel(path)
    for i, prefix in enumerate(DIR_PRIORITY):
        if r.startswith(prefix + '/') or r.startswith(prefix):
            return i
    return len(DIR_PRIORITY)


def collect():
    files = []
    seen = set()
    for dirpath, dirnames, filenames in os.walk(PROJECT_ROOT, topdown=True):
        dirnames[:] = [
            d for d in dirnames
            if not is_excluded(d, os.path.join(dirpath, d))
        ]
        for fname in filenames:
            fpath = os.path.join(dirpath, fname)
            if is_excluded(fname, fpath):
                continue
            ext = os.path.splitext(fname)[1]
            if ext not in INCLUDE_EXTENSIONS:
                continue
            if fpath in seen:
                continue
            size = os.path.getsize(fpath)
            if size > MAX_FILE_BYTES:
                print(f"  SKIP (>{MAX_FILE_BYTES//1000}KB): {rel(fpath)}")
                continue
            files.append(fpath)
            seen.add(fpath)

    files.sort(key=lambda p: (dir_priority_key(p), rel(p)))
    return files


if __name__ == '__main__':
    files = collect()
    print(f"Found {len(files)} config/preset files")

    # Group by directory for the header summary
    from collections import defaultdict
    by_dir = defaultdict(list)
    for f in files:
        d = os.path.dirname(rel(f))
        by_dir[d].append(os.path.basename(f))

    chunks = ["""\
rldeck — Config, Preset & Settings Files
═══════════════════════════════════════════════════════════════════════════════
Contains all YAML presets, JSON configs, and TOML settings.
Upload when working on:
  - Preset structure or new presets
  - RunConfig validation / field mapping
  - Quick Params KEY_MAP (training.py)
  - API config loading logic
═══════════════════════════════════════════════════════════════════════════════

PRESET YAML STRUCTURE (key fields):
  metadata.game_name, tags, random_seed
  game_setup.grid_size, ruleset_settings.{reward_food/death/step/closer/further}
  agent.algorithm, model_architecture_id, hyperparameters.{lr, gamma, n_step, epsilon_*}
  training.{num_episodes, min_buffer_for_training, train_frequency_steps, batch_size}
  training.checkpointing.{checkpoint_interval_episodes, save_interim_checkpoints}
  training.output.video_saving_params.snapshot_interval_episodes
  model_architectures.{name}.shared_body_config.layer_configs

QUICK PARAMS KEY_MAP (apps/rldeck/api/routers/training.py):
  num_episodes / total_episodes  → training.num_episodes
  learning_rate                  → agent.hyperparameters.learning_rate
  epsilon                        → agent.hyperparameters.epsilon_end
  gamma                          → agent.hyperparameters.gamma
  n_step                         → agent.hyperparameters.n_step
  train_frequency_steps          → training.train_frequency_steps
  reward_food/death/step         → game_setup.ruleset_settings.*
  reward_closer/further          → game_setup.ruleset_settings.*

FILES INCLUDED:
"""]

    for d, fnames in sorted(by_dir.items()):
        chunks.append(f"  {d}/")
        for f in sorted(fnames):
            chunks.append(f"    {f}")

    chunks.append('\n' + '═'*80)

    for fpath in files:
        r = rel(fpath)
        try:
            content = io.open(fpath, encoding='utf-8').read()
        except Exception as e:
            chunks.append(f'\n[READ ERROR: {r} — {e}]')
            continue
        chunks.append(f"\n{'═'*80}\nFILE: {r}\n{'═'*80}\n{content}")
        print(f"  + {r}")

    output = '\n'.join(chunks)
    out_path = os.path.join(PROJECT_ROOT, OUTPUT_FILENAME)
    io.open(out_path, 'w', encoding='utf-8').write(output)

    lines = output.count('\n')
    kb = os.path.getsize(out_path) / 1024
    print(f'\n✓ {OUTPUT_FILENAME}: {lines:,} lines, {kb:.0f} KB')
