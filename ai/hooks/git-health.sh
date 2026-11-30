#!/usr/bin/env bash
# SessionStart: warn when the session's checkout is in a git state other tools fail on silently.
# A checkout whose .git/config says core.bare=true makes `git status` fail and lets `git fetch origin main:main`
# move a branch without updating the files on disk. Never blocks the session; prints one line at most.
set -u
gitdir=$(git rev-parse --absolute-git-dir 2>/dev/null) || exit 0
[ "$(basename "$gitdir")" = ".git" ] || exit 0
if [ "$(git rev-parse --is-bare-repository 2>/dev/null)" = "true" ]; then
    top=$(dirname "$gitdir")
    echo "Git: $top is a checkout but core.bare=true, so \`git status\` fails and fetches can move branches without updating files. Run \`git -C $top config core.bare false\`, then inspect \`git status\` before any reset."
fi
exit 0
