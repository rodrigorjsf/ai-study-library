### Opening a PR

Invoked at the end of every other playbook.

Work from a git worktree off trunk, and keep unrelated work out of it. Rebase into small, landable commits. Run the [**deslop**](../../deslop/SKILL.md) skill over the diff before commit.

Title: `type(scope): subject`, naming a real symbol when one carries the change. Body: a one-minute briefing under 40 lines with these `##` headings in order, dropping empty ones: `## Why`, `## What changed`, `## Scope`, `## Tradeoffs` (only rejected alternatives a reviewer would otherwise ask about), `## Blast Radius`, `## Verification`.

Stack follow-ups by base branch. Open PRs ready, with `gh pr create` without `--draft`, through the session's PR tool with `draft: false` when `gh` cannot, or `origin pr create --status open` when Origin's CLI resolves the repository. Opening a PR does not start a babysit. When you spawn the work, `isolation: "worktree"` gives an agent its worktree. For your own, use `git worktree add` with trunk as the start point.
