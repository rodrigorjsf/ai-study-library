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


PLAIN = "pare com 3 repetições sobrando (RIR 3)"
LEG = "pare com 4 repetições sobrando (RIR 4)"  # legs keep 1 more in reserve (PRG-2)


def load(kg):
    """An intensity that leads with a kg load and still says in plain words how hard to go."""
    return f"{kg} kg, {PLAIN}"


def exercise(name, sets=3, reps="8", intensity=PLAIN, rest_s=90, notes=None, rule_ids=None):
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
                "exercises": [exercise("Remada curvada com barra", intensity=load(60)),
                              exercise("Supino reto")]}]}],
        })
    return {
        "schema_version": 2, "language": "pt-BR", "title": "t", "goal": "g", "start_date": "2027-01-04",
        "weeks_total": 12, "how_to_use": ["x"], "intensity_scale": [], "red_flags": ["x"],
        "glossary": [
            {"term": "RIR", "name": "repetições em reserva", "meaning": "quantas repetições ainda sobrariam",
             "how": "pare a série quando sentir que só faria mais 3", "example": "RIR 3: parar com 3 sobrando"},
            {"term": "1RM", "name": "carga máxima de 1 repetição", "meaning": "o peso que você levanta 1 vez",
             "how": "o plano estima a partir do teste", "example": None}],
        "schedule": [{"day": "Seg", "slots": [{"time": "PM", "kind": "dryland", "label": "Treino de força"}]}],
        "phases": [{"id": "P1", "name": "Base", "weeks": [1, 12], "focus": "f", "rule_ids": ["PER-1"]}],
        "sessions": {"A": {"name": "Força", "modality": "gym", "duration_min": 40,
                           "warmup": ["8 min de remo leve"], "cooldown": ["3 min de alongamento"]}},
        "microcycles": micros,
        "tests": [{"name": "Teste de força", "weeks": [1, 6, 12], "protocol": "p", "metric": "kg"}],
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
    first_block(plan, 4)["exercises"][0]["intensity"] = load(70)  # weeks 9-10 vs 60 kg in weeks 7-8, no test between
    assert any("+16.7%" in e for e in errors(plan)), errors(plan)


def test_load_jump_within_ten_percent_or_one_plate_passes():
    plan = good_plan()
    first_block(plan, 4)["exercises"][0]["intensity"] = f"66 kg (≈80% do 1RM est. 82 kg), {PLAIN}"  # the first kg is the load
    assert errors(plan) == [], errors(plan)
    first_block(plan, 4)["exercises"][0]["intensity"] = load(20)
    first_block(plan, 3)["exercises"][0]["intensity"] = load("17,5")  # +14% but a single 2.5 kg step
    assert errors(plan) == [], errors(plan)


def test_load_jump_after_a_test_week_passes():
    plan = good_plan()
    first_block(plan, 3)["exercises"][0]["intensity"] = load(80)  # weeks 7-8 follow the week-6 test
    assert errors(plan) == [], errors(plan)


def test_percent_of_1rm_jump_above_ten_percent_fails():
    plan = good_plan()
    first_block(plan, 3)["exercises"][1]["intensity"] = f"carga leve, empurre rápido (35% do 1RM estimado)"
    first_block(plan, 4)["exercises"][1]["intensity"] = f"carga leve, empurre rápido (45% do 1RM estimado)"
    errs = errors(plan)  # weeks 7-8 -> 9-10, no test week between
    assert any("35% -> 45% of 1RM" in e for e in errs), errs


def test_a_pool_test_does_not_reset_gym_loads():
    plan = good_plan()
    plan["tests"].append({"name": "100 m livre", "weeks": [1, 8], "protocol": "p", "metric": "tempo em segundos"})
    first_block(plan, 4)["exercises"][0]["intensity"] = load(70)  # weeks 9-10 vs 60 kg in 7-8; week 8 is a pool test
    assert any("+16.7%" in e for e in errors(plan)), errors(plan)


def test_percent_of_1rm_step_within_ten_percent_passes():
    plan = good_plan()
    first_block(plan, 3)["exercises"][1]["intensity"] = f"carga leve, empurre rápido (45% do 1RM estimado)"
    first_block(plan, 4)["exercises"][1]["intensity"] = f"carga leve, empurre rápido (49% do 1RM estimado)"
    assert errors(plan) == [], errors(plan)


# --- check_plan: EMOM rest, leg reserve, calisthenics and set-count progressions -------------------

def warnings_of(plan, prof=None):
    return check_plan.check(plan, prof or profile(), RULES, SOURCES)["warnings"]


def test_emom_exercise_with_rest_fails():
    plan = good_plan()
    block = first_block(plan)
    block.update(format="emom", rounds=10, minutes=10)
    block["exercises"] = [exercise("Remo", sets=1, reps="12 cal", rest_s=20)]
    plan["glossary"].append({"term": "EMOM", "meaning": "a cada minuto", "how": "comece a cada minuto", "example": None})
    errs = errors(plan)
    assert any("EMOM" in e and "rest_s" in e for e in errs), errs


def test_leg_lift_with_the_same_reserve_as_upper_lifts_fails():
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Leg press", rest_s=60, notes="Joelho: ok.",
                                                   intensity="pare com 3 repetições sobrando (RIR 3)"))
    first_block(plan)["minutes"] = 25
    errs = errors(plan)
    assert any("PRG-2" in e for e in errs), errs
    first_block(plan)["exercises"][-1]["intensity"] = "pare com 4 repetições sobrando (RIR 4)"
    assert errors(plan) == [], errors(plan)


def test_bodyweight_exercise_adding_reps_is_a_warning():
    plan = good_plan()
    for micro, reps in ((0, "8"), (1, "10")):
        first_block(plan, micro)["exercises"].append(exercise("Prancha com alcance", sets=2, reps=reps, rest_s=30,
                                                              intensity="controle total, quadril parado, peso corporal"))
    assert errors(plan) == [], errors(plan)
    assert any("CAL-1" in w and "Prancha com alcance" in w for w in warnings_of(plan)), warnings_of(plan)


def test_weekly_sets_of_a_pattern_rising_over_twenty_percent_is_a_warning():
    plan = good_plan()
    first_block(plan, 1)["exercises"][1]["sets"] = 5  # bench 3 -> 5 sets/week, weeks 1-2 -> 3-4, no strength test between
    first_block(plan, 1)["minutes"] = 25
    assert errors(plan) == [], errors(plan)
    assert any("LOAD-4" in w and "horizontal push" in w for w in warnings_of(plan)), warnings_of(plan)


def test_a_strength_test_week_adds_warm_up_sets_without_a_set_count_warning():
    plan = good_plan()
    plan["tests"][0]["weeks"] = [1, 3, 12]  # weeks 3-4 hold a strength test: its warm-up sets are not hard sets
    first_block(plan, 1)["exercises"][1]["sets"] = 5
    first_block(plan, 1)["minutes"] = 25
    assert not any("LOAD-4" in w for w in warnings_of(plan)), warnings_of(plan)


# --- scripts: progression table and plan diff -----------------------------------------------------

def write_plan(plan):
    path = os.path.join(tempfile.mkdtemp(), "plan.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(plan, fh)
    return path


def test_progression_table_lists_each_exercise_week_by_week():
    proc = subprocess.run([sys.executable, "-I", os.path.join(KIT, "scripts", "progression_table.py"), write_plan(good_plan())],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "Supino reto" in proc.stdout and "1-2" in proc.stdout and "11-12" in proc.stdout, proc.stdout


def test_plan_diff_passes_a_wording_change_and_fails_a_numeric_one():
    old = good_plan()
    new = copy.deepcopy(old)
    new["how_to_use"] = ["texto novo"]
    first_block(new)["exercises"][1]["intensity"] = "pare quando ainda sairiam 3 (RIR 3)"
    script = os.path.join(KIT, "scripts", "plan_diff.py")
    same = subprocess.run([sys.executable, "-I", script, write_plan(old), write_plan(new)], capture_output=True, text=True)
    assert same.returncode == 0, same.stdout
    first_block(new)["exercises"][0]["sets"] = 4
    first_block(new)["exercises"][0]["intensity"] = load(62.5)
    moved = subprocess.run([sys.executable, "-I", script, write_plan(old), write_plan(new)], capture_output=True, text=True)
    assert moved.returncode == 1 and "sets" in moved.stdout and "kg" in moved.stdout, moved.stdout


def test_sample_run_plan_passes_the_current_checks():
    run = os.path.join(KIT, "tests", "sample-run")
    with open(os.path.join(run, "plan.json"), encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(os.path.join(run, "profile.json"), encoding="utf-8") as fh:
        prof = json.load(fh)
    assert errors(plan, prof) == [], errors(plan, prof)[:5]


# --- check_plan: knee notes ----------------------------------------------------------------------

def test_knee_loading_exercise_without_knee_note_fails_for_a_knee_profile():
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Remo ergômetro 4 x 500 m", sets=1, reps="500 m", rest_s=60))
    assert any("knee" in e for e in errors(plan)), errors(plan)


def test_knee_note_or_inj1_satisfies_the_knee_check():
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Leg press curto", rest_s=60, notes="Joelho: amplitude 0-50°.", intensity=LEG))
    first_block(plan)["exercises"].append(exercise("Agachamento no banco", rest_s=60, rule_ids=["INJ-1"], intensity=LEG))
    first_block(plan)["minutes"] = 25
    assert errors(plan) == [], errors(plan)


def test_knee_check_is_off_without_a_knee_history():
    prof = profile()
    prof["screening"] = {"answers": {}, "flags": [], "clearance": None}
    prof["excluded_movements"] = []
    plan = good_plan()
    first_block(plan)["exercises"].append(exercise("Afundo", rest_s=60, intensity=LEG))
    assert errors(plan, prof) == [], errors(plan, prof)


# --- check_plan: tests ---------------------------------------------------------------------------

def test_tests_must_start_in_week_one_and_stay_in_the_plan():
    plan = good_plan()
    plan["tests"][0]["weeks"] = [2, 14]
    errs = errors(plan)
    assert any("week 1" in e for e in errs) and any("14" in e for e in errs), errs


# --- check_plan: plain language (COM-1) ------------------------------------------------------------

def test_abbreviation_missing_from_the_glossary_fails():
    plan = good_plan()
    first_block(plan)["exercises"][1]["intensity"] = "pare com a percepção de esforço em 7 (RPE 7)"
    errs = errors(plan)
    assert any("'RPE'" in e and "glossary" in e for e in errs), errs


def test_abbreviation_defined_in_the_glossary_passes():
    plan = good_plan()
    first_block(plan)["exercises"][1]["intensity"] = "pare com a percepção de esforço em 7 (RPE 7)"
    plan["glossary"].append({"term": "RPE", "name": "percepção de esforço", "meaning": "nota de 0 a 10",
                             "how": "dê a nota no fim da série", "example": None})
    assert errors(plan) == [], errors(plan)


def test_intensity_that_is_only_an_abbreviation_fails():
    plan = good_plan()
    first_block(plan)["exercises"][1]["intensity"] = "RIR 3"
    errs = errors(plan)
    assert any("plain words" in e for e in errs), errs


def test_rule_ids_and_inference_tags_stay_out_of_athlete_text():
    plan = good_plan()
    first_block(plan)["exercises"][1]["notes"] = "Ombro protegido (STR-3); efeito provável [Inf]."
    errs = errors(plan)
    assert any("'STR-3'" in e for e in errs) and any("[Inf]" in e for e in errs), errs


def test_session_key_in_athlete_text_fails():
    plan = good_plan()
    plan["sessions"]["TA"] = dict(plan["sessions"]["A"], name="Teste de força")
    plan["microcycles"][0]["sessions"][0]["session"] = "TA"
    plan["schedule"][0]["slots"][0]["label"] = "Seco TA: testes"
    errs = errors(plan)
    assert any("session key 'TA'" in e for e in errs), errs


def test_emom_block_needs_emom_in_the_glossary_because_the_pdf_prints_it():
    plan = good_plan()
    block = first_block(plan)
    block.update(format="emom", rounds=10, minutes=10)
    block["exercises"] = [exercise("Remo", sets=1, reps="12 cal", rest_s=0)]
    errs = errors(plan)
    assert any("'EMOM'" in e for e in errs), errs
    plan["glossary"].append({"term": "EMOM", "meaning": "a cada minuto", "how": "comece no início de cada minuto",
                             "example": None})
    assert errors(plan) == [], errors(plan)


def test_glossary_entry_needs_term_meaning_and_how():
    plan = good_plan()
    del plan["glossary"][0]["how"]
    errs = errors(plan)
    assert any("glossary[0]" in e and "how" in e for e in errs), errs


def test_roman_numerals_and_event_names_need_no_glossary():
    plan = good_plan()
    plan["athlete_summary"] = "condropatia grau IV, treina HYDROX e HYROX"
    assert errors(plan) == [], errors(plan)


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


def test_html_explains_terms_and_hides_session_keys():
    plan = good_plan()
    plan["sessions"]["TA"] = dict(plan["sessions"]["A"], name="Teste de força")
    plan["microcycles"][0]["sessions"][0]["session"] = "TA"
    run = run_dir_with(None, plan)
    proc = subprocess.run([sys.executable, "-I", os.path.join(KIT, "scripts", "render_pdf.py"), run, "--html-only"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    page = open(os.path.join(run, "plan.html"), encoding="utf-8").read()
    assert "Como ler este plano" in page and "pare a série quando sentir que só faria mais 3" in page
    assert "· TA<" not in page and ">Seg · A<" not in page, "session keys leak into the session head"


def test_each_how_to_use_item_is_its_own_unbreakable_card():
    plan = good_plan()
    plan["how_to_use"] = ["primeira instrução", "segunda instrução", "terceira instrução"]
    run = run_dir_with(None, plan)
    proc = subprocess.run([sys.executable, "-I", os.path.join(KIT, "scripts", "render_pdf.py"), run, "--html-only"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    page = open(os.path.join(run, "plan.html"), encoding="utf-8").read()
    # One long card breaks across pages and strands its bottom padding on a blank page.
    assert page.count('class="card how"') == 3, page.count('class="card how"')


def test_exercise_name_and_chips_form_one_head_the_note_may_flow():
    run = run_dir_with(None, good_plan())
    proc = subprocess.run([sys.executable, "-I", os.path.join(KIT, "scripts", "render_pdf.py"), run, "--html-only"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    page = open(os.path.join(run, "plan.html"), encoding="utf-8").read()
    # A long note must not drag the whole exercise to the next page: only name + chips stay together.
    assert page.count('<div class="ex-head"><div class="en">') == page.count('<div class="ex">') > 0


# --- rules and evidence integrity ----------------------------------------------------------------

# Sources taken from the earlier companion study, which is not shipped (see the provenance line of evidence.md).
COMPANION = {f"S{n:02d}" for n in [*range(1, 8), 26, 43, *range(48, 56), 68, *range(80, 88), 91]}


def test_rules_parse_and_cite_known_sources():
    text = open(RULES_MD, encoding="utf-8").read()
    assert len(RULES) == 35, sorted(RULES)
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
