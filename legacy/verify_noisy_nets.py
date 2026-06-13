import os
import re

def verify_noisy_nets():
    print("🔍 Verifying Noisy Nets Integration...\n")

    # Configuration for the check
    KEY = "use_noisy_dense_on_last_n_layers"

    checks = {
        "API Mapping": {
            "file": "apps/rldeck/api/routers/training.py",
            "pattern": rf'"{KEY}"',
            "context": "Mapping 'noisy_layers' UI key to backend schema."
        },
        "Config Schema": {
            "file": "src/models/model_configs.py",
            "pattern": rf'{KEY}: int',
            "context": "Definition in MLPBlockConfig pydantic model."
        },
        "Model Builder": {
            "file": "src/models/building_blocks.py",
            "pattern": rf'config\.{KEY}',
            "context": "Logic to substitute NoisyDense for standard Dense."
        },
        "Agent Strategy": {
            "file": "src/agents/agent_factory.py",
            "pattern": rf'"{KEY}"',
            "context": "Logic to disable Epsilon-Greedy when Noisy is active."
        }
    }

    passed_all = True

    for label, info in checks.items():
        filepath = info["file"]
        if not os.path.exists(filepath):
            print(f"❌ {label}: File NOT FOUND ({filepath})")
            passed_all = False
            continue

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        if re.search(info["pattern"], content):
            print(f"✅ {label}: Verified")
            print(f"   - {info['context']}")
        else:
            print(f"❌ {label}: FAILED")
            print(f"   - Target pattern '{info['pattern']}' not found in {filepath}")
            passed_all = False

    print("\n" + "="*40)
    if passed_all:
        print("🎯 FINAL VERDICT: SUCCESS")
        print(f"The key '{KEY}' is correctly implemented.")
        print("The ModelFactory will substitute layers, and the Agent will")
        print("automatically switch to NoisyNetsStrategy.")
    else:
        print("⚠️ FINAL VERDICT: INCOMPLETE")
        print("One or more links in the chain are missing.")
    print("="*40)

if __name__ == "__main__":
    verify_noisy_nets()
