---
name: setup-pstack
description: Configure which models pstack uses per role and at what reasoning budget. Detects your available models and writes a user rule that overrides the skill defaults. Use for /pstack:setup-pstack, "configure pstack models", "pstack budget", or changing pstack's model choices.
---

# Setup pstack

Write `~/.claude/rules/pstack-models.md`, a user rule that Claude Code loads in every session and subagent that reads user memory. It sets pstack's model and effort per role. When `$CLAUDE_CONFIG_DIR` is set, use that folder in place of `~/.claude`.

A value is `<model> <effort>`, such as `opus xhigh`. The first word is the `model` and the second the `effort` of an `Agent` call.

## Steps

### 1. Detect available models

Read the values that the `Agent` tool's `model` parameter accepts in this session. That is the dependable source. Today they are the aliases `fable`, `opus`, `sonnet`, and `haiku`. The tool takes no full model ID. Drop an alias the user says their plan or organization does not allow. Never write a model you have not confirmed. The value `inherit` is always valid. It takes no effort.

If the `Agent` tool has no `effort` parameter, the Claude Code version is older than 2.1.292. Tell the user that efforts apply only after an update, and write them anyway.

### 2. Load current state

The default mapping is the rule shape in step 5. If the rule file already exists, read it and treat its `budget` line and its role values as the current choices. Otherwise start from those defaults. Drop a line whose role is not in step 5.

A rule that another harness's setup wrote holds model slugs, not this form. Convert each value before step 3, and tell the user what you converted:

- `inherit-parent` and `auto` become `inherit`.
- A `claude-opus-*`, `claude-fable-*`, `claude-sonnet-*`, or `claude-haiku-*` slug becomes its alias and the effort token the slug holds, with a trailing `fast` dropped and `max` lowered to `xhigh`.
- Any other slug takes the role's step 5 default. In a panel list, it becomes the step 5 entry that the list does not have yet, or is dropped when the list has them all.

Every other value is the user's choice and stays.

### 3. Budget, map, and confirm

**(a) Ask for a budget.** Prefer `AskUserQuestion` over free text. Offer these three options with these exact labels, and name the current budget when the rule records one. With no rule, say that `large` matches the skill defaults.

- `large — xhigh reasoning`
- `medium — high reasoning`
- `small — medium reasoning`

**(b) Apply it.** Build the working table from the skill defaults, and on a re-run keep any role whose model, list, or `inherit` the user changed. Each role has a target effort, which is its default's effort moved by the budget. `large` keeps it, `medium` lowers it one step, and `small` lowers it two steps, on the ladder `xhigh` > `high` > `medium` > `low`. A target at the bottom of the ladder stays there. Set the effort of every entry in the role, panel entries included, to the role's target. `inherit` does not change. So `medium` turns `opus xhigh` into `opus high` and `opus high` into `opus medium`, and `small` turns them into `opus medium` and `opus low`.

**(c) Show the roles and confirm.** Show every role with its value, marking any model not in the detected set as needing a choice. Also list each line step 2 dropped. Ask whether to accept as-is or change specific roles, offering the detected models at `xhigh` or below plus `inherit` (this role runs on the model of the chat that starts it) as the options. Prefer `AskUserQuestion` over free text. It takes 2 to 4 options per question, so ask first which roles to change.

For panel roles (`arena runners`, `interrogate reviewers`) the value is a list, and one subagent runs per entry, `inherit` entries included, so the list length sets the count. `arena cross-judge pool` is also a list, but Arena runs one judge. It tries only values from a model family other than the parent's, in list order, so order it by preference. Fable, Opus, Sonnet, and Haiku are four families. An `inherit` value never judges. `swarm workers` is the default for every worker unless a race or comparison assigns another model per arm.

Tell the user one limit of the panels. Every seat is an Anthropic model, so a panel catches less than one that mixes vendors. A session with an MCP server or CLI for another vendor's model can add that model as an extra judge, as the **arena** skill says.

### 4. Validate

Every model written must be in the detected set, and every effort at `xhigh` or below. `inherit` always passes. If a chosen model is not available, stop and ask again.

### 5. Write the rule

Write the rule file with a `budget` line that has the chosen label and the effort that label names, and one line per role, using the same labels poteto-mode uses. Do not add a `paths` field, because the rule must load in every session. Overwrite the whole file so re-runs stay idempotent. Shape:

```
# pstack model configuration

One line per role, as `<model> <effort>` for the Agent tool. Delete a line to fall back to the skill default.
`inherit` as a value: the role runs on the parent chat's model (omit `model` and `effort`, and spawn `general-purpose`). An `inherit` entry in a panel list still counts toward its fan-out.

- budget: large (xhigh)
- feature, refactoring: opus xhigh
- bug-fix: opus xhigh
- perf-issue: opus xhigh
- hillclimb: opus xhigh
- judgment and prose: opus xhigh
- arena runners: fable high, opus high, sonnet high
- arena cross-judge pool: opus high, sonnet high
- swarm workers: opus high
- interrogate reviewers: fable high, opus high, sonnet high
```

### 6. Confirm

Tell the user the rule was written and that it applies to new sessions. Re-running this skill updates it. In a Claude Code cloud session the home folder goes away with the session, so there offer to put the same content in the project's `.claude/rules/pstack-models.md` instead, which applies to everyone who works in that repository.

An environment variable can override the rule. If `CLAUDE_CODE_EFFORT_LEVEL` is set, or `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is `1`, tell the user.

### 7. Offer a verification skill (optional)

Check whether the project has a way to drive the real app for proof (a `verify-*` skill, or an existing harness). If not, offer once: "want a project-local verification skill, so agents can drive the app the way a user does and prove changes work? I can generate one with /pstack:create-verification-skill." On yes, read [`create-verification-skill`](../create-verification-skill/SKILL.md) and follow it. On no, move on without pushing.

### 8. Offer a formal verification skill (optional)

Check whether the project already has a formal verification skill (a project skill that runs a model checker, a proof, or another verifier against the code). If not, offer once: "want a formal verification skill, so agents can prove a key property of your code holds in every case in scope, not only the cases tests reach? I can generate one with /pstack:create-formal-verification-skill." On yes, read [`create-formal-verification-skill`](../create-formal-verification-skill/SKILL.md) and follow it. On no, move on without pushing.
