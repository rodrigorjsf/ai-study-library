import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
LEDGER = KIT / "ledger.py"
sys.dont_write_bytecode = True

CLEAN_ENV = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
CLEAN_ENV.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=CLEAN_ENV)
    assert result.returncode == 0, (args, result.stderr)
    return result.stdout.strip()


def commit(repo, name, *trailers):
    (repo / name).write_text(name)
    git(repo, "add", name)
    args = ["commit", "-q", "-m", name]
    for trailer in trailers:
        args += ["--trailer", trailer]
    git(repo, *args)
    return git(repo, "rev-parse", "HEAD")


def ledger(repo, *args):
    return subprocess.run([sys.executable, "-I", str(LEDGER), *args], capture_output=True, text=True,
                          cwd=repo, env=CLEAN_ENV)


def lines(result):
    assert result.returncode == 0 and result.stderr == "", result
    return result.stdout.splitlines()


def fresh(tmp, name):
    repo = Path(tmp) / name
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    state = repo / ".git" / "run-spec" / "1-demo"
    state.mkdir(parents=True)
    return repo, state


def suite_final(state, status, head, tests="400 files / 10015 tests"):
    text = f"STATUS: {status}\nWAVE: final\nMERGED: none\nTESTS: {tests}\nSUMMARY: none\n"
    if head:
        text += f"HEAD: {head}\n"
    (state / "suite-final.md").write_text(text)


def fix_file(state, name, status, head, findings="- none"):
    text = (f"STATUS: {status}\nROUND: 1\nFINDINGS:\n{findings}\n"
            f"TESTS: make test → 12 passed\nALLOWED: none\n")
    if head:
        text += f"HEAD: {head}\n"
    (state / name).write_text(text)


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "gate")
    gated = commit(repo, "a", "Ticket: #1")

    assert lines(ledger(repo, "suite-gate", str(state), "HEAD"))[0].startswith("run: no suite-final.md")

    suite_final(state, "GREEN", gated)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [f"skip: suite-final.md GREEN at {gated[:7]}"]
    assert lines(ledger(repo, "suite-line", str(state), "HEAD")) == [
        f"full suite: GREEN — 400 files / 10015 tests (at {gated[:7]}, suite-final.md)"]

    late = commit(repo, "b", "Ticket: #2")
    verdict = lines(ledger(repo, "suite-gate", str(state), "HEAD"))
    assert verdict[0].startswith("run: ") and gated[:7] in verdict[0] and late[:7] in verdict[0], verdict
    assert lines(ledger(repo, "suite-line", str(state), "HEAD")) == [
        f"full suite: GREEN — 400 files / 10015 tests (at {gated[:7]}; WORK is {late[:7]}, not run at WORK)"]

    triaged = commit(repo, "c", "Triage-Round: 1")
    suite_final(state, "GREEN", late)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [f"skip: suite-final.md GREEN at {late[:7]}"]

    fixed = commit(repo, "d", "Review-Round: 1")
    fix_file(state, "review-1-fix.md", "GREEN", fixed)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [f"skip: review-1-fix.md GREEN at {fixed[:7]}"]
    assert lines(ledger(repo, "suite-line", str(state), "HEAD")) == [
        f"full suite: GREEN — make test → 12 passed (at {fixed[:7]}, review-1-fix.md)"]

    fix_file(state, "review-1-fix.md", "RED", fixed)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD"))[0].startswith("run: ")

    suite_final(state, "GREEN", None)
    (state / "review-1-fix.md").unlink()
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == ["run: suite-final.md has no HEAD: line"]

    suite_final(state, "RED", fixed)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == ["run: suite-final.md reads STATUS: RED"]
    assert lines(ledger(repo, "suite-line", str(state), "HEAD")) == [
        f"full suite: RED — 400 files / 10015 tests (at {fixed[:7]})"]

    (state / "suite-final.md").unlink()
    assert lines(ledger(repo, "suite-line", str(state), "HEAD")) == ["full suite: not run (halted)"]


REAPER_NOTICE = ("This is not a failure of the command. Claude Code stopped it because the system was critically low"
                 " on memory while the session was idle")
OUTCOME_RECORDS = {
    "wave-06.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: 06\nMERGED: #96, #97\nMERGE_FAILED: none\nRENAMED: none\nCLEANED: 2 worktrees, 2 branches\n"
        "TESTS: scoped — node --test <25 files> → no result: Claude Code killed the run because the system was"
        " critically low on memory\n"
        f"CUT_OFF: {REAPER_NOTICE}\nALLOWED: none\nSUMMARY: no test result\n")),
    "review-1-fix.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nROUND: 1\nFINDINGS:\n- A1 fixed — 1a2b3c4\n"
        "TESTS: node scripts/check.mjs → stopped after 805 top-level ok lines and 0 not ok\n"
        f"CUT_OFF: {REAPER_NOTICE}\nALLOWED: none\nHEAD: b2b41d29918a83e697ee7974fc65ad6da973e3c6\n")),
    "review-3-fix.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nROUND: 3\nFINDINGS:\n- none\n"
        "TESTS: node scripts/check.mjs → by then 806 tests had passed and none had failed; tests 806, pass 806, fail 0\n"
        f"CUT_OFF: {REAPER_NOTICE}\nALLOWED: none\n")),
    "bash-timeout.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: npm test → no result\nCUT_OFF: Command timed out after 10m 0s\n")),
    "command-timeout.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: npm test → 120 passed so far\n"
        "CUT_OFF: timeout: exit 124 after 3600s\n")),
    "terminated-by-timeout.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: npm test → 120 passed so far\n"
        "CUT_OFF: npm test terminated by timeout after 3600s\n")),
    "connection-timed-out.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: npm test → no result\nCUT_OFF: Connection timed out\n")),
    "no-commas.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: node --test → tests 806 pass 806 fail 0\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "no-commas-failed.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: node --test → tests 806 passed 806 failed 0\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "two-failed.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: pytest → 40 passed, 2 failed\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "repair-06-run2.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: 06\nTESTS: node --test → tests 1541, pass 1534, fail 2, cancelled 0\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "one-error.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: pytest → 40 passed, 1 error\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "errors-equals.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: python -m unittest → Ran 40 tests, errors=1\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "three-errors.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: pytest → 38 passed, 3 errors\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "failed-token.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: make test → FAILED before the reaper stopped it\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "zero-errors.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: pytest → 40 passed, 0 errors, errors=0, 0 failed\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "counted-zero-failed.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: pytest → 40 PASSED, 0 FAILED; FAILED: 0\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "counted-failed.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: pytest → 37 PASSED, 3 FAILED\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "tests-continued.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: npm test\n  suite a: 10 passed, 2 failed\nCUT_OFF: timeout: exit 124\n")),
    "tests-continued-green.md": ("CUT_OFF", (
        "STATUS: CUT_OFF\nWAVE: final\nTESTS: npm test\n  suite a: 10 passed, 0 failed\n  suite b: 4 passed\n"
        "CUT_OFF: timeout: exit 124\n")),
    "not-ok.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: 06\nTESTS: node --test → not ok 14 - renders the proof\n"
        f"CUT_OFF: {REAPER_NOTICE}\n")),
    "no-notice.md": ("RED", "STATUS: CUT_OFF\nWAVE: 06\nTESTS: node --test → no result\n"),
    "unknown-notice.md": ("RED", (
        "STATUS: CUT_OFF\nWAVE: 06\nTESTS: node --test → no result\nCUT_OFF: the run looked stuck, so I stopped it\n")),
    "red.md": ("RED", "STATUS: RED\nWAVE: 06\nTESTS: node --test → tests 10, pass 8, fail 2\n"),
    "green.md": ("GREEN", "STATUS: GREEN\nWAVE: 06\nTESTS: node --test → tests 10, pass 10, fail 0\n"),
    "done.md": ("GREEN", "STATUS: DONE\nTICKET: #12\nTESTS: scoped — pytest a.py → 3 passed\n"),
}

with tempfile.TemporaryDirectory() as tmp:
    for name, (expected, text) in OUTCOME_RECORDS.items():
        record = Path(tmp) / name
        record.write_text(text)
        assert lines(ledger(tmp, "outcome", str(record))) == [expected], (name, ledger(tmp, "outcome", str(record)))
    missing = ledger(tmp, "outcome", str(Path(tmp) / "absent.md"))
    assert missing.returncode == 2 and missing.stdout == "" and missing.stderr.startswith("ledger.py: "), missing

with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "cut-off")
    head = commit(repo, "a", "Ticket: #1")
    suite_final(state, "GREEN", head)
    reaped = OUTCOME_RECORDS["review-1-fix.md"][1].replace("b2b41d29918a83e697ee7974fc65ad6da973e3c6", head)
    (state / "review-1-fix.md").write_text(reaped)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [f"skip: suite-final.md GREEN at {head[:7]}"]
    (state / "suite-final.md").unlink()
    verdict = lines(ledger(repo, "suite-gate", str(state), "HEAD"))
    assert verdict == ["run: no suite-final.md"], verdict
    suite_final(state, "CUT_OFF", head)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == ["run: suite-final.md reads STATUS: CUT_OFF"]

def declare(repo, text):
    (repo / "docs" / "agents").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "agents" / "run-spec.md").write_text(text)


def whole_suite(state, name, status, head, extra=""):
    (state / name).write_text(f"STATUS: {status}\nWAVE: final\nMERGED: none\nTESTS: 400 passed\nHEAD: {head}\n{extra}")


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "green-only")
    head = commit(repo, "a", "Ticket: #1")
    whole_suite(state, "suite-final.md", "DONE", head)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == ["run: suite-final.md reads STATUS: DONE"]
    whole_suite(state, "review-1-fix.md", "DONE", head)
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD"))[0].startswith("run: "), "a DONE fix block never covers"

with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "duration")
    head = commit(repo, "a", "Ticket: #1")
    whole_suite(state, "suite-final.md", "GREEN", head, "RUN: whole\nDURATION: 1860\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [f"skip: suite-final.md GREEN at {head[:7]} in 1860 s"]
    for written in ("1860 s", "`1860`", "1860s"):
        whole_suite(state, "suite-final.md", "GREEN", head, f"DURATION: {written}\n")
        assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [
            f"skip: suite-final.md GREEN at {head[:7]} in 1860 s"], written
    whole_suite(state, "suite-final.md", "GREEN", head, "DURATION: about half an hour\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [f"skip: suite-final.md GREEN at {head[:7]}"]

with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "test-each")
    head = commit(repo, "a", "Ticket: #1")
    skip = [f"skip: suite-final.md GREEN at {head[:7]}"]
    whole_suite(state, "suite-final.md", "GREEN", head, "RUN: each npx vitest run\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [
        "run: suite-final.md ran per file through npx vitest run, and no test-each: is declared"]
    declare(repo, "test: npm test\ntest-each:   npx vitest run  \n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == skip, "the declared test-each covers"
    whole_suite(state, "suite-final.md", "GREEN", head, "RUN: each npx jest\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [
        "run: suite-final.md ran per file through npx jest, not the declared test-each: npx vitest run"]
    whole_suite(state, "suite-final.md", "GREEN", head, "RUN: `each npx vitest run`\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == skip, "backticks copied from the template"
    whole_suite(state, "suite-final.md", "GREEN", head, "RUN: split\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == [
        "run: suite-final.md ran split, neither the declared test nor the declared test-each"]
    whole_suite(state, "review-1-fix.md", "GREEN", head, "RUN: split\n")
    assert lines(ledger(repo, "suite-gate", str(state), "HEAD"))[0].startswith("run: "), "a split fix block never covers"
    assert lines(ledger(repo, "suite-line", str(state), "HEAD")) == [
        f"full suite: GREEN — 400 passed (at {head[:7]}; ran split, neither the declared test nor the declared "
        "test-each, so it covers no head)"], "an improvised split never covers"
    for kind in ("RUN: whole\n", "", "RUN: `whole`\n", "RUN:\n", "RUN:   \n"):
        whole_suite(state, "suite-final.md", "GREEN", head, kind)
        assert lines(ledger(repo, "suite-gate", str(state), "HEAD")) == skip, kind

with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "time-limit")
    head = commit(repo, "a", "Ticket: #1")
    assert lines(ledger(repo, "time-limit", str(state))) == ["TIME_LIMIT: 3600"], "neither declared nor measured"
    declare(repo, "test-minutes: 31\n")
    assert lines(ledger(repo, "time-limit", str(state))) == ["TIME_LIMIT: 2790"], "1.5 x 31 min"
    whole_suite(state, "suite-final.md", "GREEN", head, "DURATION: 2400\n")
    assert lines(ledger(repo, "time-limit", str(state))) == ["TIME_LIMIT: 3600"], "1.5 x the measured 2400 s"
    whole_suite(state, "review-1-fix.md", "GREEN", "0" * 40, "DURATION: 600\n")
    assert lines(ledger(repo, "time-limit", str(state))) == ["TIME_LIMIT: 2790"], "the newest record, any head"
    whole_suite(state, "review-2-fix.md", "CUT_OFF", head, "DURATION: 9000\n")
    whole_suite(state, "review-3-fix.md", "GREEN", head, "RUN: split\nDURATION: 9000\n")
    assert lines(ledger(repo, "time-limit", str(state))) == ["TIME_LIMIT: 2790"], "only a covering kind of record"
    declare(repo, "test-minutes: soon\n")
    assert lines(ledger(repo, "time-limit", str(state))) == ["TIME_LIMIT: 900"], "invalid minutes count as none"


STATUS_FIELDS = {
    "wave-integrator.md": "STATUS: GREEN | RED | CUT_OFF",
    "review-fixer.md": "STATUS: GREEN | RED | CUT_OFF",
    "ticket-implementer.md": "STATUS: DONE | FAILED | CUT_OFF",
}
for agent, status_field in STATUS_FIELDS.items():
    agent_text = (KIT / "agents" / agent).read_text()
    assert status_field in agent_text, agent
    assert "CUT_OFF: <the kill notice, verbatim>" in agent_text, agent
    assert "**A kill notice is a Cut-off run.**" in agent_text, agent
    assert "never end without a status block" in agent_text, agent
    assert "`CUT_OFF_RETRY`" in agent_text and "10-minute foreground limit" in agent_text, agent
implementer_text = (KIT / "agents/ticket-implementer.md").read_text()
assert "write no FAILURE_OUT" in implementer_text
assert ("When a kill notice stops any test run (the Scoped tests, or a phase-2 slice's affected test file) and the "
        "output so far shows no failing test") in implementer_text
for agent in ("wave-integrator.md", "review-fixer.md"):
    assert "When a kill notice stops a test run and the output so far shows no failing test" in (KIT / "agents" / agent).read_text(), agent
for agent in ("wave-integrator.md", "review-fixer.md", "ticket-implementer.md"):
    assert "When that happens" not in (KIT / "agents" / agent).read_text(), agent
assert "A kill notice on a command that runs no tests (typecheck, lint, a probe)" not in implementer_text
assert "A probe the Bash tool's `Command timed out after …` stopped fails the same way." in implementer_text
assert "A probe that times out, by its own `timeout` or the Bash tool's" not in implementer_text
assert ("The reaper's notice on a command that runs no tests, and a typecheck or lint run that times out, are not "
        "Cut-off runs: go to phase 7, with the notice verbatim in the failure reason.") in implementer_text
verifier_text = (KIT / "agents/acceptance-verifier.md").read_text()
assert ("A suite or wrapper command (the declared `TEST`, a run through `TEST_EACH`, or a declared wrapper) that a kill "
        "notice stopped before it printed its result is UNVERIFIED") in verifier_text
assert "A criterion probe that times out, by its own `timeout` or the Bash tool's, is a FAIL: the probe hung." not in verifier_text
assert ("1. The reaper's or the Bash tool's notice stopped a test run (the Scoped tests, or a phase-2 slice's test "
        "file) before it printed a failing test, and the `CUT_OFF:` line holds that notice; a `timeout` on it is a hang, "
        "never CUT_OFF.") in implementer_text
assert '1. A kill notice stopped the Scoped tests before they printed a failing test, and the `CUT_OFF:` line holds that notice.' not in implementer_text
fixer_text = (KIT / "agents/review-fixer.md").read_text()
assert '4. CUT_OFF only when a kill notice stopped a test run you made (the full suite, or a run narrowed to test files) before it printed a failing test' not in fixer_text and '4. CUT_OFF only when a kill notice stopped the full suite before it printed a failing test' not in fixer_text
assert 'A declared Check command is what you run for that check, exactly as given, with one exception: a run narrowed to test files (phase 2) is the declared `TEST` with those files as its arguments, where its runner takes file arguments, else the declared `TEST` whole. For a key that is `none`, find the typecheck and test commands yourself.' in fixer_text and 'fix, run typecheck and the declared `TEST` narrowed to the test files whose imports name a file the fix changed (phase 1), then commit' in fixer_text
assert "A run that a kill notice or its own `timeout` stopped" not in verifier_text

skill_text = (KIT / "SKILL.md").read_text()
contract = skill_text.split("\n## 1. ")[0]
assert "**Cut-off runs.**" in contract and "LEDGER outcome" in contract
assert 'and whose `TESTS:` line, its indented continuation lines included, shows no failing count above 0 and no `not ok` line: `FAILED: 0`, `0 failed` and `0 not ok` are not failing, while a count-less `FAILED` is;' in skill_text
assert "no `fail N` or `error N` with N above 0" not in skill_text
TIMEOUT_FORMS = "a notice that starts `timeout:`, `terminated by timeout`, or exit 124; never a bare `timed out`"
assert TIMEOUT_FORMS in skill_text and "`timed out` or exit 124" not in skill_text
assert "cut off twice" in contract and "CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1" in contract
assert "`test-each:`" in contract and "CUT_OFF_RETRY" in contract
spawn_records = next(line for line in contract.splitlines() if line.startswith("- **Spawn records.**"))
assert ("delete its `running/` marker, except after a confirmed first Cut-off run, whose retry keeps the marker and "
        "`main-owner`") in spawn_records, spawn_records
first_cut = next(line for line in contract.splitlines() if line.startswith("  - The first Cut-off run of a label:"))
assert "run `touch $STATE/running/<label>`, which restarts its deadline" in first_cut, first_cut
assert "Only an agent that receives `TIME_LIMIT` (`wave-integrator`, `review-fixer`, `acceptance-verifier`) gets it doubled, never the implementer's 5c respawn: when the notice is a command `timeout`'s (it starts `timeout:`, says `terminated by timeout`, or names exit 124), pass the retry `TIME_LIMIT` at twice the value `LEDGER time-limit $STATE` prints" in first_cut, first_cut
step_three = skill_text.split("\n## 3. ")[1].split("\n## 4. ")[0]
assert "LEDGER outcome $STATE/wave-NN.md" in step_three and "LEDGER outcome $STATE/repair-NN.md" in step_three
assert "LEDGER outcome $STATE/suite-final.md" in step_three
step_five = skill_text.split("\n## 5. ")[1].split("\n## 6. ")[0]
assert "LEDGER outcome $STATE/status-<id>.md" in step_five and "LEDGER outcome $STATE/wave-<n>.md" in step_five
assert "does not consume an attempt" in step_five and "`cut off: <notice>`" in step_five
assert "**Missing or malformed status block**: counts as FAILED." in step_five
step_six = skill_text.split("\n## 6. ")[1].split("\n## 7. ")[0]
assert "LEDGER outcome $STATE/suite-final.md" in step_six and "LEDGER outcome $STATE/review-<r>-fix.md" in step_six
remaining = next(line for line in step_six.splitlines() if line.startswith("The **remaining findings**"))
assert "a RED status if that fixer returned one" not in remaining
assert "LEDGER outcome" in remaining and "never a cut-off" in remaining

run_gate = next(line for line in (KIT / "QUEUE.md").read_text().splitlines() if line.startswith("1. **Run gate.**"))
assert "does not read `STATUS: RED`" not in run_gate, run_gate
assert ("and `LEDGER suite-gate $STATE $(git rev-parse WORK)` on the final WORK prints `skip:`: a GREEN whole-suite "
        "record covers it.") in run_gate, run_gate
assert "`LEDGER outcome` of the newest `review-<N>-fix.md`" not in run_gate, run_gate
assert "whose halt reason was lost" not in run_gate and "the highest `<N>`" not in run_gate, run_gate
assert "does not print `RED`" not in run_gate and "already holds the merge through its halt reason" not in run_gate

with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "run-gate")
    red_fix = commit(repo, "a", "Ticket: #1")
    fix_file(state, "review-1-fix.md", "RED", red_fix, findings="- A1 needs-human — `x` — owner decides")
    final = commit(repo, "b")
    suite_final(state, "GREEN", final)
    (state / "review-2.md").write_text("## Acceptance\nCOUNT: 0 blocking, 0 unverified\n")
    assert lines(ledger(repo, "outcome", str(state / "review-1-fix.md"))) == ["RED"], "the newest fix record stays RED"
    assert lines(ledger(repo, "suite-gate", str(state), final)) == [f"skip: suite-final.md GREEN at {final[:7]}"], \
        "a GREEN Suite gate after a RED fixer and a clean round passes the run gate"

AVOIDED_PHRASES = [term.strip() for line in (KIT / "GLOSSARY.md").read_text().splitlines() if line.startswith("_Avoid_:")
                   for term in line[len("_Avoid_:"):].split(",") if " " in term.strip() and "(" not in term]
assert "deferred criterion" in AVOIDED_PHRASES and "affected tests" in AVOIDED_PHRASES, AVOIDED_PHRASES
for doc in [KIT / "SKILL.md", KIT / "README.md", KIT / "QUEUE.md", *sorted((KIT / "agents").glob("*.md")),
            *sorted((KIT / "axes").glob("*.md")), *sorted((KIT / "guides").glob("*.md"))]:
    for phrase in AVOIDED_PHRASES:
        assert not re.search(rf"\b{re.escape(phrase)}\b", doc.read_text(), re.I), (doc.name, phrase)

readme_text = (KIT / "README.md").read_text()
ledger_row = next(row for row in readme_text.splitlines() if row.startswith("| [`ledger.py`]"))
assert "`outcome <record>`" in ledger_row
assert 'and whose `TESTS:` line, its indented continuation lines included, shows no failing test;' in ledger_row, ledger_row
cut_off_row = next(row for row in readme_text.splitlines() if row.startswith("| Cut-off runs |"))
assert "Claude Code-only" in cut_off_row and "critically low on memory" in cut_off_row
assert TIMEOUT_FORMS in cut_off_row, cut_off_row

KILL_NOTICE = ("or the Bash tool's `Command timed out after …`, stopping any test run; or a `timeout` exiting 124 on a "
               "whole-suite command (the declared `TEST`, a run through `TEST_EACH`, or a declared wrapper) under the "
               "`TIME_LIMIT` floor.")
HANG = ("A `timeout` on any other command is that command's result, a hang, never a kill notice: a run narrowed to test "
        "files (the Scoped tests, a phase-2 slice test, a tier-B criterion test), a probe, a typecheck or a lint.")
OLD_KILL_PHRASES = ("a run narrowed to test files, or a declared wrapper", "a `timeout` exiting 124 on a test-suite command",
                    "A command that is not a test run, a probe included, that times out is not cut off",
                    "under the time limit you set on it", "or a command `timeout` exiting 124.")
cut_off_bullet = next(line for line in contract.splitlines() if line.startswith("- **Cut-off runs.**"))
kill_notice_places = {agent: (KIT / "agents" / agent).read_text() for agent in
                      ("wave-integrator.md", "review-fixer.md", "ticket-implementer.md", "acceptance-verifier.md")}
kill_notice_places.update({"SKILL.md Cut-off runs": cut_off_bullet, "README Cut-off runs": cut_off_row})
for place, text in kill_notice_places.items():
    assert KILL_NOTICE in text and HANG in text, place
    for old in OLD_KILL_PHRASES:
        assert old not in text, (place, old)
for agent in ("wave-integrator.md", "review-fixer.md"):
    agent_text = kill_notice_places[agent]
    assert "A run narrowed to test files that hangs is a failing run: handle it as a red run." in agent_text, agent
assert ("You run no whole-suite command, so a `timeout` on your test runs is never a kill notice. A probe, a criterion "
        "test or a slice test that hangs fails: return to phase 2 for it (phase 3, step 4), never phase 7. Scoped tests "
        "that hang are a failing run: handle them as red Scoped tests (phase 3, step 3).") in implementer_text
assert ("A criterion probe or criterion test that hangs is a FAIL: it hung. A probe the Bash tool's "
        "`Command timed out after …` stopped is a FAIL too. A criterion probe or criterion test that Claude Code's "
        "low-memory reaper stopped is UNVERIFIED, with the notice verbatim as its `needs:`: the host stopped it, not "
        "the code.") in verifier_text
assert ("8. A suite or wrapper command a kill notice stopped is UNVERIFIED, with the notice as its `needs:`, and so is "
        "a criterion probe or test the reaper stopped; a criterion probe or test that hung is FAIL.") in verifier_text
assert ("2. CUT_OFF only when a kill notice stopped the test run before it printed a failing test, with that notice on "
        "the `CUT_OFF:` line: in merge mode only the reaper's or the Bash tool's notice, since a `timeout` on the Scoped "
        "tests is a hang.") in kill_notice_places["wave-integrator.md"]
assert ("4. CUT_OFF only when a kill notice stopped a test run you made before it printed a failing test, with that "
        "notice on the `CUT_OFF:` line: a `timeout` counts only on the full suite, since one on a run narrowed to test "
        "files is a hang.") in fixer_text
assert 'and, for an agent that receives `TIME_LIMIT` (never the implementer), gets it doubled after a command `timeout`;' in cut_off_row, cut_off_row

check_commands = readme_text.split("\n#### Check commands\n")[1].split("\n### ")[0]
for key in ("test-each: ", "test-minutes: ", "wraps-test: "):
    assert key in check_commands, key
assert "CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP" in check_commands and "Cursor" in check_commands
assert "This deviates from spec #54, which names the newest covering record's `DURATION:`: `time-limit` reads the newest GREEN whole-suite record of a covering kind (`RUN: whole`, or `each` with the declared `test-each`), at any head, because at the Suite gate, where the floor first matters, no record covers WORK yet." in check_commands
assert "`time-limit`" in ledger_row and "`DURATION:`" in ledger_row and "`RUN:`" in ledger_row
state_reads_row = next(row for row in readme_text.splitlines() if row.startswith("| STATE reads |"))
assert "reads only STATE files and `git log`" not in state_reads_row and "docs/agents/run-spec.md" in state_reads_row
suite_row = next(row for row in readme_text.splitlines() if row.startswith("| Suite declarations |"))
assert "CLAUDECODE" in suite_row and "CURSOR_AGENT" in suite_row


def review(state, round_number, head_file=None, acceptance_head=None):
    acceptance = f"## Acceptance\nHEAD: {acceptance_head}\n" if acceptance_head else "## Acceptance\n"
    (state / f"review-{round_number}.md").write_text(acceptance + "COUNT: 0 blocking, 0 unverified\n")
    if head_file:
        (state / f"review-{round_number}-head").write_text(head_file + "\n")


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "capped")
    commit(repo, "a", "Ticket: #1")
    assert lines(ledger(repo, "capped", str(state), "HEAD")) == []

    reviewed = commit(repo, "b", "Ticket: #2")
    review(state, 1, head_file=reviewed)
    assert lines(ledger(repo, "capped", str(state), "HEAD")) == []

    commit(repo, "c", "Triage-Round: 1")
    commit(repo, "d1", "Ticket: #7")
    commit(repo, "d2", "Ticket: #7")
    first_fix = commit(repo, "e", "Review-Round: 3")
    commit(repo, "f", "Ticket: #8")
    second_fix = commit(repo, "g", "Integration-Wave: 9")
    assert lines(ledger(repo, "capped", str(state), "HEAD")) == [
        "capped: #7 — merged after review round 1; no code-reading review",
        "capped: #8 — merged after review round 1; no code-reading review",
        f"capped: 2 fix commits after review round 1 ({first_fix[:7]} {second_fix[:7]}); no code-reading review",
    ]

    review(state, 2, acceptance_head=second_fix[:7])
    assert lines(ledger(repo, "capped", str(state), "HEAD")) == []

    review(state, 3)
    assert lines(ledger(repo, "capped", str(state), "HEAD")) == [
        "capped: review round 3 recorded no reviewed head; unread commits unknown"]


def status(state, ticket, verdict, followups):
    (state / f"status-{ticket}.md").write_text(
        f"STATUS: {verdict}\nTICKET: #{ticket}\nFOLLOWUPS: {followups}\nSUMMARY: x\n")


def triage(state, number, sources, verdict=None, issues=()):
    (state / f"triage-{number}.in").write_text(
        "".join(f"{state / source}\n" for source in sources) + f"SOURCE: wave-{number}\n")
    if verdict:
        body = "".join(f"- #{9 + index} from {link} | wontfix | attached: no | blockers: none — dup\n"
                       for index, link in enumerate(issues))
        (state / f"triage-{number}.md").write_text(
            f"STATUS: {verdict}\nROUND: {number}\nISSUES:\n{body}ATTACHED: none\nSUMMARY: x\n")


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "untriaged")
    assert lines(ledger(repo, "untriaged", str(state))) == []

    status(state, "1", "DONE", "https://x/issues/41")
    triage(state, 1, ["status-1.md"], "GREEN", ["https://x/issues/41"])
    status(state, "2", "DONE", "https://x/issues/42, .scratch/follow-ups/issues/demo-2-b.md")
    triage(state, 2, ["status-2.md"], "RED")
    status(state, "3", "FAILED", "https://x/issues/43")
    status(state, "4", "DONE", "https://x/issues/44")
    status(state, "5", "DONE", "none")
    status(state, "6", "DONE", "https://x/issues/41")
    fix_file(state, "review-1-fix.md", "GREEN", None,
             "- S1 follow-up — https://x/issues/45\n- S2 fixed — abc1234")
    status(state, "7", "DONE", "https://x/issues/46")
    (state / "wave-01.md").write_text("STATUS: GREEN\nWAVE: 1\nMERGED: #1, #2 (fast-forward)\nMERGE_FAILED: none\n")
    (state / "wave-02.md").write_text("STATUS: GREEN\nWAVE: 2\nMERGED: #4 #6 #8 #9\nMERGE_FAILED: #9: conflict in a.ts\n")
    (state / "wave-03.md").write_text("STATUS: GREEN\nWAVE: 3\nMERGED: none\nMERGE_FAILED: #7: conflict in b.ts, #10 base moved\n")
    status(state, "9", "DONE", "https://x/issues/48")
    status(state, "10", "DONE", "https://x/issues/49")
    status(state, "11", "DONE", "https://x/issues/50")
    status(state, "8", "DONE", "https://x/issues/47")
    triage(state, 3, ["status-8.md"])

    assert lines(ledger(repo, "untriaged", str(state))) == [
        "untriaged: https://x/issues/42 (from status-2.md) — triager RED",
        "untriaged: .scratch/follow-ups/issues/demo-2-b.md (from status-2.md) — triager RED",
        "untriaged: https://x/issues/43 (from status-3.md) — ticket failed",
        "untriaged: https://x/issues/44 (from status-4.md) — halted",
        "untriaged: https://x/issues/46 (from status-7.md) — ticket not merged",
        "untriaged: https://x/issues/47 (from status-8.md) — triage cut off",
        "untriaged: https://x/issues/48 (from status-9.md) — halted",
        "untriaged: https://x/issues/49 (from status-10.md) — ticket not merged",
        "untriaged: https://x/issues/50 (from status-11.md) — ticket not merged",
        "untriaged: https://x/issues/45 (from review-1-fix.md) — halted",
    ]

    assert lines(ledger(repo, "triage-totals", str(state))) == ["triage rounds: 3, attached: 0"]
    (state / "triage-1.md").write_text("STATUS: GREEN\nROUND: 1\nISSUES:\n- none\nATTACHED: #9 #10\nSUMMARY: x\n")
    assert lines(ledger(repo, "triage-totals", str(state))) == ["triage rounds: 3, attached: 2"]

with tempfile.TemporaryDirectory() as tmp:
    result = ledger(tmp, "untriaged", str(Path(tmp) / "missing"))
    assert result.returncode == 2 and result.stdout == "" and result.stderr.startswith("ledger.py: "), result


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "owner")
    assert lines(ledger(repo, "owner-requests", str(state))) == []

    base = commit(repo, "a", "Ticket: #1")
    commit(repo, "b", "Review-Round: user-1")
    first = commit(repo, "c", "Review-Round: user-1")
    (state / "user-1-base").write_text(base + "\n")
    fix_file(state, "user-1-fix.md", "GREEN", first)
    second = commit(repo, "d", "Review-Round: user-2")
    (state / "user-2-base").write_text(first + "\n")
    fix_file(state, "user-2-fix.md", "RED", second)
    fix_file(state, "user-10-fix.md", "GREEN", None)
    (state / "user-11-base").write_text("not-a-sha\n")
    fix_file(state, "user-11-fix.md", "GREEN", "deadbee")
    fix_file(state, "review-1-fix.md", "GREEN", second)
    assert lines(ledger(repo, "owner-requests", str(state))) == [
        f"user-1: {base[:7]}..{first[:7]} (2 commits) — STATUS: GREEN",
        f"user-2: {first[:7]}..{second[:7]} (1 commit) — STATUS: RED",
        "user-10: commits unknown (no user-10-base, no HEAD: line) — STATUS: GREEN",
        "user-11: commits unknown (user-11-base not a commit, HEAD: line not a commit) — STATUS: GREEN",
    ]


BUDGET = 60_000
MARKER = "<!-- run-spec:acceptance-overflow -->"


def size(text):
    return len(text.encode("utf-8"))


def verdict(kind, index):
    return (f"- [{kind}] criterion {index}: the export keeps every row — "
            f"`python3 -I tool.py export --all --format csv {index}` → `{'row ' * 100}{index}` (A)")


def body(state, verdicts, extra=""):
    acceptance = "\n".join(["## Acceptance", "recipe: none — feature map entries: none", *verdicts,
                            "scope-creep:", "- none", "HEAD: abc1234", "COUNT: 1 blocking, 1 unverified"])
    text = (f"## Summary\nCloses #1\n\n## Evidence\nfull suite: GREEN — 12 passed\n{acceptance}\n"
            f"**Not verified**\n- none\n\n## Merge Danger\n**Door:** two-way\n{extra}")
    (state / "pr-body.md").write_text(text, encoding="utf-8")
    return text


def comments(state):
    return sorted(state.glob("pr-comment-*.md"), key=lambda p: int(p.stem.rpartition("-")[2]))


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "fit")
    work = commit(repo, "a", "Ticket: #1")

    (state / "pr-comment-1.md").write_text("stale")
    small = body(state, [verdict("PASS", 1), verdict("FAIL", 2)])
    assert lines(ledger(repo, "pr-fit", str(state), "HEAD")) == []
    assert (state / "pr-body-fitted.md").read_text(encoding="utf-8") == small
    assert comments(state) == []

    verdicts = []
    for index in range(1, 201):
        kind = "FAIL" if index % 50 == 0 else "UNVERIFIED" if index % 70 == 0 else "PASS"
        verdicts.append(verdict(kind, index))
    passes = [line for line in verdicts if line.startswith("- [PASS]")]
    big = body(state, verdicts)
    assert size(big) > 65_536

    printed = lines(ledger(repo, "pr-fit", str(state), "HEAD"))
    assert (state / "pr-body.md").read_text(encoding="utf-8") == big
    fitted = (state / "pr-body-fitted.md").read_text(encoding="utf-8")
    files = comments(state)
    assert files and printed == ["comments: " + " ".join(p.name for p in files)], printed
    assert size(fitted) <= BUDGET
    for line in big.splitlines():
        if not line.startswith("- [PASS]"):
            assert line in fitted.splitlines(), line
    kept = [line for line in fitted.splitlines() if line.startswith("- [PASS]")]
    moved = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert size(text) <= BUDGET
        head_lines = text.splitlines()
        assert head_lines[0] == MARKER and work in head_lines[1], head_lines[:2]
        moved += [line for line in head_lines if line.startswith("- [PASS]")]
    assert kept + moved == passes
    assert size(fitted) + size(moved[0]) + 1 > BUDGET, "moved more PASS lines than needed"
    assert f"{len(moved)} of {len(passes)} PASS lines" in fitted

    snapshot = [fitted] + [p.read_text(encoding="utf-8") for p in files]
    assert lines(ledger(repo, "pr-fit", str(state), "HEAD")) == printed
    assert [(state / "pr-body-fitted.md").read_text(encoding="utf-8")] + [
        p.read_text(encoding="utf-8") for p in comments(state)] == snapshot

    many = [verdict("PASS", index) for index in range(1, 501)] + [verdict("FAIL", 501)]
    body(state, many)
    printed = lines(ledger(repo, "pr-fit", str(state), "HEAD"))
    files = comments(state)
    assert len(files) >= 2 and printed == ["comments: " + " ".join(p.name for p in files)], printed
    moved = []
    for number, path in enumerate(files, 1):
        text = path.read_text(encoding="utf-8")
        assert size(text) <= BUDGET and f"part {number}," in text.splitlines()[1]
        moved += [line for line in text.splitlines() if line.startswith("- [PASS]")]
    fitted = (state / "pr-body-fitted.md").read_text(encoding="utf-8")
    kept = [line for line in fitted.splitlines() if line.startswith("- [PASS]")]
    assert kept + moved == many[:-1] and many[-1] in fitted.splitlines()

    unfenced = "## Acceptance\n" + "\n".join(verdict("PASS", index) for index in range(1, 3)) + \
        "\n## Later\n" + "\n".join(verdict("PASS", index) for index in range(3, 200)) + "\n"
    (state / "pr-body.md").write_text(unfenced, encoding="utf-8")
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and "every Acceptance PASS line" in result.stderr, result

    (state / "pr-body.md").write_text("## Summary\n" + "z" * 70_000 + "\n", encoding="utf-8")
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and "no Acceptance PASS line" in result.stderr, result

    body(state, [verdict("PASS", 1)], extra="x" * 70_000)
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and result.stdout == "" and result.stderr.startswith("ledger.py: "), result
    assert not (state / "pr-body-fitted.md").exists() and comments(state) == []

    body(state, ["- [PASS] huge " + "y" * 70_000])
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and result.stdout == "" and result.stderr.startswith("ledger.py: "), result
    assert not (state / "pr-body-fitted.md").exists() and comments(state) == []

    (state / "pr-body.md").unlink()
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and result.stdout == "", result

FLOOR_RULE = ("at least `TIME_LIMIT` seconds: 1.5 × the larger of the declared `TEST_MINUTES` and the measured "
              "`DURATION:` of the newest whole-suite record, or 3600 s when neither exists")
SUITE_KEYS_ROW = "| `TEST_EACH`, `TEST_MINUTES`, `WRAPS_TEST` |"
for agent in ("wave-integrator.md", "review-fixer.md", "acceptance-verifier.md"):
    agent_text = (KIT / "agents" / agent).read_text()
    assert "**Time-limit floor.**" in agent_text and FLOOR_RULE in agent_text, agent
    assert SUITE_KEYS_ROW in agent_text and "| `TIME_LIMIT` |" in agent_text, agent
assert SUITE_KEYS_ROW in (KIT / "agents/ticket-implementer.md").read_text()
for agent in ("wave-integrator.md", "review-fixer.md"):
    agent_text = (KIT / "agents" / agent).read_text()
    assert "**Per file only through `TEST_EACH`.**" in agent_text, agent
    assert "DURATION: <" in agent_text and "RUN: <" in agent_text, agent
    assert "the declared per-file runner" not in agent_text, agent
    assert ("For a run through `TEST_EACH`, the floor bounds the whole run, summed over its chunks, never one chunk, "
            "and `CUT_OFF_RETRY` keeps every chunk in the foreground.") in agent_text, agent
integrator_validation = (KIT / "agents/wave-integrator.md").read_text().split("<VALIDATION>")[1]
assert ("5. The final message is exactly the block above, with the `CUT_OFF:` line only with `STATUS: CUT_OFF`; "
        "merge mode omits the `RUN:` and `DURATION:` lines") in integrator_validation, integrator_validation
assert "the declared `TEST` exactly as given and unfiltered, or one file per chunk through `TEST_EACH`" in (
    KIT / "agents/wave-integrator.md").read_text()
step_one = skill_text.split("\n## 1. ")[1].split("\n## 2. ")[0]
assert "`TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST`" in step_one and "LEDGER time-limit $STATE" in step_one
assert "`LEDGER time-limit $STATE` prints `TIME_LIMIT: <seconds>`" in contract

SUITE_BUILD = re.search(r"`(g=\$\(LEDGER suite-gate [^`]*)`", step_six)
assert SUITE_BUILD, "step 6 item 1 builds the SUITE line with one shell command"


def suite_key(repo, state):
    command = (SUITE_BUILD.group(1).replace("LEDGER", f"{sys.executable} -I {LEDGER}")
               .replace("$STATE", str(state)).replace("WORK", "HEAD"))
    result = subprocess.run(["bash", "-c", command], capture_output=True, text=True, cwd=repo, env=CLEAN_ENV)
    return lines(result)


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "suite-key")
    declare(repo, "test: npm test\nwraps-test: npm run check => npm run typecheck && npm run wiki\n")
    head = commit(repo, "a", "Ticket: #1")
    assert suite_key(repo, state) == ["SUITE: none"], "no record covers WORK"
    whole_suite(state, "suite-final.md", "GREEN", head)
    assert suite_key(repo, state) == [f"SUITE: skip: suite-final.md GREEN at {head[:7]}"]
    whole_suite(state, "suite-final.md", "GREEN", head, "DURATION: 1860\n")
    assert suite_key(repo, state) == [f"SUITE: skip: suite-final.md GREEN at {head[:7]} in 1860 s"]
    commit(repo, "b", "Triage-Round: 1")
    assert suite_key(repo, state) == [f"SUITE: skip: suite-final.md GREEN at {head[:7]} in 1860 s"]
    commit(repo, "c", "Ticket: #2")
    assert suite_key(repo, state) == ["SUITE: none"], "a record older than WORK is never cited"
    (state / "suite-final.md").unlink()
    whole_suite(state, "review-1-fix.md", "GREEN", git(repo, "rev-parse", "HEAD"), "RUN: split\n")
    assert suite_key(repo, state) == ["SUITE: none"], "an improvised split is never cited"
    assert suite_key(repo, Path(tmp) / "missing") == ["SUITE: none"], "an unreadable STATE gives none"

item_two = step_six.split("\n2. **Spawn**")[1].split("\n3. **Record.**")[0]
verifier_spawn = next(line for line in item_two.splitlines() if line.startswith("   - `acceptance-verifier`:"))
assert "`SUITE`" in verifier_spawn, "step 6 item 2 passes SUITE"
step_seven = skill_text.split("\n## 7. ")[1]
closing = next(line for line in step_seven.splitlines() if line.startswith("**Closing acceptance.**"))
assert "`SUITE`" in closing and "LEDGER suite-gate" in closing, "the closing acceptance builds SUITE on the final WORK"



def table_keys(agent):
    table = (KIT / "agents" / agent).read_text().split("| Key | Meaning |")[1].split("\n\n")[0]
    return {key for row in table.splitlines()[2:] if row.strip().startswith("| ")
            for key in re.findall(r"`([A-Z][A-Z_]+)`", row.strip().split(" | ")[0])}


def spawn_keys(text):
    return set(re.findall(r"`([A-Z][A-Z_]+)(?:`|: )", text))


fixer_spawns = skill_text.split("Spawn `review-fixer` with ")
repair_spawns = skill_text.split("Spawn `wave-integrator` in repair mode, with ")
SPAWN_SITES = {
    "after the report": ("review-fixer.md", {"FINDING_IDS"},
                         fixer_spawns[1].split(". Write its status block to `$STATE/user-<k>-fix.md`")[0]),
    "step 3 red base": ("wave-integrator.md", set(),
                        repair_spawns[1].split(". Write its status block verbatim to `$STATE/repair-NN.md`")[0]),
    "step 5b": ("ticket-implementer.md", set(),
                step_five.split("Each prompt is only `KEY: value` lines:")[1].split("Then start the **watchdog**")[0]),
    "step 5d": ("wave-integrator.md", set(),
                step_five.split("spawn `wave-integrator` with:")[1].split("Write its status block verbatim")[0]),
    "step 6 Suite gate": ("wave-integrator.md", set(),
                          repair_spawns[2].split(". It runs the whole suite over WORK")[0]),
    "step 6 item 2": ("acceptance-verifier.md", set(), verifier_spawn),
    "step 6 item 5": ("review-fixer.md", set(),
                      fixer_spawns[2].split(", and write its status block verbatim to `$STATE/review-<r>-fix.md`")[0]),
}
for site, (agent, not_passed, text) in SPAWN_SITES.items():
    assert spawn_keys(text) == table_keys(agent) - not_passed, (site, spawn_keys(text) ^ (table_keys(agent) - not_passed))

verifier_text = (KIT / "agents/acceptance-verifier.md").read_text()
assert "| `SUITE` |" in verifier_text
for rule in ("**Cite the suite record, never a step you did not run.**",
             "never look for a suite record yourself",
             "cite the record for the tests step and run the declared remainder",
             "With the remainder `none`, run the whole wrapper under `TIME_LIMIT`",
             "With `SUITE: none`, run the command as declared, under `TIME_LIMIT`",
             "Never PASS a step you did not run",
             "you never compare `<sha>` with HEAD"):
    assert rule in verifier_text, rule

for rule in ("**Wait by notification.**",
             "A whole-suite or wrapper command whose `TIME_LIMIT` is over the Bash tool's 10-minute foreground limit "
             "runs with `run_in_background`",
             "is UNVERIFIED, with the notice verbatim as its `needs:`, never PASS or FAIL",
             "`` `<TEST>` → `SUITE: skip: <file> GREEN at <sha>` (A) ``",
             "the `SUITE: ` prefix written once",
             "`needs: no file holds the content for step 7 to place`",
             "names a file that does not exist on HEAD, the line is FAIL",
             "blocking is the FAIL lines plus the scope-creep lines, unverified is the UNVERIFIED lines, and deferred "
             "is the DEFERRED lines"):
    assert rule in verifier_text, rule
for gone in ("`SUITE: <the line, verbatim>`", "When no such file exists, the line is FAIL",
             "Never PASS a step you did not run, or a run that `timeout` or a kill notice stopped"):
    assert gone not in verifier_text, gone

suite_readme = readme_text.split("\n#### Check commands\n")[1].split("\n### ")[0]
assert "`SUITE: skip: <file> GREEN at <sha>`" in suite_readme and "`SUITE: none`" in suite_readme
verifier_row = next(row for row in readme_text.splitlines() if row.startswith("| [`agents/acceptance-verifier.md`]"))
assert "`SUITE`" in verifier_row
suite_row = next(row for row in readme_text.splitlines() if row.startswith("| Suite declarations |"))
assert "`SUITE`" in suite_row

ARTIFACTS_START = "<!-- run-spec:criterion-artifacts -->"
ARTIFACTS_END = "<!-- run-spec:criterion-artifacts-end -->"
TABLE_CRITERION = '"per-stretch p90 is no worse than whole-track; the table is in the PR"'
TABLE = "| cut | p90 ms |\n|---|---|\n| Charon | 41 |\n| pooled | 38 |\n"


def artifacts(*entries):
    return "\n".join(["## Criterion artifacts", ARTIFACTS_START,
                      *[f"### {path}\n{content}" for path, content in entries], ARTIFACTS_END])


def deferred_body(state, verdicts, section, not_verified=("- none",)):
    acceptance = "\n".join(["## Acceptance", "recipe: none — feature map entries: none", *verdicts,
                            "scope-creep:", "- none", "HEAD: abc1234", "COUNT: 0 blocking, 0 unverified, 1 deferred"])
    text = (f"## Summary\nCloses #1\n\n## Evidence\nfull suite: GREEN — 12 passed\n{acceptance}\n"
            f"**Not verified**\n" + "\n".join(not_verified) + f"\n\n{section}\n\n## Merge Danger\n**Door:** two-way\n")
    (state / "pr-body.md").write_text(text, encoding="utf-8")
    return text


with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "artifacts")
    (repo / "docs").mkdir()
    (repo / "docs/alignment-table.md").write_text(TABLE)
    git(repo, "add", "docs/alignment-table.md")
    git(repo, "commit", "-q", "-m", "table")

    passes = [verdict("PASS", index) for index in range(1, 201)]
    tricky = "## Acceptance\n- [PASS] a line inside an artifact\nCOUNT: 9 blocking, 9 unverified"
    section = artifacts(("docs/alignment-table.md", TABLE.rstrip("\n")), ("notes.txt", tricky))
    big = deferred_body(state, passes, section)
    assert size(big) > BUDGET
    printed = lines(ledger(repo, "pr-fit", str(state), "HEAD"))
    fitted = (state / "pr-body-fitted.md").read_text(encoding="utf-8")
    assert printed and size(fitted) <= BUDGET, printed
    assert section in fitted, "the Criterion artifacts section left the body"
    moved = [line for path in comments(state) for line in path.read_text(encoding="utf-8").splitlines()
             if line.startswith("- [")]
    assert moved and set(moved) <= set(passes), moved
    assert "- [PASS] a line inside an artifact" not in moved

    huge = artifacts(("docs/alignment-table.md", "z" * (BUDGET + 10)))
    deferred_body(state, passes[:2], huge)
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and result.stdout == "", result
    assert "Criterion artifacts section alone is over 60000 bytes" in result.stderr, result.stderr
    assert not (state / "pr-body-fitted.md").exists()

    stale = state / "stale-body.md"
    stale.write_text("## Summary\nNot started: #91, #102.\n")
    deferred_line = f"- [DEFERRED] {TABLE_CRITERION} — deferred-to-step-7: docs/alignment-table.md"
    deferred_body(state, [verdict("PASS", 1), deferred_line], artifacts(("docs/alignment-table.md", TABLE.rstrip("\n"))))
    assert lines(ledger(repo, "pr-fit", str(state), "HEAD")) == []
    assert lines(ledger(repo, "pr-deferred", str(state), "HEAD")) == ["pass: docs/alignment-table.md"]
    rewritten = (state / "pr-body.md").read_text(encoding="utf-8")
    assert "[DEFERRED]" not in rewritten and "deferred-to-step-7" not in rewritten, rewritten
    assert (f"- [PASS] {TABLE_CRITERION} — the content of `docs/alignment-table.md` is in this body's "
            "Criterion artifacts section (step 7)") in rewritten.splitlines(), rewritten
    assert "**Not verified**\n- none\n" in rewritten
    assert "COUNT: 0 blocking, 0 unverified, 0 deferred" in rewritten.splitlines(), rewritten
    assert lines(ledger(repo, "pr-deferred", str(state), "HEAD")) == []

    state_file = state / "verify-final-1" / "windows-result.txt"
    state_file.parent.mkdir()
    state_file.write_text("rspack on Windows: 3 runs, all green\n")
    report_link = "[#91 report](https://github.com/o/r/issues/91#issuecomment-1)"
    deferred_body(state, [deferred_line, f'- [DEFERRED] "the Windows result is in the PR" — deferred-to-step-7: {state_file}',
                          '- [DEFERRED] "the list is in the PR" — deferred-to-step-7: docs/missing.md'],
                  artifacts(("docs/alignment-table.md", report_link), (str(state_file), state_file.read_text())),
                  not_verified=("- none",))
    assert lines(ledger(repo, "pr-fit", str(state), "HEAD")) == []
    assert lines(ledger(repo, "pr-deferred", str(state), "HEAD")) == [
        "not verified: docs/alignment-table.md: its content is not in the PR body's Criterion artifacts section",
        f"pass: {state_file}",
        "not verified: docs/missing.md: no such file at WORK"]
    rewritten = (state / "pr-body.md").read_text(encoding="utf-8")
    assert "[DEFERRED]" not in rewritten, rewritten
    not_verified = rewritten.split("**Not verified**\n")[1].split("\n\n")[0].splitlines()
    assert not_verified == [
        f"- {TABLE_CRITERION} — PR-content criterion: docs/alignment-table.md: its content is not in the PR body's "
        "Criterion artifacts section",
        '- "the list is in the PR" — PR-content criterion: docs/missing.md: no such file at WORK'], not_verified
    assert "COUNT: 0 blocking, 2 unverified, 0 deferred" in rewritten.splitlines(), rewritten

    deferred_body(state, [f"- [DEFERRED] {TABLE_CRITERION} — deferred-to-step-7: `docs/alignment-table.md`",
                          '- [DEFERRED] "the list is in the PR" — deferred-to-step-7: docs/list.md (A)',
                          '- [DEFERRED] "the PR says why" — no path given'],
                  artifacts(("docs/alignment-table.md", TABLE.rstrip("\n"))))
    body_text = (state / "pr-body.md").read_text(encoding="utf-8")
    (state / "pr-body.md").write_text(body_text.replace("**Not verified**\n- none\n", ""), encoding="utf-8")
    assert lines(ledger(repo, "pr-fit", str(state), "HEAD")) == []
    assert lines(ledger(repo, "pr-deferred", str(state), "HEAD")) == [
        "pass: docs/alignment-table.md",
        "not verified: docs/list.md (A): no such file at WORK",
        "not verified: -: the DEFERRED line names no file"]
    rewritten = (state / "pr-body.md").read_text(encoding="utf-8")
    assert "- [DEFERRED]" not in rewritten, rewritten
    after_count = rewritten.split("COUNT: 0 blocking, 2 unverified, 0 deferred\n")[1].splitlines()
    assert after_count[:3] == [
        "**Not verified**",
        '- "the list is in the PR" — PR-content criterion: docs/list.md (A): no such file at WORK',
        '- "the PR says why" — PR-content criterion: -: the DEFERRED line names no file'], after_count

    crowded = artifacts(("docs/alignment-table.md", "t" * 40_000))
    deferred_body(state, [verdict("PASS", 1), deferred_line], crowded + "\n## Later\n" + "w" * 30_000)
    result = ledger(repo, "pr-fit", str(state), "HEAD")
    assert result.returncode == 2 and "Criterion artifacts section" in result.stderr, result.stderr

    deferred_body(state, [deferred_line], artifacts(("docs/alignment-table.md", TABLE.rstrip("\n"))))
    assert not (state / "pr-body-fitted.md").exists()
    result = ledger(repo, "pr-deferred", str(state), "HEAD")
    assert result.returncode == 2 and result.stdout == "" and "pr-body-fitted.md" in result.stderr, result

with tempfile.TemporaryDirectory() as tmp:
    repo, state = fresh(tmp, "last-deferred")
    commit(repo, "a", "Ticket: #1")
    absent = state / "verify-final-1" / "absent.txt"
    (state / "pr-body.md").write_text(
        "## Acceptance\n- [PASS] one\n"
        f"- [DEFERRED] two — deferred-to-step-7: {absent}\n## Next\nkept\n", encoding="utf-8")
    assert lines(ledger(repo, "pr-fit", str(state), "HEAD")) == []
    assert lines(ledger(repo, "pr-deferred", str(state), "HEAD")) == [f"not verified: {absent}: no such file under $STATE"]
    assert (state / "pr-body.md").read_text(encoding="utf-8").splitlines() == [
        "## Acceptance", "- [PASS] one", "**Not verified**",
        f"- two — PR-content criterion: {absent}: no such file under $STATE", "## Next", "kept"]

skill_text = (KIT / "SKILL.md").read_text()
step_seven = skill_text.split("\n## 7. ")[1]
for rule in ("`## Criterion artifacts`", "<!-- run-spec:criterion-artifacts -->",
             "LEDGER pr-deferred $STATE $(git rev-parse WORK)", "pr-body-fitted.md",
             "A link to a ticket report never counts as content in the pull request",
             "No DEFERRED line reaches the published body",
             "It rewrites the Acceptance `COUNT:` line to `0 deferred`"):
    assert rule in step_seven, rule
assert step_seven.index("LEDGER pr-deferred $STATE") > step_seven.index("LEDGER pr-fit $STATE")

print("ok")
