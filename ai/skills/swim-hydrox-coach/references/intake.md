# Intake: the athlete interview

The interview is a grilling: one question at a time, each with your recommended answer, walking down the tree of decisions until every field below is **resolved**. A field is resolved when it holds a value the athlete gave or confirmed, or an explicit `null` with the reason ("does not know 1RM: test in week 1"). Look up what you can before asking: a document the athlete points to, a previous `profile.json`, earlier answers that settle a later field.

Ask in the athlete's language. Ask in priority order; later questions often fall out of earlier ones. Offer choices with `AskUserQuestion` when the answers are a short list; ask in plain text when they are numbers or free description.

## Screening first

Before any training question, ask the red-flag screen. Any "yes" means: write it in `screening.flags`, tell the athlete the plan will assume clearance from a physician or physiotherapist, and ask whether they have that clearance. Without clearance for a cardiovascular flag, stop and recommend a medical assessment; do not write a plan.

1. Chest pain, fainting, palpitations or unusual breathlessness during exercise?
2. Diagnosed heart, lung or metabolic condition, or medication that affects heart rate or blood pressure?
3. Current injury, pain, or a diagnosed joint condition (cartilage, ligament, tendon, shoulder, spine)? Which side, which structure, how severe, cleared for what, symptoms now?
4. Surgery in the last 12 months? Pregnancy or postpartum?

## Fields

| Field | What to settle | Why the plan needs it |
|---|---|---|
| `language` | Language of the PDF | All athlete-facing text |
| `age`, `sex`, `height_cm`, `body_mass_kg` | As the athlete states; `sex` may be declined (then loads use ranges) | HYROX/HYDROX division loads, load starting points |
| `swim.background` | Years swimming, competitive past, years off | Detraining and re-entry rate (rules ADP) |
| `swim.strokes` | Which of free, back, breast, fly; main stroke | Stroke-specific exercise selection (rules STK) |
| `swim.events` | Target events, ≤ 200 m (e.g. 100 free, 200 IM) | Energy-system emphasis (rules CON) |
| `swim.times` | Current and best times per event; CSS or 400/200 test if known | Goal setting, testing plan |
| `swim.sessions` | Pool sessions per week, days, duration, typical volume (m); who sets the pool content (`set_by`: the athlete, or a club, school or masters coach whose test days and hard sets the athlete does not choose) | Scheduling and total load; whether the plan can place pool tests and hard sets (rules LOAD-1) |
| `hydrox` | Does HYDROX/HYROX? Days, how often, target time or finish goal; event date if any | Station work, peaking |
| `hydrox.format` | Confirm the station list (default: 8 × (150 m swim + station): SkiErg 1000 m, row 1000 m, 80 burpees, sled push 75 m, sled pull 75 m, farmers carry 200 m, 100 lunges, 100 thrusters). Loads if known | Station-specific prep |
| `other_training` | CrossFit, running, team sports: days, intensity | Total load, interference (rules LOAD) |
| `strength.level` | Training age in the gym; known 1RM / 5RM / reps-at-load for squat or leg press, hinge, bench or push-up, row, pull-up | Starting loads; otherwise week-1 tests |
| `equipment` | Gym (full / partial list), home (bands, kettlebell, pull-up bar), calisthenics park, sled, SkiErg, rower | Modality and exercise choice |
| `modality_preference` | gym, calisthenics, circuit, or mixed | `sessions.*.modality` |
| `dryland_sessions_per_week`, `dryland_days`, `session_minutes_max` | How many dry-land sessions, on which days, longest session | Checked mechanically |
| `double_days` | Which days already have two sessions; minimum gap between sessions | Interference spacing |
| `goals` | One primary goal with a number and a date; secondary goals | Phase design, tests |
| `competition_dates` | Swim meets, HYDROX events in the window | Taper and peak placement |
| `plan_weeks`, `start_date` | ≥ 12 weeks; start Monday | Plan length |
| `excluded_movements` | Movements the athlete must not do (clinician advice, pain, no equipment). Write each one in the plan's `language` **and** in English, plus the common gym names for it (e.g. `salto na caixa`, `box jump`), because the check matches substrings of exercise names | Checked mechanically |
| `training_terms` | Which training terms the athlete already uses (RM, RIR, RPE, EMOM, AMRAP, for time, superset, deload); `[]` when none | How much the glossary teaches: a known term gets a short legend entry, an unknown one gets step-by-step how and an example (rules COM-1) |
| `limits` | Anything else: sleep, work shifts, travel weeks | Deloads, scheduling |

## Value formats

`profile-example.json` (same folder) is the template. These rules cover the cases it does not show:

- **Days.** One abbreviation set per language, used everywhere (`dryland_days`, `swim.sessions.days`, `hydrox.days`, `double_days.days`, the plan's `day` fields), because `check_plan.py` compares them as strings. pt-BR: `Seg Ter Qua Qui Sex Sáb Dom`. English: `Mon Tue Wed Thu Fri Sat Sun`.
- **`sex`.** `"female"`, `"male"`, or `null` when declined.
- **`swim.times`, `strength.known`.** Free-form keys: the event name (`"200 m IM"`) and the lift name as the athlete says it (`"back squat"`). Record only what is known; a lift with no number is left out and listed in `notes` as a week-1 test.
- **`swim.strokes`.** An IM event implies all four strokes: list them, and ask which one is the main stroke and which is weakest.
- **`other_training`.** A list of objects `{"activity": "CrossFit", "days": ["Ter", "Qui"], "intensity": "hard", "minutes": 60}`; `[]` when none.
- **`hydrox` when not done.** `{"does_it": false}` and every other `hydrox` key `null`; skip the `hydrox.format` question.
- **`double_days` when none.** `{"days": [], "min_gap_h": null}`.
- **`screening`.** `answers` holds one entry per screening question (`cardio`, `conditions`, `joint_injury`, `surgery_pregnancy`), each `"no"` or the athlete's words; `flags` lists every "yes"; `clearance` says who cleared what, or `null`. For a knee condition, ask the athlete about each INJ-1 default the clinician may have cleared, one by one: squat and leg-press depth, lunge, thruster or wall ball, burpee, repeated jumps. Then record each one as cleared, restricted (with the range) or not discussed, e.g. `"physio: full-depth squat, leg press, lunge, thruster and jumps cleared; knee extension only 90-45°"`. A movement the athlete only tolerates ("no pain") is not cleared.
- **`notes`.** Only what the athlete said or decided, and the fields left open with their reason ("does not know 1RM"). Method choices (the test format, the load scheme, the progression) belong to the coach under the rules, so they stay out of the profile: a choice written here reads to the coach and the validator as the athlete's request.
- **`start_date`.** A Monday. When the athlete gives another day, propose the next Monday and confirm it.
- **`plan_weeks`.** When a competition falls in the last two weeks of the window or within two weeks after it, propose extending `plan_weeks` so the event sits in the final week (the taper week) and confirm it.

## Completion criterion

1. Every field above is resolved and every screening question has an answer. An unanswered screening question stays open: ask it again. When the athlete declines a cardiovascular question, treat it as a cardiovascular flag without clearance.
2. Show the athlete a one-paragraph summary of the profile and get an explicit confirmation; correct and re-show until they confirm.
3. Write `profile.json` with the keys of `profile-example.json` and the value formats above, plus `screening`, `notes` and `summary` (the confirmed paragraph).
