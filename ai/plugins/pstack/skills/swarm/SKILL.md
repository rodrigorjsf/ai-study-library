---
name: swarm
description: "Fan out N parallel workers, drain them, and return one report. Use for /pstack:swarm, 'swarm this', or parallel coverage, races, gauntlets, and exploration."
disable-model-invocation: true
---

# Swarm

## Start

Open a task list with one entry per phase before launching anything. When the session has no task list, write the list in your reply.

1. Frame
2. Fan out
3. Aggregate
4. Report

## Phase A: Frame

1. State the done predicate and the artifact or report the swarm must return.
2. Choose the shape. Partition into slices, race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before spawning.
3. Pick the worker model from the `swarm workers` line in `~/.claude/rules/pstack-models.md`. If the rule or that line is missing, use `opus high`. For `inherit`, omit `model` and `effort` so the workers run on the parent model. If the `Agent` tool rejects a model, use the default and say so. If it rejects the default, omit `model`. For a model race, name each arm's model up front. Pick each subagent's reasoning level for the job, per the Subagents section of the [**poteto-mode**](../poteto-mode/SKILL.md) skill.
4. Give each worker its own writable output when it writes. When workers verify or measure commits, each brief names the exact SHAs. A measurement brief also names the method (sample count, what one sample is, order). The worker records both in its result.

## Phase B: Fan out

Spawn all N workers in one message with `subagent_type: "general-purpose"`, `isolation: "worktree"`, and the step 3 model and effort, left unset for `inherit`. Workers run in the background and you are notified as each one finishes, so do not poll. Leave `isolation` out when the workers only read, when a worker needs the user's uncommitted files, or outside a git repository. When the operator asks for cloud workers and the tool offers `isolation: "remote"`, use that instead.

A worktree starts from the repository's default branch and has no uncommitted work. When a worker must start anywhere else, commit first, and make checking out the exact SHA the first step of its brief (`git switch --detach <sha>`). For `remote`, push the commit too. Workers share the machine, so give each one its own ports, browser profile, and temp folder. If the session caps concurrent agents, launch the rest as earlier ones finish.

Every brief stands alone. Include the goal, scope, exact slice or race arm, how to verify, and what to report. Reports use `PASS`, `ISSUES`, or `BLOCKED` with evidence. A worker that can prove a defect reports `ISSUES` and lists every issue it can prove, not only the first.

If a worker drops out, proceed with N-1 and note it.

## Phase C: Aggregate

Read the terminal results. Drop a result that does not record the SHAs and method its brief names, and respawn that worker once. After a second miss, record a gap. A gap does not count as a pass. For coverage, every required slice needs a result. For a race, apply the selection rule declared up front. Use first pass, rank all, or best-of. Do not paste raw worker dumps.

## Phase D: Report

Return one consolidated in-chat report with a result table, issue one-liners, gaps or dropouts, and the race rule when used.
