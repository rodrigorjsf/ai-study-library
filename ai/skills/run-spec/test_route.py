import re
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
ROUTE = KIT / "route.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT))
from test_support import cursor_table_rows, review_report as report


def run_route(*arguments):
    return subprocess.run([sys.executable, "-I", str(ROUTE), *arguments], capture_output=True, text=True)


def route(text, directory):
    path = Path(directory) / "review-1.md"
    path.write_text(text)
    return run_route(str(path))


def verdict(result):
    assert result.returncode == 0 and result.stderr == "", result
    fields = dict(line.split(": ", 1) for line in result.stdout.splitlines())
    return fields["blocking"], fields["advisory"], fields["route"]


with tempfile.TemporaryDirectory() as tmp:
    assert verdict(route(report(), tmp)) == ("0", "0", "clean")

    only_unproven = report(Standards="COUNT: 0 proven, 2 unproven", Design="COUNT: 0 proven, 1 unproven")
    assert verdict(route(only_unproven, tmp)) == ("0", "3", "advisory-only")

    one_proven_design = report(Design="COUNT: 1 proven, 0 unproven")
    assert verdict(route(one_proven_design, tmp)) == ("1", "0", "blocking")

    one_proven_standards = report(Standards="COUNT: 1 proven, 0 unproven")
    assert verdict(route(one_proven_standards, tmp)) == ("1", "0", "blocking")

    only_unverified = report(Acceptance="COUNT: 0 blocking, 3 unverified")
    assert verdict(route(only_unverified, tmp)) == ("0", "0", "clean")

    only_needs_human = report(Security="COUNT: 0 blocking, 2 needs-human")
    assert verdict(route(only_needs_human, tmp)) == ("0", "2", "advisory-only")

    only_uxaix = report(**{"UX_AIX": "COUNT: 4"})
    assert verdict(route(only_uxaix, tmp)) == ("0", "4", "advisory-only")

    only_hygiene = report(Hygiene="COUNT: 1")
    assert verdict(route(only_hygiene, tmp)) == ("1", "0", "blocking")

    everything = report(Acceptance="COUNT: 2 blocking, 1 unverified", Standards="COUNT: 1 proven, 3 unproven",
                        Security="COUNT: 1 blocking, 2 needs-human", Design="COUNT: 2 proven, 1 unproven",
                        Hygiene="COUNT: 1", **{"UX_AIX": "COUNT: 4"})
    assert verdict(route(everything, tmp)) == ("7", "10", "blocking")

    counts_line = route(everything, tmp).stdout.splitlines()[0]
    assert counts_line == ("counts: Acceptance 2/1, Standards 1 proven/3 unproven, Security 1, UX/AIX 4, "
                           "Design 2 proven/1 unproven, Hygiene 1"), counts_line

    skipped = report().replace("## UX/AIX\n- none\n", "## UX/AIX\nskipped: no UI or agent-surface files\n")
    skipped_result = route(skipped, tmp)
    assert verdict(skipped_result) == ("0", "0", "clean")
    assert "UX/AIX skipped" in skipped_result.stdout, skipped_result.stdout

    quoting_a_count = report().replace(
        "## Standards\n- none\n",
        '## Standards\n- [hard] a.py:1 rule — said "COUNT: 9 proven, 9 unproven". Proof: `x` → y\n')
    assert verdict(route(quoting_a_count, tmp)) == ("0", "0", "clean")

    acceptance_with_recipe = (
        "## Acceptance\nrecipe: .claude/skills/verify-todo/ — feature map entries: Add an item; List items\n"
        '- [PASS] "Prints `ok`" — `todo.py list` → ok (S), screenshot: /tmp/run/verify-1/screenshots/list.png\n'
        "scope-creep:\n- none\nHEAD: abc1234\nCOUNT: 0 blocking, 0 unverified\n\n")
    with_recipe_line = report().replace("## Acceptance\n- none\nCOUNT: 0 blocking, 0 unverified\n\n", acceptance_with_recipe)
    assert with_recipe_line != report()
    assert verdict(route(with_recipe_line, tmp)) == ("0", "0", "clean")


def failure(text, directory, *, mentions):
    result = route(text, directory)
    assert result.returncode == 2 and result.stdout == "", result
    assert mentions in result.stderr, result.stderr


with tempfile.TemporaryDirectory() as tmp:
    old_standards_count = report(Standards="COUNT: 3")
    failure(old_standards_count, tmp, mentions="Standards")

    old_design_count = report(Design="COUNT: 2")
    failure(old_design_count, tmp, mentions="Design")

    failure(report().replace("COUNT: 0 blocking, 0 needs-human\n", ""), tmp, mentions="Security")
    failure(report().replace("## Hygiene\n- none\nCOUNT: 0\n", ""), tmp, mentions="Hygiene")
    failure(report() + "## Design\n- none\nCOUNT: 0 proven, 0 unproven\n", tmp, mentions="Design")
    failure(report(Acceptance="COUNT: x blocking, 0 unverified"), tmp, mentions="Acceptance")

    missing = run_route(str(Path(tmp) / "absent.md"))
    assert missing.returncode == 2 and missing.stdout == "" and "absent.md" in missing.stderr, missing

    no_argument = run_route()
    assert no_argument.returncode == 2 and no_argument.stdout == "", no_argument


TABLE_CRITERION = '"per-stretch p90 is no worse than whole-track; the table is in the PR"'
DEFERRED_LINE = f"- [DEFERRED] {TABLE_CRITERION} — deferred-to-step-7: docs/alignment-table.md"

with tempfile.TemporaryDirectory() as tmp:
    deferred_round = report(findings={"Acceptance": [
        "recipe: none — feature map entries: none", DEFERRED_LINE,
        '- [PASS] "prints ok" — `python3 tool.py` → ok (A)', "scope-creep:", "- none", "HEAD: abc1234"]},
        Acceptance="COUNT: 0 blocking, 0 unverified, 1 deferred")
    assert verdict(route(deferred_round, tmp)) == ("0", "0", "clean")
    import findings as findings_module
    state_dir = Path(tmp) / "state"
    state_dir.mkdir()
    report_path = state_dir / "review-1.md"
    fix_path = state_dir / "review-1-fix.md"
    report_path.write_text(deferred_round)
    assert findings_module.state_findings(state_dir) == ([], []), findings_module.state_findings(state_dir)

    deferred_and_fail = report(findings={"Acceptance": [
        DEFERRED_LINE, '- [FAIL] "clear resets ids" — `python3 todo.py clear` → ids reused (A)']},
        Acceptance="COUNT: 1 blocking, 0 unverified, 1 deferred")
    assert verdict(route(deferred_and_fail, tmp)) == ("1", "0", "blocking")
    report_path.write_text(deferred_and_fail)
    fix_path.write_text("STATUS: GREEN\nFINDINGS:\n- A1 fixed — ids no longer reused\n")
    found, problems = findings_module.state_findings(state_dir)
    assert problems == [] and [(f.axis, f.outcome) for f in found] == [("acceptance", "fixed")], (found, problems)
    assert found[0].text.startswith("[FAIL]"), found

    failure_free = report(Acceptance="COUNT: 0 blocking, 0 unverified, x deferred")
    bad = route(failure_free, tmp)
    assert bad.returncode == 2 and "Acceptance" in bad.stderr, bad

for corpus_report in sorted((KIT / "fixtures/review-corpus").glob("*/review-[0-9].md")):
    old_shape = run_route(str(corpus_report))
    assert old_shape.returncode == 0, (corpus_report, old_shape)

verifier_text = (KIT / "agents/acceptance-verifier.md").read_text()
for rule in ("PR-content criterion", "never read the live pull request body",
             "deferred-to-step-7: <path in REPO or under $STATE>",
             "When another clause fails, the line is FAIL",
             "A link to a ticket report never counts as content in the pull request",
             "COUNT: <fail + scope-creep> blocking, <unverified> unverified, <deferred> deferred"):
    assert rule in verifier_text, rule


def count_line_of(path):
    lines = [line for line in path.read_text().splitlines() if line.startswith("COUNT: ")]
    assert len(lines) == 1, (path, lines)
    return re.sub(r"<[^>]*>", "1", lines[0])


with tempfile.TemporaryDirectory() as tmp:
    briefs = {
        "Acceptance": KIT / "agents/acceptance-verifier.md",
        "Standards": KIT / "axes/standards.md",
        "Security": KIT / "axes/security.md",
        "UX/AIX": KIT / "axes/ux-aix.md",
        "Design": KIT / "axes/design.md",
    }
    for axis, brief in briefs.items():
        written = report(**{axis.replace("/", "_"): count_line_of(brief)})
        result = route(written, tmp)
        assert result.returncode == 0, (axis, result)

    standards = count_line_of(briefs["Standards"])
    design = count_line_of(briefs["Design"])
    assert standards == design == "COUNT: 1 proven, 1 unproven", (standards, design)


verifier_text = (KIT / "agents/acceptance-verifier.md").read_text()
assert "`TMPDIR` set to `OUT_DIR`" not in verifier_text
assert "mktemp -d -t <SLUG>-verify-XXXXXX" in verifier_text
assert "append its path to `OUT_DIR/tmpdirs`" in verifier_text
assert "Never set `TMPDIR` to OUT_DIR or to any path under REPO, `$STATE` or `$GITDIR`" in verifier_text
assert "Run its steps with `TMPDIR` set to your temp directory" in verifier_text

skill_text = (KIT / "SKILL.md").read_text()
step_six, step_seven = skill_text.split("\n## 6. ")[1].split("\n## 7. ")
cleanup = 'while read -r d; do case $d in */<slug>-verify-*) rm -rf -- "$d" ;; esac; done'
assert cleanup in step_six and "$STATE/verify-<r>/tmpdirs" in step_six, "step 6 removes the verifier's temp directories"
assert "$STATE/verify-final-<m>/tmpdirs" in step_seven, "the closing acceptance removes them too"
assert "`tmpdirs`" in skill_text.split("\n## 1. ")[0], "STATE lists the tmpdirs file"

readme_text = (KIT / "README.md").read_text()
temp_rows = [row for row in cursor_table_rows(readme_text) if row.startswith("| Verifier temp files |")]
assert len(temp_rows) == 1 and temp_rows[0].count("outside the repository") >= 2, temp_rows

print("ok")
