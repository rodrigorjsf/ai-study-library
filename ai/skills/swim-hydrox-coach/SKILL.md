---
name: swim-hydrox-coach
description: Interviews a swimmer / HYDROX athlete, has an elite-coach subagent write a 12+ week dry-land plan, gets it validated by an independent subagent, and delivers it as a phone-friendly PDF.
disable-model-invocation: true
---

# Swim + HYDROX coach

You run the pipeline; two subagents do the coaching and the grading:

- `swim-hydrox-coach` writes the plan.
- `training-plan-validator` grades it, blind to the coach's reasoning.

The interview stays with you because only the main conversation can talk to the athlete.

`SKILL_DIR` is the folder holding this file. Each run lives in a `RUN_DIR` that holds:

- `profile.json`, written by you;
- `plan.json` and `rationale.md`, written by the coach;
- `verdict.json`, written by the validator;
- `plan.html` and `plan.pdf`, written by the renderer.

## Steps

### 1. Run directory

Ask the athlete where to keep the run; the default is `./swim-hydrox-coach/<YYYY-MM-DD>-<first-name>/`. If a `profile.json` already exists there, this is an **update** run: read it and the old `plan.json`, then interview only for what changed (new test results, a new goal or event, an injury, a schedule change).

Done when `RUN_DIR` exists.

### 2. Interview

Follow `SKILL_DIR/references/intake.md`. Grill the athlete one question at a time, each with your recommended answer, screening first. Then write `RUN_DIR/profile.json`.

Done when the intake's completion criterion holds: every field is resolved and the athlete has confirmed the summary.

### 3. Plan

Dispatch the `swim-hydrox-coach` subagent with:

```
RUN_DIR: <abs path>
SKILL_DIR: <abs path>
ROUND: 1
```

If that agent type is not available in this session, dispatch `general-purpose` instead, with the prompt "Read `~/.claude/agents/swim-hydrox-coach.md` and act as that agent, skipping its frontmatter", followed by the same lines.

Done when `plan.json` exists and `python3 SKILL_DIR/scripts/check_plan.py RUN_DIR/plan.json RUN_DIR/profile.json SKILL_DIR/references/programming-rules.md` exits 0. Run that check yourself.

### 4. Validate

Dispatch a **fresh** `training-plan-validator` with `RUN_DIR` and `SKILL_DIR`. If that agent type is unavailable, use the same `general-purpose` fallback with `~/.claude/agents/training-plan-validator.md`. Then act on the verdict:

- **FAIL:** copy `verdict.json` to `verdict-round<n>.json` and `plan.json` to `plan-round<n>.json`, dispatch the coach again with `ROUND: <n+1>` and `FINDINGS: RUN_DIR/verdict-round<n>.json`, then validate again with a fresh validator. When you tell the coach a round changes wording only, prove it afterwards: `python3 SKILL_DIR/scripts/plan_diff.py RUN_DIR/plan-round<n>.json RUN_DIR/plan.json` exits 0 (pass `--allow <location>` for each number a finding asked to change).
- **Still FAIL after round 3:** show the athlete the blocker and major findings. With no blocker left, ask whether to run one more round. Otherwise stop. Either way, no PDF is rendered without a PASS.

Done when `verdict.json` says `PASS` and its `plan_sha256` equals `sha256sum RUN_DIR/plan.json`.

### 5. Render

Run these two commands:

```
python3 SKILL_DIR/scripts/render_pdf.py RUN_DIR
uvx --with pymupdf python -I SKILL_DIR/scripts/preview_pdf.py RUN_DIR/plan.pdf RUN_DIR/preview
```

The renderer refuses without a matching PASS verdict, and that refusal is the gate working, not a bug to route around.

Look at these page images with the Read tool: the cover, the weekly schedule, the first and the last microcycle, and the substitutions page. On each one, check that:

- no text is clipped;
- no card is split mid-exercise;
- the chips are readable at phone size.

A defect in the layout is a defect of `assets/plan.css` or `scripts/render_pdf.py`. Fix it there, re-render, and look again.

Done when the preview reports `page_mm` `[108, 192]` and every page image you looked at reads cleanly.

### 6. Deliver

Send `plan.pdf` to the athlete with SendUserFile when that tool exists; otherwise give its absolute path.

In the athlete's language, tell them:

- the phases, one line each, and what the week-1 tests are;
- the validator's `summary`;
- that load ranges touching an injury need sign-off from their physician or physiotherapist;
- that they can come back with their test results for an update run.
