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

## End-to-end record

`sample-run/` holds the current reference run: the synthetic profile through the kit as of 2026-12-04 (COM-1 plain language, the EMOM, PRG-2 and %1RM LOAD-4 checks, the CAL-1 and weekly-set warnings, `progression_table.py`). The earlier runs (2026-12-03, schema v1 and v2) and the kit defects they surfaced are in the git history of this folder, up to commit 8b596ad.

| Step | Result |
|---|---|
| Coach, round 1 | `check_plan.py` exit 0, 5 CAL-1 warnings (platform lunge reps rising toward the race's 100 lunges, justified in each note) |
| Validator, round 1 | **FAIL**: 2 majors (a maximal-effort throw in the deload week, against LD-1; the medicine-ball throw missing INJ-1's "untested in swimmers" label), 8 minors — `sample-run/verdict-round1.json` |
| Coach, round 2 | Both majors and all 8 minors closed; same 5 warnings, justified |
| Validator, round 2 (fresh) | **PASS**: 31 PASS, 4 NA, 5 minors; every progression-table group read — `sample-run/verdict.json` |
| Render | `plan.pdf`: 144 pages of 108 × 192 mm, "Como ler este plano" glossary on page 2 |

`test_sample_run_plan_passes_the_current_checks` keeps this plan passing `check_plan.py`. When a kit change makes it fail, re-run the reference example (coach and validator rounds on `sample-run/profile.json` in a scratch folder) and replace these files.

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
