# list_files.py

import os

# --- Configuration ---
# Directories to completely ignore during the scan.
EXCLUDE_DIRS = {
    # Version Control & IDEs
    ".git",
    ".vscode",
    ".idea",
    ".github",

    # Python temporary files
    "venv",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",

    # Rust build artifacts (The "Heavy" folders)
    "target",
    "maturin",

    # Frontend dependencies and cache
    "node_modules",
    ".vite",
    "dist",
    "build",

    # Data/Output
    "output",
    "sessions", # Excluding if you don't want to list every saved session file
}

# The name of the file where the output will be saved.
OUTPUT_FILENAME = "project_structure.txt"
# --- End Configuration ---

def generate_file_structure(root_path: str) -> str:
    """
    Walks through the directory tree and generates a string representation,
    skipping excluded directories entirely.
    """
    structure_lines = [f"Project Structure for: {os.path.abspath(root_path)}\n"]

    for dirpath, dirnames, filenames in os.walk(root_path, topdown=True):
        # Modify dirnames in-place to prune the search tree
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]

        # Calculate depth for indentation
        relative_path = os.path.relpath(dirpath, root_path)
        if relative_path == ".":
            level = 0
            structure_lines.append("=" * 30)
        else:
            level = relative_path.count(os.sep) + 1

        indent = "    " * level

        # Add the directory name
        if level > 0:
            structure_lines.append(f"{indent[:-4]}|-- {os.path.basename(dirpath)}/")

        # Add the sorted files in the current directory
        file_indent = indent + "|-- "
        for f in sorted(filenames):
            structure_lines.append(f"{file_indent}{f}")

    return "\n".join(structure_lines)

if __name__ == "__main__":
    print("Starting clean file structure scan (excluding build/node folders)...")

    project_root = os.getcwd()

    # Verify we are in the right place
    if not os.path.exists(os.path.join(project_root, "pyproject.toml")) and \
       not os.path.exists(os.path.join(project_root, "requirements.txt")):
        print("\n[WARNING] Project root markers (pyproject.toml/requirements.txt) not found.")
        print("Ensure you are running this from the main RLDeck folder.")

    try:
        file_structure_string = generate_file_structure(project_root)

        with open(OUTPUT_FILENAME, "w", encoding="utf-8") as f:
            f.write(file_structure_string)

        print(f"\n[SUCCESS] Clean structure saved to '{OUTPUT_FILENAME}'")

    except Exception as e:
        print(f"\n[ERROR] An error occurred: {e}")
