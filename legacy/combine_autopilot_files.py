import os

# Define the exact files related to the LLM and Autopilot features
FILES_TO_COMBINE =[
    # --- Backend: Routers & Services ---
    "apps/rldeck/api/routers/autopilot.py",
    "apps/rldeck/api/routers/llm.py",
    "apps/rldeck/api/services/autopilot_manager.py",

    # --- Backend: LLM Core Services ---
    "src/services/llm/__init__.py",
    "src/services/llm/llm_connector.py",
    "src/services/llm/preset_generator.py",
    "src/services/llm/prompt_templates.py",
    "src/services/llm/adapters/__init__.py",
    "src/services/llm/adapters/base_adapter.py",
    "src/services/llm/adapters/llama_cpp_adapter.py",

    # --- Backend: Utils ---
    "src/utils/llm_tool_generator.py",

    # --- Frontend: React Components ---
    "frontend/src/components/workshop/AutopilotPanel.tsx",
    "frontend/src/components/LLMServerTab.tsx",

    # --- Frontend: Styling (Optional but helpful for UI context) ---
    "frontend/src/index.css"
]

OUTPUT_FILENAME = "autopilot_llm_codebase.txt"

def main():
    print(f"Gathering Autopilot and LLM files into {OUTPUT_FILENAME}...")

    combined_content =[]
    found_count = 0
    missing_count = 0

    for filepath in FILES_TO_COMBINE:
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()

                # Add a nice header for each file
                header = f"\n\n{'='*80}\nFILE: {filepath}\n{'='*80}\n"
                combined_content.append(header + content)
                found_count += 1
                print(f"  [+] Included: {filepath}")
            except Exception as e:
                print(f"  [!] Error reading {filepath}: {e}")
        else:
            missing_count += 1
            print(f"  [-] Missing:  {filepath}")

    if not combined_content:
        print("\nNo files were found. Check if you are running this from the project root.")
        return

    # Write everything to the output file
    try:
        with open(OUTPUT_FILENAME, "w", encoding="utf-8") as f_out:
            f_out.write("".join(combined_content))
        print(f"\n✅ Success! Combined {found_count} files into '{OUTPUT_FILENAME}'.")
        if missing_count > 0:
            print(f"⚠️  Note: {missing_count} files were missing and skipped.")
    except Exception as e:
        print(f"\n❌ Error writing output file: {e}")

if __name__ == "__main__":
    main()
