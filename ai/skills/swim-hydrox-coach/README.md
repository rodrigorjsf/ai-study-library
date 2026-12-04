# swim-hydrox-coach

A self-contained Claude Code kit that interviews a swimmer or HYDROX athlete and delivers a validated dry-land training plan of 12 weeks or more as a PDF sized for a phone. The plan covers gym, calisthenics and circuits. HYDROX is the pool version of HYROX: 8 × (150 m swim + 1 station).

Invoke it with `/swim-hydrox-coach`. It is user-invoked, so it never fires on its own.

## How it works

```
/swim-hydrox-coach (main conversation)
  1. run dir ──► 2. interview (grilling, screening first) ──► profile.json
  3. swim-hydrox-coach subagent ──► plan.json + rationale.md ──► check_plan.py exit 0
  4. training-plan-validator subagent (fresh, never reads rationale.md) ──► verdict.json
       FAIL ─► coach revises from findings ─► fresh validator   (max 3 rounds, else no PDF)
  5. render_pdf.py (refuses without PASS + matching sha256) ──► plan.html, plan.pdf
     preview_pdf.py ──► page PNGs, inspected before delivery
  6. deliver PDF + summary
```

The orchestration sits in the skill rather than in one subagent for two reasons:

- **The interview needs the athlete.** A subagent cannot talk to the user mid-run, so the grilling interview has to run in the main conversation.
- **The validator must be independent.** It is a separate, fresh agent that grades the plan against the profile, the numbered rules and the evidence, and never sees the coach's reasoning.

## Layout

| Path | Installed | Role |
|---|---|---|
| `SKILL.md` | yes | The pipeline steps and their completion criteria |
| `references/intake.md` | yes | Interview fields, red-flag screening, `profile.json` keys |
| `references/programming-rules.md` | yes | Numbered rules (`STR-1`, `LD-2`, …) that the plan cites and the validator grades |
| `references/evidence.md` | yes | Distilled evidence base with citations; the only allowed source of `plan.references` |
| `references/plan-schema.md` | yes | `plan.json` schema |
| `scripts/check_plan.py` | yes | Mechanical checks: ≥ 12 weeks covered, every exercise has sets/reps/intensity/rest, excluded movements absent, deload spacing, rule IDs exist, athlete's days respected, session minutes add up, load steps ≤ 10%, knee notes for a knee history, test weeks; plain language (COM-1: glossary for every abbreviation, no rule IDs, `[Inf]` or session keys in athlete text); EMOM rest, legs keeping 1 more rep in reserve (PRG-2), %1RM steps; warnings for bodyweight reps progressions (CAL-1) and weekly sets per pattern (LOAD-4) |
| `scripts/render_pdf.py` | yes | `plan.json` to HTML to PDF (108 × 192 mm pages, a PDF outline entry per week) through a local headless Chromium; gated on the verdict |
| `scripts/progression_table.py` | yes | Every exercise week by week; the validator grades LOAD-4, PRG-2, CAL-1 and LD-1 from it, and the coach reads it before handing back |
| `scripts/plan_diff.py` | yes | Numeric diff of two `plan.json` versions; proves a revision round changed wording only |
| `scripts/preview_pdf.py` | yes | Rasterizes the PDF pages for visual inspection (`uvx --with pymupdf`) |
| `assets/plan.css` | yes | Phone-page design |
| `agents/swim-hydrox-coach.md` | to `~/.claude/agents/` | Elite coach persona; writes and revises the plan |
| `agents/training-plan-validator.md` | to `~/.claude/agents/` | Independent grader; writes `verdict.json` |
| `docs/research/` | no | Primary-source research the evidence base was distilled from |
| `tests/` | no | `test_kit.py` (run by the repo's pre-commit hook and CI), fixtures, test recipes, and a sample run (synthetic athlete) with its PDF |

## Install

```bash
ai/skills/swim-hydrox-coach/install.sh
```

The script copies the skill from the working tree to `~/.claude/skills/swim-hydrox-coach/` and the two agents to `~/.claude/agents/`. Set `CLAUDE_HOME` to install somewhere else. New agent types usually register within the running session (they did in the end-to-end test); when one is not available yet, the skill falls back to `general-purpose` agents that read the agent files.

## Requirements

- Python 3 (standard library only) for the checks and the HTML.
- A Chromium binary for the PDF. The renderer looks for Playwright's `chrome-headless-shell` in `~/.cache/ms-playwright`, then for `chromium` or `google-chrome` on `PATH`, or uses `COACH_CHROME`. To install one: `npx playwright install chromium-headless-shell`.
- `uv` for the page preview (`uvx --with pymupdf`).

## Limits

- The kit writes dry-land only. Pool sets and HYDROX days are scheduled around, never written.
- The evidence for adult and masters swimmers, HYDROX and knee cartilage lesions is thin. `evidence.md` marks each claim's strength, and the plan states uncertainty to the athlete.
- The plan is not medical advice. Any red flag in the screening requires clinical clearance, and a cardiovascular flag without clearance stops the run.
