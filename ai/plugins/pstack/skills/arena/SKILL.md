---
name: arena
description: "Spawn N parallel candidates at the same task, pick a base, graft the strongest parts of the losers into it. Use for /pstack:arena, 'arena this', 'throw it in the arena', or when one attempt at a non-trivial artifact would lock in the wrong shape."
disable-model-invocation: true
---

# Arena

Open a task list with one entry per phase (Frame, Fan out, Cross-judge, Pick, Graft, Verify) before launching anything. When the session has no task list, write the list in your reply.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate is producing.
2. Derive the rubric, 3-6 concrete gradeable criteria for what success looks like on *this* task. It is the picker's tool in Phase D. Candidates only see the task.
3. Pick the runners from the `arena runners` line in `~/.claude/rules/pstack-models.md`, by default `fable high`, `opus high`, and `sonnet high`. Each entry is a `model` and an `effort` for the `Agent` tool. An `inherit` entry is the parent model, so omit both and spawn `general-purpose`. If the `Agent` tool rejects a model, drop the seat, keep at least two runners, and say so. A model's family is its alias: Fable, Opus, Sonnet, and Haiku are four families. Spawn more for multiple design directions, and repeat one model when the work is generation-bound, not judgment-sensitive. Pick each subagent's reasoning level per the Subagents section of the [**poteto-mode**](../poteto-mode/SKILL.md) skill.
4. Give each candidate its own output location (its own git worktree through `isolation: "worktree"` where possible, with the SHA to check out named in the task, otherwise `/tmp/arena-<slug>/candidate-<n>/`), per the [**separate-before-serializing-shared-state**](../principle-separate-before-serializing-shared-state/SKILL.md) principle skill.

## Phase B: Fan out

Spawn all N subagents in one message, each with the task, the path to the shared grounding, its own output path, and instructions to produce the artifact and a short rationale naming the alternatives it considered and what it rejected.

If a candidate produces no output, proceed with N-1 and note the dropout.

## Phase C: Cross-judge

After all Phase B candidates complete, spawn one judge as `Explore`, told to edit nothing, from the `arena cross-judge pool` line in `~/.claude/rules/pstack-models.md`, by default `opus high`, `sonnet high`. The judge is never from the parent's family, so use the first entry from another family. An `inherit` entry is the parent model, so it never judges. If you do not know the parent's model, use the first entry and say that the family check did not run. If the `Agent` tool rejects a model, use the next such entry, or skip the judge, and say so. When the session offers another vendor's model through an MCP server or a CLI, and the operator allows the code to go there, prefer it as the judge, because models from one vendor share blind spots. While you read in Phase D, the judge scores each candidate, by path label, on each rubric criterion and recommends a base.

## Phase D: Pick a base

Read every candidate end to end before picking. Score each against the rubric criterion by criterion, not on holistic feel, and compare with the cross-judge when Phase C ran one. Agreement on the base confirms the pick. Disagreement means one of you is biased or the rubric was ambiguous. Read both rationales before deciding.

Pick the base a future maintainer can extend most easily without breaking invariants. When two feel tied, prefer the cleaner boundary or smaller API, per the Laziness Protocol.

## Phase E: Graft

Walk each losing candidate once more for what is worth porting into the base, usually one or two things per candidate, not most of it. Fold each graft in by hand, per the [**redesign-from-first-principles**](../principle-redesign-from-first-principles/SKILL.md) principle skill, so the result stays coherent under one mental model. Don't paste mechanically.

If the candidates converge on one shape, that is strong agreement. Note it and ship the consensus shape. No graft is needed. If they wildly diverge, Phase A was under-specified. Reframe and re-run rather than averaging the divergence.

## Phase F: Verify

Verify the synthesized artifact like any other output, per the [**prove-it-works**](../principle-prove-it-works/SKILL.md) principle skill. If verification finds a problem the arena missed, either Phase A was wrong (re-frame and re-run) or a candidate caught it and you missed the graft (go back to Phase E). Don't paper over it.

## Outputs

One synthesized artifact, with a short synthesis note alongside naming the base and why, the cross-judge's verdict or that Phase C skipped the judge, each graft with its source candidate, what was rejected and why, any convergence or dropouts, and the verification result.
