#!/usr/bin/env bash
# Install the swim-hydrox-coach kit from this working tree into ~/.claude, as copies:
# the skill to skills/swim-hydrox-coach, its two agents to agents/.
set -euo pipefail

src=$(cd "$(dirname "$0")" && pwd)
dest=${CLAUDE_HOME:-$HOME/.claude}

mkdir -p "$dest/skills/swim-hydrox-coach" "$dest/agents"
rsync -a --delete \
  --exclude agents --exclude docs --exclude install.sh --exclude README.md --exclude __pycache__ --exclude tests \
  "$src/" "$dest/skills/swim-hydrox-coach/"
cp -a "$src/agents/swim-hydrox-coach.md" "$src/agents/training-plan-validator.md" "$dest/agents/"

echo "installed swim-hydrox-coach into $dest"
