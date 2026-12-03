# Tests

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

After the run, an evidence-fidelity audit tightened `evidence.md` and the rule bases (unsourced numbers marked `[Inf]`, population qualifiers restored), rewrote HYD-2 (row and lunge get the most volume) and the INJ-1 lunge substitutes, and an intake dry-run added the value formats to `intake.md`. `sample-run/` was graded under the earlier wording.
