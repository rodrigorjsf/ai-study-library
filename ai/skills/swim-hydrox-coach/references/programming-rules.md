# Programming rules

The numbered rules a plan is built from and graded against. Each rule has:

- **Applies when**: the profile condition that switches it on.
- **Rule**: a bound you can check in `plan.json`.
- **Basis**: `S##` sources in `evidence.md`, or `[Inf]` for coaching convention.

The coach cites rule IDs in `rule_ids`. The validator grades every rule `PASS`, `FAIL` or `NA`.

Where a rule is `[Inf]`, its bound is a conservative default. A plan may depart from it only with a note to the athlete that says why.

## Safety

### SAF-1 Screening gates the plan
- Applies when: always.
- Rule: every flag in `profile.screening.flags` appears in `red_flags` or `substitutions`. A cardiovascular flag without clearance means no plan exists. `red_flags` lists:
  - joint pain that persists more than 24 h;
  - swelling or effusion;
  - chest pain, fainting or unusual breathlessness;
  - shoulder pain with tingling or lost range.
- Basis: [Inf]; no study validates this list. S80-S82 recommend exercise as treatment inside a clinical frame.

### SAF-2 Clinician restrictions win
- Applies when: the profile records an injury, a diagnosed joint condition or a clinician restriction.
- Rule: no exercise contradicts the restriction. Each restriction becomes a `substitutions` entry. Any load or range near the injured structure is marked "validate with your physio/physician" in an exercise note or in `how_to_use`.
- Basis: [Inf].

## Returning athlete and load management

### ADP-1 Re-entry ramp
- Applies when: the athlete is returning after ≥ 3 months off dry-land work, or has < 6 months of training age.
- Rule: weeks 1-2 run at RPE ≤ 7 (RIR ≥ 3) on every main lift, with technique-oriented reps of 8-12. No set is taken to failure before week 3. The one exception is the week-1 test set of TST-1: under ADP-1 it is a submaximal set of 3-8 reps stopped at RIR ≥ 3 (one RIR more on lower-body lifts), and the first true RM test comes at the first re-test.
- Basis: S54, S55, S28; [Inf].

### LOAD-1 Hard-day budget
- Applies when: always.
- Rule: count the high-intensity days in a week: dry-land days at RPE ≥ 8 or with a metabolic circuit, plus every fixed hard session in the profile (pool race-pace or threshold sets, HYDROX, CrossFit). That count is ≤ 3 in base phases and ≤ 4 at peak. Hard days are never 3 in a row.
- When `swim.sessions.set_by` names a club, school or masters coach, the plan cannot know which pool days are hard and cannot schedule pool tests. Count the fixed non-pool hard sessions against the budget. Make every dry-land session that shares a day with the pool conditional: when that day's pool session was hard (race pace, threshold, a time trial), the dry-land session drops to its stated lighter version (RPE ≤ 7, no test, no metabolic circuit). Pool tests are taken in a window of weeks ("when the school times one, or ask the coach to time a 100 m"), not on a fixed day.
- Basis: [Inf]; S43.

### LOAD-2 Interference spacing
- Applies when: the profile has double days, or dry-land shares a day with a pool session.
- Rule: heavy or power dry-land work and a hard endurance session on the same day are ≥ 3 h apart, or the plan says it cannot be. Heavy lower-body strength sits ≥ 24 h before a technique-critical or race-pace swim session, and ≥ 48 h before HYDROX.
- Basis: S43, S44 (≥ 3 h same-day gap); S45, S46 (effects 15-20 min after); [Inf] for the 24 h and 48 h gaps.

### LOAD-3 Dry-land frequency and time fit the profile
- Applies when: always.
- Rule:
  - dry-land sessions per week ≤ `dryland_sessions_per_week`;
  - every session falls on a day in `dryland_days`;
  - `duration_min` ≤ `session_minutes_max`;
  - each session's warm-up, blocks and cool-down fit `duration_min`, counting work, rest and changeovers.
- Basis: profile; checked by `check_plan.py` from each block's `minutes`.

### LOAD-4 Weekly progression cap
- Applies when: always.
- Rule: between consecutive non-deload weeks, the weekly hard-set count per movement pattern rises by no more than about 20%, and the load target by no more than 2-10% (or one 2.5 kg step). Only a test week between them allows a larger reset of loads; `check_plan.py` enforces the load cap, on kg loads and on %1RM targets.
- Basis: S28; [Inf].

## Strength, power, endurance

### STR-1 Strength base
- Applies when: always.
- Rule:
  - ≥ 2 sessions/week train the major patterns (hip hinge, squat or leg press or a knee-friendly substitute, horizontal pull, vertical pull, horizontal or vertical push).
  - Main lifts run 2-4 sets in the strength phases.
  - Main lifts reach ≥ 80% 1RM or RPE 8 (RIR 2) at least in the strength phase, except where SAF-2 or INJ rules cap the load.
- Basis: S27, S28, S29, S30, S01, S02; [Inf] for a 4th set (S27 used 2-3) and for reading RPE 8 as RIR 2.

### STR-2 Pulling dominates
- Applies when: the athlete swims.
- Rule: weekly upper-body pulling sets (rows, pull-ups, pulldowns, pull-overs) ≥ pushing sets. Every week includes a vertical pull.
- Basis: S19, S03 (upper-body strength associates with performance); [Inf].

### STR-3 Shoulder care every week
- Applies when: the athlete swims.
- Rule: every week has ≥ 2 sets of each of external rotation, scapular control (Y/T/W, serratus) and posterior shoulder work, with ≤ 5 shoulder exercises in total, at light-moderate load.
- Basis: S07 (≤ 5 exercises); S23, S24 (shoulder-pain prevalence); [Inf] for the set count and weekly frequency.

### STR-4 Trunk
- Applies when: always. It is stricter for fly and breast swimmers.
- Rule:
  - Every week has anti-extension, anti-rotation and lateral trunk work.
  - Fly and breast swimmers get anti-extension work in every session. Loaded spinal extension is capped at 2 sets/week, controlled.
  - Core is presented to the athlete as support, not as a proven time-gain for adults.
- Basis: S05, S06 (core stability, youth swimmers); S22; S70 (ski-ergometer analogue); [Inf] for the exercise categories and the 2-set cap.

### PWR-1 Power for starts and turns
- Applies when: target events are ≤ 100 m or `goals` mention starts or turns. A softer form applies to 200 m.
- Rule: from the second phase on, ≥ 1 session/week has a power block. The block uses 3-5 sets of ≤ 6 reps at 30-70% 1RM with fast concentric intent and ≥ 2 min rest, and comes before fatiguing work. The no-jump options (INJ-1) are allowed.
- Basis: S27 (30-70% 1RM, fast intent); S03, S04, S09, S10, S11 (power for starts and turns); [Inf] for sets, reps and rest.

### END-1 Local muscular endurance
- Applies when: always. It is required when the athlete does HYDROX or 200 m events.
- Rule: muscular-endurance work uses 15-30+ reps at 40-60% 1RM, or a bodyweight or event load, with < 90 s rest. It never displaces the STR-1 strength work. It sits at the end of the session or in its own circuit.
- Basis: S28, S31.

### CAL-1 Calisthenics progressions
- Applies when: `modality_preference` is calisthenics or mixed, or the equipment is limited.
- Rule:
  - Bodyweight exercises progress by leverage, band, tempo (3-5 s eccentric), pauses, stability or unilateral work before adding reps.
  - Move to the harder variation when the current one passes about 12 reps at RIR 2 and the harder one can be done for about 6 reps; add reps only when no harder variation reaches about 6 reps.
  - Lower-body bodyweight work gets external load (backpack, sandbag, band) once single-leg variations reach more than 15 reps.
  - The plan does not claim bodyweight lower-body work builds maximal strength.
- Basis: S32, S33, S34 (push-ups and bands match bench); [Inf] for the whole progression ladder and its rep triggers, and for lower body.

## Conditioning and event specificity

### CON-1 Event-distance bias
- Applies when: always.
- Rule: dry-land conditioning matches the main event:
  - 50 m: short maximal efforts (≤ 15 s) with full recovery, and no long circuits.
  - 100 m: adds 20-60 s hard efforts with work:rest of 1:3 to 1:5.
  - 200 m: adds 2-4 min hard-but-sustainable mixed efforts plus upper-body endurance.

  The pool carries most aerobic development, so dry-land conditioning sits in ≤ 2 sessions/week.
- Basis: S14, S15, S16, S17 (event energetics), S48 (HIIT, adolescents); [Inf] for the effort durations, work:rest ratios and the 2-session cap.

### CON-2 Respiratory muscle training is optional
- Applies when: the athlete agrees and has a device.
- Rule: if used, 50-80% of maximal inspiratory pressure, for 6-8 weeks, presented as moderate-quality evidence.
- Basis: S51.

### STK-1 Stroke-specific emphasis
- Applies when: the profile names a main stroke.
- Rule: each main stroke gets its matching emphasis:
  - free and back: lats, triceps and rotational trunk;
  - fly: lats, pecs, triceps, hip extension and anti-extension trunk;
  - breast: hip adductors and posterior chain, with knee load reviewed (STK-2).

  Every stroke, and the dolphin-kick athlete in particular, gets hip-extension and fast hip and knee flexion-extension work. The plan labels these choices as mechanism-based.
- Basis: S19, S20, S21, S22, S12; [Inf].

### STK-2 Breaststroke knee
- Applies when: the athlete swims breaststroke or IM and has knee pain history or a knee condition.
- Rule: no high-volume knee-dominant dry-land work lands on the days with high breaststroke volume. The substitutions include reducing breaststroke kick volume first.
- Basis: S25, S26.

### HYD-1 Station coverage
- Applies when: the athlete does HYDROX or HYROX.
- Rule: across each 4-week span, the plan trains every station pattern the event contains, using the event's movement or its INJ substitute:
  - pull ergometers (SkiErg, rowing);
  - sled push and sled pull, or substitutes;
  - loaded carry;
  - burpee;
  - lunge pattern;
  - squat-to-press (thruster or wall ball).
- Basis: S64, S65, S67.

### HYD-2 Leverage stations get the volume
- Applies when: HYD-1 applies.
- Rule: the row and lunge get the most station-specific volume, and the thruster and burpee patterns get regular volume, all progressed toward the event's reps by the final phase. The plan follows INJ-1 limits where they apply.
- Basis: S67 (row and lunge explain most HYROX time); S75 (fatigued-lunge knee loading, recreational women); [Inf] for carrying HYROX race data over to HYDROX.

### HYD-3 Compromised sessions
- Applies when: HYD-1 applies and the plan is past its first phase.
- Rule: ≤ 1 swim-or-erg-plus-station "brick" session per week, and only if the profile has pool access on a dry-land day. Otherwise the brick is an erg-plus-station circuit. It is never in a deload week or within 48 h before HYDROX.
- Basis: S78, S79, S76; [Inf].

### HYD-4 Circuit format matches the aim
- Applies when: a block has format `emom`, `amrap` or `circuit`.
- Rule: EMOM for technique and pacing practice; AMRAP or for-time for metabolic stress, which counts as a hard day under LOAD-1. Rounds and work are stated.
- Basis: S76, S77.

### HYD-5 Loads stated honestly
- Applies when: HYD-1 applies.
- Rule: when the profile records the event loads, the plan builds toward them. When the loads are unknown, the plan uses HYROX Open or Pro loads as a labelled placeholder ladder and tells the athlete to confirm with the organiser.
- Basis: S64, S65.

## Injury substitutions

### INJ-1 Knee cartilage, patellofemoral pain or knee osteoarthritis
- Applies when: the profile records any of these, a knee surgery, or knee pain on lunges, squats or jumps.
- Rule:
  - **Clinician clearance overrides a default, movement by movement.** Each default below holds unless `screening.clearance` names that movement (or its range) as cleared by a physician or physiotherapist; then the plan programs the cleared range, cites the clearance in the exercise note, and keeps every restriction the clinician did state (SAF-2). A clearance for one movement never clears another: full-depth squat says nothing about jumps. Tolerance the athlete reports without a clinician ("no pain") is not a clearance.
  - **Squat and leg press**: knee flexion limited to about 0-50° (box squat, short-range leg press). Knee extension machine only through 90-45°.
  - **Lunge**: replaced by a no-stride split squat (S88) or a lunge onto a ~10 cm platform (S89), depth-limited. A short step alone raised patellofemoral load in deep flexion (S89), so it is not a substitute. Step-up to a low box and reverse lunge are untested [Inf]. Sets are capped so form holds; stop at the first form fault or pain.
  - **Thruster or wall ball**: replaced by box-depth thruster or push press.
  - **Burpee**: step-out version, no jump.
  - **Jumps**: no repeated jumping or landings. Power comes from the no-jump options: fast concentric strength at 30-70% 1RM, sled or trap-bar from a static start, medicine-ball throws from standing or kneeling, eccentric cable work. All are labelled as untested in swimmers where so.
  - **Every knee-loading exercise** has a note. For a default range it says the range is a starting point for the physio, not a cleared value. For a cleared movement it names the clearance and the self-regulation cue: cut range or load at the first knee symptom, and check the knee 24 h later (pain, swelling).
  - The plan never tells the athlete to avoid exercise; exercise is core treatment.
- Basis: S80, S81, S82, S83, S84, S85, S86, S87, S88, S89, S90, S91, S75, S10, S12.

### INJ-2 Shoulder pain history
- Applies when: the profile records shoulder pain, impingement, instability or surgery.
- Rule:
  - No behind-the-neck pressing or pulling.
  - Overhead pressing replaced by landmine or neutral-grip press within pain-free range.
  - STR-3 dose is ≥ 3 sets per exercise.
  - Dips and kipping pull-ups are excluded.
- Basis: S07, S23, S24; [Inf].

### INJ-3 Low back pain history
- Applies when: the profile records low-back pain or a spondylolysis or disc history.
- Rule:
  - No loaded spinal flexion under fatigue.
  - Heavy hinges use trap-bar or Romanian deadlift at RPE ≤ 7 in the first phase.
  - Anti-extension work in every session.
  - Butterfly-style loaded extension is excluded.
- Basis: S22; [Inf].

## Periodisation, deload, taper

### PER-1 Phases
- Applies when: always.
- Rule: the plan has ≥ 3 phases, e.g. base or re-entry, then strength, then power or event-specific, then peak or taper when a competition falls in the window. Each phase lasts ≥ 3 weeks, except a taper.
- Basis: S35, S36; [Inf].

### PER-2 Undulation for trained athletes
- Applies when: training age ≥ 1 year.
- Rule: within a week, the main-lift intensity varies across sessions: one heavy session, and one lighter or speed session.
- Basis: S36, S35.

### PRG-1 Progression is explicit
- Applies when: always.
- Rule: every microcycle's `focus` states what changes from the previous one (load, sets, reps, variation, or density). Week-to-week prescriptions of a main lift are never identical across more than 2 consecutive microcycles outside a deload.
- Basis: S28; [Inf].

### PRG-2 Loads are anchored
- Applies when: always.
- Rule: every main lift's `intensity` is one of:
  - a kg value derived from a stated RM;
  - %1RM with a week-1 test that produces the 1RM;
  - RPE/RIR.

  Estimated 1RMs come only from sets of ≤ 10 reps. RIR targets on lower-body lifts are 1 rep more conservative than on upper-body lifts; `check_plan.py` checks this per session.
- Basis: S37, S38, S39, S40, S41, S42.

### LD-1 Deload
- Applies when: always.
- Rule: deload every 4-6 weeks with `deload: true`:
  - sets cut by about 40-50%;
  - same frequency and exercises;
  - RPE ≤ 7;
  - no full week off.

  A deload also follows a competition week.
- Basis: S56, S57, S58, S59 (4-6-week interval, frequency kept); [Inf] for the 40-50% cut, RPE ≤ 7 and the post-competition deload.

### LD-2 Taper before a target race
- Applies when: `competition_dates` holds a target swim meet or HYDROX inside the plan window.
- Rule:
  - The final 1-2 weeks before the race cut dry-land volume by 40-60%.
  - Intensity is kept, with 1-2 short sessions per week.
  - Heavy lower-body and high-soreness eccentric work ends 7-10 days before the race.
  - No new exercise appears in the last 2-3 weeks.
  - In the final 7 weeks, accumulated dry-land load is not raised above the preceding block.
- Basis: S60, S61 (swim-volume taper); S63 (heavy lifts last 5-8 days out in strength sports); S62 (association, n = 7); S47; [Inf]: no trial isolates the dry-land taper, and 7-10 days is the conservative side of S63.

## Testing

### TST-1 Baseline and re-tests
- Applies when: always.
- Rule: `tests` includes a strength test for each main lift and at least one pool time trial, both scheduled in week 1 and again in weeks 6 and 12 (or the last week before the taper).
  - **Strength test:** 3-8RM, estimating 1RM by Epley or Brzycki for tracking change; when ADP-1 applies, the week-1 test is the submaximal set it defines, with RIR added to the reps in the estimate. A bodyweight max-reps test at RIR 1 is allowed.
  - **Pool time trial:** a 50 m trial for sprinters; 200 m plus 400 m (or 100 m plus 200 m) for critical swim speed; or the target event.

  HYDROX athletes add a station benchmark (e.g. 1000 m SkiErg or row time).
- Basis: S40, S41, S52, S53, S08 (monitor, don't predict); [Inf] for the Epley/Brzycki formulas and the RIR adjustment.

### TST-2 Claims match evidence
- Applies when: always.
- Rule: every athlete-facing claim of an effect matches `evidence.md` at its strength. The plan's notes say where evidence is thin (adults, HYDROX, injuries). `references` lists only `evidence.md` source lines, copied whole.
- Basis: evidence.md.

## Communication

### COM-1 Plain language the athlete can execute alone
- Applies when: always.
- Rule: an athlete who has never heard a training term can run every session from the PDF alone.
  - **Every exercise says how hard to go in plain words first.** Example: "pare quando ainda daria para fazer mais 3 repetições". The number or abbreviation (RIR 3, RPE 7, 80% do 1RM) follows in parentheses, so the athlete can learn it, and the validator can grade the load. An abbreviation never stands alone.
  - **`glossary` explains every abbreviation and every training term the plan uses.** Abbreviations include RIR, RPE, 1RM, EMOM and CSS; training terms include superset, descarga and metcon. Each entry says what the term means and how to do it, step by step, with an example; a term listed in the profile's `training_terms` may get a short legend entry instead. `check_plan.py` rejects an abbreviation missing from `glossary`.
  - **When loads come from a reserve-reps target or a test percentage,** `how_to_use` or `glossary` gives the procedure for finding the first load. Example: warm-up sets climbing in steps, then the first set that stops with the target reps left, with one worked example in kg.
  - **No internal codes in athlete text.** Rule IDs belong only in `rule_ids`, and session keys only in the `session` fields: name a session by its day or name. The `[Inf]` tag is internal; say "isto é uma inferência, sem estudo direto" instead. Source IDs (`S##`) may follow a claim of an effect, and `how_to_use` explains once what they point to.
- Basis: [Inf]: a prescription the athlete cannot decode is not executed as written.
