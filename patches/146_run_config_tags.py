#!/usr/bin/env python3
"""146: RunDetailPanel - fetch resolved_config on open; render short config-identity tags (net/perception/ruleset/buffer/seed + curriculum/vec/lineage) with hover tooltips."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RG = ROOT / "frontend" / "src" / "components" / "workshop" / "RunGallery.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "RunGallery.workshop.tsx.pre146.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, RG)
    print(f"{CHECK} REVERTED {RG.name} from {BAK.name}")
    sys.exit(0)

src = RG.read_text(encoding="utf-8")
if "setCfg" in src:
    abort("already applied")

A1 = "[deleting, setDeleting] = useState(false);"
if src.count(A1) != 1:
    abort(f"E1 hook anchor {src.count(A1)}x (cat -A)")
HOOK = (A1 + "\n"
    "  const [cfg, setCfg] = useState<any>(null);  // 146: resolved_config for identity tags\n"
    "  useEffect(() => {\n"
    "    let alive = true;\n"
    "    fetch(`/api/runs/${run.run_id}`).then(r => r.json()).then(d => { if (alive) setCfg(d.resolved_config || null); }).catch(() => {});\n"
    "    return () => { alive = false; };\n"
    "  }, [run.run_id]);")
src = src.replace(A1, HOOK, 1)

A2 = '<span className="tag">{run.grid_size}</span>'
if src.count(A2) != 1:
    abort(f"E2 grid anchor {src.count(A2)}x (cat -A)")
CHIPS = (A2
    + '\n            {cfg?.agent?.network && <span className="tag" title={`Network: ${cfg.agent.network}`}>{cfg.agent.network}</span>}'
    + '\n            {cfg?.agent?.perception?.[0]?.type && <span className="tag" title={`Perception: ${cfg.agent.perception[0].type}`}>{cfg.agent.perception[0].type}</span>}'
    + '\n            {cfg?.game_setup?.ruleset_settings?.ruleset_id && <span className="tag" title={`Ruleset: ${cfg.game_setup.ruleset_settings.ruleset_id}`}>{cfg.game_setup.ruleset_settings.ruleset_id}</span>}'
    + '\n            {cfg?.training?.replay_buffer?.type && <span className="tag" title={`Replay buffer: ${cfg.training.replay_buffer.type}`}>{cfg.training.replay_buffer.type}</span>}'
    + '\n            {cfg?.metadata?.random_seed != null && <span className="tag" title={`Random seed: ${cfg.metadata.random_seed}`}>seed {cfg.metadata.random_seed}</span>}'
    + '\n            {cfg?.training?.curriculum?.enabled && <span className="tag" title="Curriculum learning enabled">curr</span>}'
    + '\n            {cfg?.training?.parallelism?.enabled && <span className="tag" title={`Vectorized: ${cfg.training.parallelism.num_envs} parallel envs`}>vec \u00d7{cfg.training.parallelism.num_envs}</span>}'
    + '\n            {run.parent_run_id && <span className="tag" title={`${cfg?.metadata?.continuation_mode === "resume" ? "Resumed from" : "Finetuned from"} ${run.parent_run_id}`}>{cfg?.metadata?.continuation_mode === "resume" ? "resume" : "finetune"}</span>}')
src = src.replace(A2, CHIPS, 1)

if "setCfg(d.resolved_config" not in src:
    abort("fetch hook not added")
if "Network: ${cfg.agent.network}" not in src:
    abort("chips not added")

if DRY:
    print(f"{GLASS} DRY RUN OK - +resolved_config fetch on open; +8 short config tags w/ tooltips after grid")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(RG, BAK)
RG.write_text(src, encoding="utf-8")
print(f"{CHECK} APPLIED {RG.name}: config fetch + short identity tags (net/perception/ruleset/buffer/seed/curr/vec/lineage) with tooltips (.bak -> {BAK.name})")
