"""Kit tests: check_plan.py checks, the render gate, and the integrity of the rules and evidence files.

Run: python3 -I tests/test_kit.py   (exits non-zero on the first failure)
"""
import copy
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "scripts"))
import check_plan  # noqa: E402

RULES_MD = os.path.join(KIT, "references", "programming-rules.md")
EVIDENCE_MD = os.path.join(KIT, "references", "evidence.md")
PROFILE = os.path.join(KIT, "tests", "fixtures", "profile-synthetic.json")
RULES = check_plan.rule_ids_in(open(RULES_MD, encoding="utf-8").read())
SOURCES = check_plan.source_ids_in(open(EVIDENCE_MD, encoding="utf-8").read())


def profile():
    with open(PROFILE, encoding="utf-8") as fh:
        return json.load(fh)


def exercise(name, sets=3, reps="8", intensity="RPE 7 (RIR 3)", rest_s=90, notes=None, rule_ids=None):
    return {"name": name, "sets": sets, "reps": reps, "intensity": intensity, "rest_s": rest_s,
            "tempo": None, "notes": notes, "rule_ids": rule_ids or []}


def good_plan():
    """A minimal 12-week plan that passes every check against the synthetic profile."""
    micros = []
    for first in range(1, 13, 2):
        deload = first in (5, 11)
        micros.append({
            "weeks": [first, first + 1], "phase": "P1", "deload": deload, "focus": "f", "rule_ids": ["PRG-1"],
            "sessions": [{"session": "A", "day": "Seg", "blocks": [{
                "name": "Principal", "format": "straight", "rounds": None, "minutes": 20,
                "exercises": [exercise("Remada curvada com barra", intensity="60 kg"),
                              exercise("Supino reto", intensity="RPE 7 (RIR 3)")]}]}],
        })
    return {
        "schema_version": 2, "language": "pt-BR", "title": "t", "goal": "g", "start_date": "2027-01-04",
        "weeks_total": 12, "how_to_use": ["x"], "intensity_scale": [], "red_flags": ["x"],
        "schedule": [{"day": "Seg", "slots": [{"time": "PM", "kind": "dryland", "label": "A"}]}],
        "phases": [{"id": "P1", "name": "Base", "weeks": [1, 12], "focus": "f", "rule_ids": ["PER-1"]}],
        "sessions": {"A": {"name": "A", "modality": "gym", "duration_min": 40,
                           "warmup": ["8 min de remo leve"], "cooldown": ["3 min de alongamento"]}},
        "microcycles": micros,
        "tests": [{"name": "5RM", "weeks": [1, 6, 12], "protocol": "p", "metric": "kg"}],
        "substitutions": [], "references": ["S60 Bosquet L, et al."],
    }


def errors(plan, prof=None):
    return check_plan.check(plan, prof or profile(), RULES, SOURCES)["errors"]


def first_block(plan, micro=0):
    return plan["microcycles"][micro]["sessions"][0]["blocks"][0]


# --- check_plan: existing behaviour ---------------------------------------------------------------

def test_good_plan_passes():
    assert errors(good_plan()) == [], errors(good_plan())


def test_bad_fixture_fails_from_the_command_line():
    proc = subprocess.run([sys.executable, "-I", os.path.join(KIT, "scripts", "check_plan.py"),
                           os.path.join(KIT, "tests", "fixtures", "plan-bad.json"), PROFILE, RULES_MD],
                          capture_output=True, text=True)
    assert proc.returncode == 1, proc.stdout


# --- check_plan: session time --------------------------------------------------------------------

def test_block_without_minutes_fails():
    plan = good_plan()
    del first_block(plan)["minutes"]
    assert any("minutes" in e for e in errors(plan)), errors(plan)


def test_session_whose_parts_exceed_its_duration_fails():
    plan = good_plan()
    first_block(plan)["minutes"] = 35  # 8 warm-up + 35 + 3 cool-down = 46 > 40
    assert any("46 min" in e for e in errors(plan)), errors(plan)


def test_block_minutes_below_its_rest_floor_fails():
    plan = good_plan()
    block = first_block(plan)
    block["exercises"][0]["sets"] = 6
    block["exercises"][0]["rest_s"] = 180  # 6 x (180 + 20) s = 20 min for one exercise alone
    assert any("floor" in e for e in errors(plan)), errors(plan)


# --- check_plan: load progression ----------------------------------------------------------------

def test_load_jump_above_ten_percent_fails():
    plan = good_plan()
    first_block(plan, 4)["exercises"][0]["intensity"] = "70 kg"  # weeks 9-10 vs 60 kg in weeks 7-8, no test between
    assert any("+16.7%" in e for e in errors(plan)), errors(plan)


def test_load_jump_within_ten_percent_or_one_plate_passes():
    plan = good_plan()
    first_block(plan, 4)["exercises"][0]["intensity"] = "66 kg (≈80% do 1RM est. 82 kg)"  # the first kg is the load
    assert errors(plan) == [], errors(plan)
    first_block(plan, 4)["exercises"][0]["intensity"] = "20 kg"
    first_block(plan, 3)["exercises"][0]["intensity"] = "17,5 kg"  # +14% but a single 2.5 kg step
    assert errors(plan) == [], errors(plan)


def test_load_jump_after_a_test_week_passes():
    plan = good_plan()
    first_block(plan, 3)["exercises"][0]["intensity"] = "80 kg"  # weeks 7-8 follow the week-6 test
    assert errors(plan) == [], errors(plan)


# --- check_plan: knee notes ----------------------------------------------------------------------

def test_knee_loading_exercise_without_knee_note_fails_for_a_knee_profile():
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Remo ergômetro 4 x 500 m", sets=1, reps="500 m", rest_s=60))
    assert any("knee" in e for e in errors(plan)), errors(plan)


def test_knee_note_or_inj1_satisfies_the_knee_check():
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Leg press curto", rest_s=60, notes="Joelho: amplitude 0-50°."))
    first_block(plan)["exercises"].append(exercise("Agachamento no banco", rest_s=60, rule_ids=["INJ-1"]))
    first_block(plan)["minutes"] = 25
    assert errors(plan) == [], errors(plan)


def test_knee_check_is_off_without_a_knee_history():
    prof = profile()
    prof["screening"] = {"answers": {}, "flags": [], "clearance": None}
    prof["excluded_movements"] = []
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Afundo", rest_s=60))
    assert errors(plan, prof) == [], errors(plan, prof)


# --- check_plan: tests ---------------------------------------------------------------------------

def test_tests_must_start_in_week_one_and_stay_in_the_plan():
    plan = good_plan()
    plan["tests"][0]["weeks"] = [2, 14]
    errs = errors(plan)
    assert any("week 1" in e for e in errs) and any("14" in e for e in errs), errs


# --- render gate ---------------------------------------------------------------------------------

def render(run_dir):
    return subprocess.run([sys.executable, "-I", os.path.join(KIT, "scripts", "render_pdf.py"), run_dir],
                          capture_output=True, text=True)


def run_dir_with(verdict=None, plan=None):
    run = tempfile.mkdtemp()
    with open(os.path.join(run, "plan.json"), "w", encoding="utf-8") as fh:
        json.dump(plan or good_plan(), fh)
    with open(os.path.join(run, "profile.json"), "w", encoding="utf-8") as fh:
        json.dump(profile(), fh)
    if verdict is not None:
        with open(os.path.join(run, "verdict.json"), "w", encoding="utf-8") as fh:
            json.dump(verdict, fh)
    return run


def test_render_refuses_without_a_verdict():
    assert "REFUSED: no verdict.json" in render(run_dir_with()).stderr


def test_render_refuses_a_fail_verdict():
    assert "REFUSED: validator verdict is 'FAIL'" in render(run_dir_with({"verdict": "FAIL"})).stderr


def test_render_refuses_a_verdict_for_another_plan():
    proc = render(run_dir_with({"verdict": "PASS", "plan_sha256": "0" * 64}))
    assert "sha256 mismatch" in proc.stderr, proc.stderr


def test_render_refuses_a_plan_that_fails_check_plan():
    plan = good_plan()
    plan["weeks_total"] = 4
    assert "REFUSED: check_plan.py found errors" in render(run_dir_with({"verdict": "PASS"}, plan)).stderr


# --- rules and evidence integrity ----------------------------------------------------------------

# Sources taken from the earlier companion study, which is not shipped (see the provenance line of evidence.md).
COMPANION = {f"S{n:02d}" for n in [*range(1, 8), 26, 43, *range(48, 56), 68, *range(80, 88), 91]}


def test_rules_parse_and_cite_known_sources():
    text = open(RULES_MD, encoding="utf-8").read()
    assert len(RULES) == 34, sorted(RULES)
    cited = set(re.findall(r"\bS\d\d\b", text))
    assert cited <= SOURCES, sorted(cited - SOURCES)


def test_research_backed_source_urls_appear_in_the_research():
    research = "".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(KIT, "docs", "research", "*.md")))
    missing = []
    for line in open(EVIDENCE_MD, encoding="utf-8").read().split("## Sources", 1)[1].splitlines():
        match = re.match(r"(S\d\d+)\s.*?(https?://\S+)$", line)
        if not match or match.group(1) in COMPANION:
            continue
        url = match.group(2).rstrip(".")
        pmid = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", url)
        if url not in research and not (pmid and f"PMID {pmid.group(1)}" in research):
            missing.append(match.group(1))
    assert not missing, missing


def test_evidence_findings_cite_listed_sources():
    body = open(EVIDENCE_MD, encoding="utf-8").read().split("## Sources", 1)[0]
    cited = set(re.findall(r"\bS\d\d\b", body))
    assert cited <= SOURCES, sorted(cited - SOURCES)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
