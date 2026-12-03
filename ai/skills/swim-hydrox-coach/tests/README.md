# Tests

## Automated

`test_kit.py` runs in the repo's pre-commit hook and CI whenever a file of this kit changes. It covers every `check_plan.py` check (against a minimal plan built in the test), the render gate's four refusals, and the integrity of the references: 34 rule IDs, every cited `S##` listed in **Sources**, and every research-backed Sources URL present in `docs/research/`.

```bash
python3 -I tests/test_kit.py
```

## Fixtures

- `fixtures/profile-synthetic.json`: a synthetic athlete, not a real person. 29 years old, former state-level butterflier, 100 m fly and 50 m free, HYDROX every other Saturday, a cleared patellofemoral-pain history with no repeated jumping.
- `fixtures/plan-bad.json`: a deliberately broken plan. `check_plan.py` must exit 1 and report each defect: fewer than 12 weeks, unknown rule ID, session over the time limit, a 3-week microcycle, a day outside the athlete's days, a circuit without rounds, missing reps, an excluded movement, no deload, and no tests, references or red flags.

```bash
python3 scripts/check_plan.py tests/fixtures/plan-bad.json tests/fixtures/profile-synthetic.json references/programming-rules.md   # exit 1
```

## End-to-end record (2026-12-03)

The run used the synthetic profile. Its output is in `sample-run/`.

| Step | Result |
|---|---|
| Coach, round 1 | `general-purpose` fallback, because the agent types were not yet registered. `plan.json` written; `check_plan.py` exit 0 |
| Render without a verdict | `REFUSED: no verdict.json` |
| Validator, round 1 | **FAIL**: 1 blocker (rowing intervals without the knee note or a substitution), 3 majors (Wednesday session over 60 min, sled and carry loads rising more than 10% a step, leverage stations under-dosed) — `sample-run/verdict-round1.json` |
| Render on the FAIL verdict | `REFUSED: validator verdict is 'FAIL'` |
| Render on a forged PASS with the wrong hash | `REFUSED: ... sha256 mismatch` |
| Coach, round 2 (`swim-hydrox-coach` type) | 11 findings addressed |
| Validator, round 2 | **FAIL**: 2 majors (week 6 and 10 re-tests not true RM sets; bodyweight work adding reps before leverage or tempo) — `sample-run/verdict-round2.json` |
| Coach, round 3 | Both majors and 9 minors closed |
| Validator, round 3 | **PASS**: 30 rules PASS, 4 NA, 9 minors — `sample-run/verdict.json` |
| Render | `plan.pdf`: 107 pages of 108 × 192 mm, PDF outline per week. Pages inspected with pdfium |

The run surfaced these kit defects, all fixed in the same session:

- `check_plan.py` skipped a microcycle's exercises when its week range was invalid.
- `excluded_movements` written in English did not match pt-BR exercise names. The intake now records each movement in both languages.
- ADP-1 (no near-maximal sets in weeks 1-2) contradicted TST-1 (3-8RM test in week 1). The week-1 test is now a submaximal set.
- A non-wrapping schedule pill made Chromium shrink every page, and the cover did not fill its page.
- Plan references were not checked against `evidence.md`. `check_plan.py` now requires an `S##` source ID.

### Re-run under schema v2 (2026-12-03)

The evidence audit, the intake fixes and the new `check_plan.py` checks changed the kit after that run. The round-3 plan failed only the new block-`minutes` check. It went through one more revision with the kit changes written as findings (`sample-run/verdict-kit-update.json`): block minutes, HYD-2 (row and lunge get the most volume), the INJ-1 lunge substitutes and the CAL-1 trigger.

| Step | Result |
|---|---|
| Coach, round 4 | All four findings closed; `check_plan.py` exit 0, every session within its minutes |
| Validator, round 4 (fresh) | **PASS**: 30 PASS, 4 NA, 4 minors — `sample-run/verdict.json` |
| Render | `plan.pdf`: 117 pages of 108 × 192 mm |


## Judgement recipes

Two checks no script can replace. Run each as a background `general-purpose` agent with `model: sonnet`, and fold its findings into the kit before committing.

### Evidence-fidelity audit

**When:** any change to `references/evidence.md` or to a rule's `Basis` line in `references/programming-rules.md`.

**Brief:**

> Audit `references/evidence.md` (findings sections and Sources list) and the `Basis` line of every rule in `references/programming-rules.md` of the kit at `<KIT>`, against the research in `<KIT>/docs/research/`. For each bullet and each rule, compare the number, the direction of the effect, the population and the strength tag with the source. Report only non-matches, each as `file:line | claim | what the source says | MISMATCH, OVERSTATED or UNSUPPORTED`. A numeric bound with no source must carry `[Inf]`. Edit no file.

The last run (2026-12-03) found 23 non-matches; they were fixed before the first release.

### Intake dry-run

**When:** any change to `references/intake.md` or `references/profile-example.json`.

**Brief:**

> Act as the main conversation of the `swim-hydrox-coach` skill at `<KIT>`, running step 2 only. Read `<KIT>/references/intake.md` and `<KIT>/references/profile-example.json`. Play both sides of the interview for an invented athlete who differs from the example (another stroke and event, no HYDROX or a different HYDROX day, a different injury, other training), with answers that are partial or ambiguous where a real athlete would be. Write the transcript and `profile.json` to `<OUT>`. Then run `python3 <KIT>/scripts/check_plan.py <KIT>/tests/fixtures/plan-bad.json <OUT>/profile.json <KIT>/references/programming-rules.md` and confirm it reports plan errors without a traceback. Report: every field left unresolved, every key that differs from the example, and every place the guide was silent or ambiguous.

The last run (2026-12-03) found 12 gaps; `intake.md` now has a "Value formats" section for them.
