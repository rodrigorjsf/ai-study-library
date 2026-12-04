#!/usr/bin/env python3
"""Mechanical checks of plan.json against profile.json and the rule catalogue.

Usage: check_plan.py PLAN_JSON PROFILE_JSON RULES_MD
Prints a JSON report and exits 0 when no error was found, 1 otherwise.
"""
import json
import os
import re
import sys

FORMATS = {"straight", "superset", "circuit", "emom", "amrap", "intervals"}
ROUNDED_FORMATS = {"circuit", "emom", "amrap", "intervals"}
MODALITIES = {"gym", "calisthenics", "circuit", "mixed"}
KINDS = {"swim", "dryland", "hydrox", "crossfit", "other", "rest"}
MIN_WEEKS = 12
MAX_WEEKS_WITHOUT_DELOAD = 6
MAX_LOAD_STEP = 0.10      # LOAD-4: load target rises at most 10% between consecutive non-deload microcycles
PLATE_KG = 2.5            # a step of one small plate is always allowed
WORK_S = 20               # floor of work time per set, for the block-minutes floor
KNEE_HISTORY = ("knee", "joelho", "patel", "cartil", "menisc", "acl", "lca")
KNEE_LOADING = ("squat", "agach", "lunge", "afundo", "avanço", "leg press", "step-up", "step up", "subida no",
                "split", "búlgar", "bulgarian", "thruster", "wall ball", "burpee", "jump", "salto", "sled", "trenó",
                "knee extension", "extensora", "extensão de joelho", "remo ergômetro", "remo no ergômetro",
                "rowing", "rower", "row erg", "pistol", "box", "caixa")
# COM-1: athlete text the checks below read. Machine fields (rule IDs, enums, dates, keys) are skipped.
NOT_ATHLETE_TEXT = {"references", "rule_ids", "language", "start_date", "format", "modality", "kind", "day",
                    "session", "id", "phase", "schema_version", "weeks"}
ABBREVIATION = re.compile(r"\b\w*[A-Z]{2,}\w*\b")
NEEDS_NO_GLOSSARY = re.compile(r"^(?:[IVXLC]+|HYDROX|HYROX|AM|PM)$")
PLAIN_WORD = re.compile(r"[^\W\d_]{2,}")
UNITS = {"kg", "min", "km", "rpm", "cal", "bpm"}
MIN_PLAIN_WORDS = 3
# Movement patterns for PRG-2 (leg vs upper reserve) and the LOAD-4 weekly set count. First match wins.
PATTERNS = [
    ("vertical push", ("desenvolvimento", "shoulder press", "overhead press", "push press")),
    ("horizontal push", ("supino", "chest press", "bench", "flexão", "push-up", "push up")),
    ("vertical pull", ("barra fixa", "pull-up", "pull up", "puxada", "pulldown", "chin-up")),
    ("horizontal pull", ("remada", r"\brow\b")),
    ("hinge", ("terra", "deadlift", "rdl", "hip thrust", "swing", "good morning", "stiff")),
    ("knee-dominant", ("leg press", "agach", "squat", "afundo", "lunge", "step-up", "step up", "split", "búlgar",
                       "bulgarian")),
]
LEG_PATTERNS = {"hinge", "knee-dominant"}
BODYWEIGHT = ("peso corporal", "bodyweight", "prancha", "plank", "dead bug", "body saw", "flexão", "push-up",
              "hollow", "bird dog", "mountain climber", "copenhag", "superman")
SET_STEP = 0.20           # LOAD-4: weekly sets per pattern rise about 20% at most (warning)


def rule_ids_in(rules_md):
    return set(re.findall(r"^#{2,4}\s+([A-Z]{2,4}-\d+)\b", rules_md, flags=re.M))


def source_ids_in(evidence_md):
    return set(re.findall(r"^(S\d\d+)\s", evidence_md, flags=re.M))


def nonempty_str(value):
    return isinstance(value, str) and value.strip() != ""


def minutes_in(lines):
    """Sum of the `N min` mentions in warm-up or cool-down lines."""
    return sum(int(n) for line in lines or [] for n in re.findall(r"(\d+)\s*min\b", str(line)))


def kg_in(text):
    """The first kg value an intensity string names (the prescribed load), or None."""
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*kg\b", str(text or ""), flags=re.I)
    return float(match.group(1).replace(",", ".")) if match else None


def pct_1rm_in(text):
    """The first "N% of (estimated) 1RM" an intensity string names, or None."""
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:do|da|de|of|of the)?\s*e?1RM", str(text or ""), flags=re.I)
    return float(match.group(1).replace(",", ".")) if match else None


def block_floor_min(block):
    """Minutes a block needs at least: work and rest it prescribes, without changeovers."""
    exercises = block.get("exercises") or []
    sets = [ex.get("sets") if isinstance(ex.get("sets"), int) else 1 for ex in exercises]
    rests = [ex.get("rest_s") if isinstance(ex.get("rest_s"), int) else 0 for ex in exercises]
    rounds = block.get("rounds") if isinstance(block.get("rounds"), int) else 1
    fmt = block.get("format")
    if fmt == "straight":
        seconds = sum(s * (r + WORK_S) for s, r in zip(sets, rests))
    elif fmt == "superset":
        seconds = max(sets or [0]) * (WORK_S * len(exercises) + max(rests or [0]))
    elif fmt == "emom":
        seconds = rounds * 60
    else:
        seconds = rounds * WORK_S * len(exercises)
    return seconds / 60


def athlete_strings(node, path="plan"):
    """Yield (path, text) for every athlete-facing string of the plan."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, list):
        for i, item in enumerate(node):
            yield from athlete_strings(item, f"{path}[{i}]")
    elif isinstance(node, dict):
        for key, value in node.items():
            if key not in NOT_ATHLETE_TEXT:
                yield from athlete_strings(value, f"{path}.{key}" if path != "plan" else key)


def plain_words(text):
    """Words of plain language in a string: letters only, no abbreviation, no unit."""
    return [w for w in PLAIN_WORD.findall(str(text or ""))
            if not ABBREVIATION.fullmatch(w) and w.lower() not in UNITS]


def check_plain_language(plan, known_rules, err):
    """COM-1: abbreviations are explained, internal codes stay out of what the athlete reads."""
    glossary = plan.get("glossary")
    if glossary is not None and not isinstance(glossary, list):
        err("glossary", "must be a list of {term, name, meaning, how, example}")
        glossary = []
    defined = set()
    for i, entry in enumerate(glossary or []):
        entry = entry if isinstance(entry, dict) else {}
        for key in ("term", "meaning", "how"):
            if not nonempty_str(entry.get(key)):
                err(f"glossary[{i}]", f"missing `{key}` (what the term means and how to do it)")
        defined.update(re.findall(r"\w+", str(entry.get("term") or "")))
    keys = {k for k in (plan.get("sessions") or {}) if len(k) >= 2}
    undefined = {}
    for where, text in athlete_strings(plan):
        for rid in sorted(set(re.findall(r"\b[A-Z]{2,4}-\d+\b", text)) & known_rules):
            err(where, f"rule ID {rid!r} in athlete text; keep rule IDs in `rule_ids`")
        if "[Inf]" in text:
            err(where, "the [Inf] tag is internal; say in plain words that the point is an inference")
        for key in sorted(keys):
            if re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", text):
                err(where, f"session key {key!r} in athlete text; name the session by its day or name")
        rule_prefixes = {rid.split("-")[0] for rid in re.findall(r"\b[A-Z]{2,4}-\d+\b", text) if rid in known_rules}
        for token in ABBREVIATION.findall(text):
            if token in defined or token in rule_prefixes or NEEDS_NO_GLOSSARY.match(token):
                continue
            undefined.setdefault(token, where)
    # The PDF prints these formats with their abbreviation ("a cada minuto (EMOM)"), so the glossary explains it.
    printed = {"emom": "EMOM", "amrap": "AMRAP"}
    for i, micro in enumerate(plan.get("microcycles") or []):
        for j, ms in enumerate(micro.get("sessions") or []):
            for k, block in enumerate(ms.get("blocks") or []):
                token = printed.get(block.get("format"))
                if token and token not in defined:
                    undefined.setdefault(token, f"microcycles[{i}].sessions[{j}].blocks[{k}].format")
    for token, where in sorted(undefined.items()):
        err(where, f"abbreviation {token!r} is not explained in `glossary` (first use here)")


def pattern_of(name):
    low = str(name or "").lower()
    for pattern, terms in PATTERNS:
        if any(re.search(t, low) if t.startswith("\\b") else t in low for t in terms):
            return pattern
    return None


def min_rir(text):
    """The lowest reps-in-reserve target an intensity names ("RIR 3", "RIR ≥ 4", "RIR 0-1" -> 0), or None."""
    values = [int(v) for v in re.findall(r"RIR\s*(?:≥|>=)?\s*(\d+)", str(text or ""))]
    return min(values) if values else None


def first_number(text):
    match = re.search(r"\d+(?:[.,]\d+)?", str(text or ""))
    return float(match.group(0).replace(",", ".")) if match else None


def check_progressions(plan, profile, err, warn):
    """PRG-2 leg reserve (error), CAL-1 bodyweight reps and LOAD-4 weekly sets per pattern (warnings)."""
    calisthenics = profile.get("modality_preference") in ("calisthenics", "mixed")
    micros = sorted((m for m in plan.get("microcycles") or [] if isinstance(m.get("weeks"), list) and m["weeks"]),
                    key=lambda m: m["weeks"][0])
    last_reps, last_sets = {}, None
    strength_weeks = {w for t in plan.get("tests") or [] if re.search(r"\bkg\b|RM\b", str(t.get("metric") or ""))
                      for w in t.get("weeks") or []}
    for i, micro in enumerate(plan.get("microcycles") or []):
        for j, ms in enumerate(micro.get("sessions") or []):
            leg, upper = [], []
            for block in ms.get("blocks") or []:
                for ex in block.get("exercises") or []:
                    rir, pattern = min_rir(ex.get("intensity")), pattern_of(ex.get("name"))
                    if rir is not None and pattern:
                        (leg if pattern in LEG_PATTERNS else upper).append((rir, ex.get("name")))
            if leg and upper and min(leg)[0] < min(upper)[0] + 1:
                err(f"microcycles[{i}].sessions[{j}]",
                    f"leg lift {min(leg)[1]!r} keeps {min(leg)[0]} reps in reserve, upper lift {min(upper)[1]!r} keeps "
                    f"{min(upper)[0]}: legs keep at least 1 more (PRG-2)")
    for micro in micros:
        if micro.get("deload") is True:
            continue
        span = f"weeks {micro['weeks'][0]}-{micro['weeks'][-1]}"
        sets = {}
        for ms in micro.get("sessions") or []:
            for block in ms.get("blocks") or []:
                for ex in block.get("exercises") or []:
                    name, pattern = ex.get("name"), pattern_of(ex.get("name"))
                    if pattern and isinstance(ex.get("sets"), int):
                        sets[pattern] = sets.get(pattern, 0) + ex["sets"]
                    text = f"{name} {ex.get('intensity')}".lower()
                    loaded = kg_in(ex.get("intensity")) is not None or pct_1rm_in(ex.get("intensity")) is not None
                    if calisthenics and not loaded and any(t in text for t in BODYWEIGHT):
                        key, reps = (ms.get("session"), name), first_number(ex.get("reps"))
                        if reps is not None and key in last_reps and reps > last_reps[key]:
                            warn(span, f"{name}: {last_reps[key]:g} -> {reps:g} in `reps` with the same variation; "
                                       "CAL-1 progresses bodyweight work by position before reps")
                        if reps is not None:
                            last_reps[key] = reps
        test_week = any(w in strength_weeks for w in range(micro["weeks"][0], micro["weeks"][-1] + 1))
        if last_sets is not None and not test_week:  # a test week's warm-up sets are not hard sets
            for pattern, count in sorted(sets.items()):
                prev = last_sets.get(pattern, 0)
                if prev and count > max(-(-prev * (1 + SET_STEP) // 1), prev + 1):
                    warn(span, f"{pattern}: {prev} -> {count} sets a week, above the ~20% step of LOAD-4")
        last_sets = sets


def knee_case(profile):
    text = json.dumps([profile.get("screening"), profile.get("excluded_movements"), profile.get("limits")],
                      ensure_ascii=False).lower()
    return any(term in text for term in KNEE_HISTORY)


def check(plan, profile, known_rules, known_sources=None):
    errors = []
    warnings = []

    def err(where, msg):
        errors.append(f"{where}: {msg}")

    def warn(where, msg):
        warnings.append(f"{where}: {msg}")

    for key in ("title", "goal", "start_date", "language"):
        if not nonempty_str(plan.get(key)):
            err("plan", f"missing `{key}`")

    weeks_total = plan.get("weeks_total")
    wanted = max(MIN_WEEKS, int(profile.get("plan_weeks") or 0))
    if not isinstance(weeks_total, int) or weeks_total < wanted:
        err("plan", f"weeks_total must be an integer >= {wanted}, got {weeks_total!r}")
        weeks_total = weeks_total if isinstance(weeks_total, int) else 0

    for i, slot_day in enumerate(plan.get("schedule") or []):
        for slot in slot_day.get("slots") or []:
            if slot.get("kind") not in KINDS:
                err(f"schedule[{i}]", f"kind {slot.get('kind')!r} not in {sorted(KINDS)}")
    if not plan.get("schedule"):
        err("plan", "missing `schedule`")

    def check_rule_list(where, ids, required):
        ids = ids or []
        if required and not ids:
            err(where, "cites no rule_ids")
        for rid in ids:
            if rid not in known_rules:
                err(where, f"unknown rule id {rid!r}")

    phase_ids = set()
    for i, phase in enumerate(plan.get("phases") or []):
        where = f"phases[{i}]"
        phase_ids.add(phase.get("id"))
        check_rule_list(where, phase.get("rule_ids"), True)
    if not phase_ids:
        err("plan", "missing `phases`")

    sessions = plan.get("sessions") or {}
    if not sessions:
        err("plan", "missing `sessions`")
    for key, session in sessions.items():
        where = f"sessions.{key}"
        if session.get("modality") not in MODALITIES:
            err(where, f"modality {session.get('modality')!r} not in {sorted(MODALITIES)}")
        if not nonempty_str(session.get("name")):
            err(where, "missing name")
        limit = profile.get("session_minutes_max")
        dur = session.get("duration_min")
        if not isinstance(dur, int) or dur <= 0:
            err(where, "duration_min must be a positive integer")
        elif isinstance(limit, int) and dur > limit:
            err(where, f"duration_min {dur} exceeds athlete limit {limit}")

    excluded = [m.lower() for m in profile.get("excluded_movements") or []]
    allowed_days = set(profile.get("dryland_days") or [])
    per_week_limit = profile.get("dryland_sessions_per_week")

    covered = []
    exercise_count = 0
    knee = knee_case(profile)
    loads = []
    for i, micro in enumerate(plan.get("microcycles") or []):
        where = f"microcycles[{i}]"
        span = micro.get("weeks")
        if not (isinstance(span, list) and len(span) == 2 and all(isinstance(w, int) for w in span)
                and 1 <= span[0] <= span[1] and span[1] - span[0] <= 1):
            err(where, f"weeks must be [first, last] spanning 1-2 weeks, got {span!r}")
        else:
            covered.extend(range(span[0], span[1] + 1))
        if micro.get("phase") not in phase_ids:
            err(where, f"phase {micro.get('phase')!r} not defined in phases")
        if not isinstance(micro.get("deload"), bool):
            err(where, "deload must be true or false")
        check_rule_list(where, micro.get("rule_ids"), True)
        micro_sessions = micro.get("sessions") or []
        if not micro_sessions:
            err(where, "has no sessions")
        if isinstance(per_week_limit, int) and len(micro_sessions) > per_week_limit:
            err(where, f"{len(micro_sessions)} dry-land sessions per week exceeds athlete limit {per_week_limit}")
        for j, ms in enumerate(micro_sessions):
            w2 = f"{where}.sessions[{j}]"
            if ms.get("session") not in sessions:
                err(w2, f"session {ms.get('session')!r} not defined in sessions")
            if allowed_days and ms.get("day") not in allowed_days:
                err(w2, f"day {ms.get('day')!r} not in athlete's dry-land days {sorted(allowed_days)}")
            blocks = ms.get("blocks") or []
            if not blocks:
                err(w2, "has no blocks")
            session_def = sessions.get(ms.get("session")) or {}
            total = minutes_in(session_def.get("warmup")) + minutes_in(session_def.get("cooldown"))
            for k, block in enumerate(blocks):
                minutes = block.get("minutes")
                if not (isinstance(minutes, int) and minutes >= 1):
                    err(f"{w2}.blocks[{k}]", "minutes must be an integer >= 1 (the block's planned duration)")
                    continue
                total += minutes
                floor = block_floor_min(block)
                if minutes + 0.5 < floor:
                    err(f"{w2}.blocks[{k}]", f"minutes {minutes} is below the floor of its sets, work and rest ({floor:.1f} min)")
            dur = session_def.get("duration_min")
            if isinstance(dur, int) and total > dur:
                err(w2, f"warm-up + blocks + cool-down = {total} min exceeds the session's duration_min {dur}")
            for k, block in enumerate(blocks):
                w3 = f"{w2}.blocks[{k}]"
                fmt = block.get("format")
                if fmt not in FORMATS:
                    err(w3, f"format {fmt!r} not in {sorted(FORMATS)}")
                if fmt in ROUNDED_FORMATS and not (isinstance(block.get("rounds"), int) and block["rounds"] >= 1):
                    err(w3, f"format {fmt} needs integer rounds >= 1")
                exercises = block.get("exercises") or []
                if not exercises:
                    err(w3, "has no exercises")
                for m, ex in enumerate(exercises):
                    w4 = f"{w3}.exercises[{m}]"
                    exercise_count += 1
                    name = ex.get("name")
                    if not nonempty_str(name):
                        err(w4, "missing name")
                        name = ""
                    if not (isinstance(ex.get("sets"), int) and ex["sets"] >= 1):
                        err(w4, f"{name}: sets must be an integer >= 1")
                    if not nonempty_str(ex.get("reps")):
                        err(w4, f"{name}: missing reps")
                    if not nonempty_str(ex.get("intensity")):
                        err(w4, f"{name}: missing intensity")
                    elif len(plain_words(ex["intensity"])) < MIN_PLAIN_WORDS:
                        err(w4, f"{name}: intensity {ex['intensity']!r} needs plain words that say how hard to go (COM-1)")
                    if not (isinstance(ex.get("rest_s"), int) and ex["rest_s"] >= 0):
                        err(w4, f"{name}: rest_s must be an integer >= 0")
                    check_rule_list(w4, ex.get("rule_ids"), False)
                    if fmt == "emom" and ex.get("rest_s") not in (0, None):
                        err(w4, f"{name}: rest_s {ex.get('rest_s')} in an EMOM block; the rest is what is left of the minute, so rest_s is 0")
                    for bad in excluded:
                        if bad and bad in name.lower():
                            err(w4, f"{name}: contains excluded movement {bad!r}")
                    if knee and any(term in name.lower() for term in KNEE_LOADING):
                        noted = any(term in str(ex.get("notes") or "").lower() for term in KNEE_HISTORY)
                        if not noted and "INJ-1" not in (ex.get("rule_ids") or []):
                            err(w4, f"{name}: knee-loading exercise for an athlete with a knee history needs a knee note or INJ-1")
                    if isinstance(span, list) and len(span) == 2:
                        loads.append((span[0], micro.get("deload") is True, tuple(span), ms.get("session"), name,
                                      kg_in(ex.get("intensity")), pct_1rm_in(ex.get("intensity")), w4))

    if weeks_total:
        expected = list(range(1, weeks_total + 1))
        if sorted(covered) != expected:
            missing = sorted(set(expected) - set(covered))
            dupes = sorted({w for w in covered if covered.count(w) > 1})
            extra = sorted(set(covered) - set(expected))
            err("microcycles", f"weeks must cover 1..{weeks_total} once each; missing {missing}, repeated {dupes}, extra {extra}")

    deload_weeks = set()
    for micro in plan.get("microcycles") or []:
        span = micro.get("weeks")
        if micro.get("deload") is True and isinstance(span, list) and len(span) == 2:
            deload_weeks.update(range(span[0], span[1] + 1))
    run = 0
    for week in range(1, (weeks_total or 0) + 1):
        run = 0 if week in deload_weeks else run + 1
        if run > MAX_WEEKS_WITHOUT_DELOAD and week < weeks_total:
            err("microcycles", f"more than {MAX_WEEKS_WITHOUT_DELOAD} consecutive weeks without a deload (week {week})")
            break
    if weeks_total and not deload_weeks:
        err("microcycles", "no deload microcycle")

    strength_weeks = set()  # weeks of a strength test (metric in kg or RM): only these reset gym loads
    for i, test in enumerate(plan.get("tests") or []):
        weeks = test.get("weeks")
        if not (isinstance(weeks, list) and weeks and all(isinstance(w, int) for w in weeks)):
            err(f"tests[{i}]", "weeks must be a non-empty list of integers")
            continue
        if re.search(r"\bkg\b|RM\b", str(test.get("metric") or "")):
            strength_weeks.update(weeks)
        if 1 not in weeks:
            err(f"tests[{i}]", "must be scheduled in week 1 (baseline)")
        outside = [w for w in weeks if not 1 <= w <= (weeks_total or 0)]
        if outside:
            err(f"tests[{i}]", f"weeks {outside} fall outside the plan's 1..{weeks_total}")

    # LOAD-4 compares the kg load when the intensity names one, else the %1RM target (no plate step for %).
    last = {}
    for first, deload, span, session, name, kg, pct, where in sorted(loads, key=lambda row: row[0]):
        unit, value = ("kg", kg) if kg is not None else ("% of 1RM", pct)
        if deload or value is None:
            continue
        key = (session, name, unit)
        if key in last:
            prev, prev_span = last[key]
            after_test = any(prev_span[0] <= w < first for w in strength_weeks)
            step_ok = unit == "kg" and value - prev <= PLATE_KG
            if prev_span != span and not after_test and not step_ok and value > prev * (1 + MAX_LOAD_STEP):
                shown = (f"load {prev:g} -> {value:g} kg" if unit == "kg" else f"target {prev:g}% -> {value:g}% of 1RM")
                err(where, f"{name}: {shown} is +{(value / prev - 1) * 100:.1f}%, above the {MAX_LOAD_STEP:.0%} step of LOAD-4")
        last[key] = (value, span)

    if not plan.get("tests"):
        err("plan", "missing `tests`")
    if not plan.get("references"):
        err("plan", "missing `references`")
    if known_sources is not None:
        for i, ref in enumerate(plan.get("references") or []):
            sid = ref.split()[0] if isinstance(ref, str) and ref.strip() else ""
            if sid not in known_sources:
                err(f"references[{i}]", f"must start with a source ID from evidence.md, got {str(ref)[:40]!r}")
    if not plan.get("red_flags"):
        err("plan", "missing `red_flags`")
    if exercise_count == 0:
        err("plan", "no exercises")
    check_plain_language(plan, known_rules, err)
    check_progressions(plan, profile, err, warn)

    return {"ok": not errors, "errors": errors, "warnings": warnings, "exercises": exercise_count,
            "weeks_covered": sorted(set(covered))}


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    with open(argv[1], encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(argv[2], encoding="utf-8") as fh:
        profile = json.load(fh)
    with open(argv[3], encoding="utf-8") as fh:
        known_rules = rule_ids_in(fh.read())
    if not known_rules:
        sys.exit(f"no rule ids found in {argv[3]}")
    evidence = os.path.join(os.path.dirname(os.path.abspath(argv[3])), "evidence.md")
    known_sources = None
    if os.path.exists(evidence):
        with open(evidence, encoding="utf-8") as fh:
            known_sources = source_ids_in(fh.read())
    report = check(plan, profile, known_rules, known_sources)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
