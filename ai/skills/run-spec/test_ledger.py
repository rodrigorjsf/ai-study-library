import os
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

print("ok")
