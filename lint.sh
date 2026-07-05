#!/usr/bin/env bash
# lint.sh - full-tree lint on demand (moved out of session_start.sh, 198).
# Usage: ./lint.sh [--changed]   (--changed = only files in the last commit + working tree)
set -u
cd "$(git rev-parse --show-toplevel)"
if [ "${1:-}" = "--changed" ]; then
  FILES=$( (git diff --name-only HEAD; git diff --name-only --cached) | sort -u | grep '\.py$' || true)
  [ -z "$FILES" ] && { echo "no changed .py files"; exit 0; }
  echo "== ruff (changed) =="; echo "$FILES" | xargs ruff check
  echo "== black (changed) =="; echo "$FILES" | xargs black --check
else
  echo "== ruff (full) =="; ruff check src apps
  echo "== black (full) =="; black --check .
fi
