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
    after_count = rewritten.split("COUNT: 0 blocking, 0 unverified, 1 deferred\n")[1].splitlines()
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

skill_text = (KIT / "SKILL.md").read_text()
step_seven = skill_text.split("\n## 7. ")[1]
for rule in ("`## Criterion artifacts`", "<!-- run-spec:criterion-artifacts -->",
             "LEDGER pr-deferred $STATE $(git rev-parse WORK)", "pr-body-fitted.md",
             "A link to a ticket report never counts as content in the pull request",
             "No DEFERRED line reaches the published body"):
    assert rule in step_seven, rule
assert step_seven.index("LEDGER pr-deferred $STATE") > step_seven.index("LEDGER pr-fit $STATE")

print("ok")
