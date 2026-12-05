#!/usr/bin/env python3
import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import readiness

FIX_FILE = re.compile(r"(review|user)-(\d+)-fix\.md")
REVIEW_REPORT = re.compile(r"review-(\d+)\.md")
STATUS_FILE = re.compile(r"status-(.+)\.md")
TRIAGE_INPUT = re.compile(r"triage-(\d+)\.in")
FOLLOW_UP_LINE = re.compile(r"- \S+ follow-up — (.+)")
TRIAGED_LINE = re.compile(r"- \S+ from (\S+) \|")
TICKET_ID = re.compile(r"#?([A-Za-z0-9][\w.-]*)")


class Unreadable(Exception):
    pass


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise Unreadable(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def commit_of(rev):
    try:
        return git("rev-parse", "-q", "--verify", f"{rev}^{{commit}}").strip()
    except Unreadable:
        return None


CONTINUED_KEYS = ("TESTS",)


def fields(path):
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f"{path}: {error}") from error
    values = {}
    continued = None
    for line in text.splitlines():
        if continued and line[:1].isspace() and line.strip():
            values[continued] += "\n" + line.strip()
            continue
        continued = None
        key, separator, value = line.partition(":")
        if separator and key.isupper() and key not in values:
            values[key] = value.strip()
            continued = key if key in CONTINUED_KEYS else None
    return values, text.splitlines()


def state_dir(path):
    state = Path(path)
    if not state.is_dir():
        raise Unreadable(f"{state}: not a directory")
    return state


def commits_between(older, newer):
    out = git("log", "--no-merges", "--reverse",
              "--format=%H%x1f%(trailers:key=Ticket,valueonly,separator=%x2C)%x1f%(trailers:only,unfold)%x1e",
              f"{older}..{newer}")
    commits = []
    for record in out.split("\x1e"):
        if not record.strip():
            continue
        sha, tickets, trailers = record.strip("\n").split("\x1f")
        keys = {line.partition(":")[0] for line in trailers.splitlines() if line.strip()}
        commits.append((sha, tickets.strip(), keys))
    return commits


def is_ancestor(older, newer):
    return subprocess.run(["git", "merge-base", "--is-ancestor", older, newer], capture_output=True).returncode == 0


def covers(head, work):
    if head == work:
        return True
    if not is_ancestor(head, work):
        return False
    return all(keys == {"Triage-Round"} for _, _, keys in commits_between(head, work))


def suite_records(state):
    fixes = []
    for path in state.iterdir():
        match = FIX_FILE.fullmatch(path.name)
        if match:
            fixes.append((match.group(1) == "user", int(match.group(2)), path))
    ordered = [path for _, _, path in sorted(fixes, reverse=True)]
    final = state / "suite-final.md"
    return ordered + ([final] if final.exists() else [])


CUT_OFF_SIGNATURES = [
    re.compile(r"critically low on memory"),
    re.compile(r"Command timed out after"),
    re.compile(r"^timeout:|\bterminated by timeout\b|\bexit(?: code| status)?[ :=]*124\b", re.I),
]
FAIL_COUNT = re.compile(r"\bfail(?:s|ed|ures?|ing)?\b[ :=]*(\d+)|(\d+)[ ]+fail(?:ed|ures?|ing)\b(?![ :=]*\d)", re.I)
NOT_OK = re.compile(r"(?:(\d+)[ ]+)?\bnot ok\b", re.I)
ERROR_COUNT = re.compile(r"\berrors?\b[ :=]*(\d+)|(\d+)[ ]+errors?\b", re.I)
FAILED_TOKEN = re.compile(r"(?<![0-9] )\bFAILED\b(?![ :=]*[0-9])")


def failing(tests):
    counts = [int(a or b) for pattern in (FAIL_COUNT, ERROR_COUNT) for a, b in pattern.findall(tests)]
    not_ok = [count for count in NOT_OK.findall(tests)]
    return any(counts) or any(count == "" or int(count) > 0 for count in not_ok) or bool(FAILED_TOKEN.search(tests))


def outcome_of(values):
    status = values.get("STATUS")
    if status in ("GREEN", "DONE"):
        return "GREEN"
    notice = values.get("CUT_OFF", "")
    if (status == "CUT_OFF" and any(signature.search(notice) for signature in CUT_OFF_SIGNATURES)
            and not failing(values.get("TESTS", ""))):
        return "CUT_OFF"
    return "RED"


def outcome(record):
    values, _ = fields(Path(record))
    return [outcome_of(values)]


UNKNOWN_DURATION_FLOOR = 3600


def suite_declarations():
    try:
        top = git("rev-parse", "--show-toplevel").strip()
    except Unreadable:
        top = "."
    return readiness.suite_declarations(Path(top))


def run_kind_refusal(values, declared_each):
    run = values.get("RUN", "").strip("`").strip()
    if run in ("", "whole"):
        return None
    kind, _, command = run.partition(" ")
    if kind == "each" and command.strip():
        if not declared_each:
            return f"ran per file through {command.strip()}, and no test-each: is declared"
        if command.strip() != declared_each:
            return f"ran per file through {command.strip()}, not the declared test-each: {declared_each}"
        return None
    return f"ran {run}, neither the declared test nor the declared test-each"


def whole_suite_greens(state, declared_each):
    for path in suite_records(state):
        values, _ = fields(path)
        if values.get("STATUS") == "GREEN" and outcome_of(values) == "GREEN" \
                and run_kind_refusal(values, declared_each) is None:
            yield path, values


def covering_record(state, work):
    for path, values in whole_suite_greens(state, suite_declarations()["test-each"]):
        head = commit_of(values.get("HEAD", "")) if values.get("HEAD") else None
        if head and covers(head, work):
            return path, values, head
    return None


def duration(values):
    match = re.fullmatch(r"`?(\d+)`?\s*s?", values.get("DURATION", ""))
    return int(match.group(1)) if match else None


def suite_gate(state, work):
    covering = covering_record(state, work)
    if covering:
        path, values, head = covering
        took = duration(values)
        return [f"skip: {path.name} GREEN at {head[:7]}" + (f" in {took} s" if took is not None else "")]
    final = state / "suite-final.md"
    if not final.exists():
        return ["run: no suite-final.md"]
    values, _ = fields(final)
    if values.get("STATUS") != "GREEN":
        return [f"run: suite-final.md reads STATUS: {values.get('STATUS', 'none')}"]
    refusal = run_kind_refusal(values, suite_declarations()["test-each"])
    if refusal:
        return [f"run: suite-final.md {refusal}"]
    if not values.get("HEAD"):
        return ["run: suite-final.md has no HEAD: line"]
    return [f"run: suite-final.md GREEN at {values['HEAD'][:7]}, WORK is {work[:7]}"]


def time_limit(state):
    suite = suite_declarations()
    declared = float(suite["test-minutes"]) * 60 if suite["test-minutes-valid"] else None
    measured = next((duration(values) for _, values in whole_suite_greens(state, suite["test-each"])
                     if duration(values) is not None), None)
    known = [seconds for seconds in (declared, measured) if seconds is not None]
    return [f"TIME_LIMIT: {math.ceil(1.5 * max(known)) if known else UNKNOWN_DURATION_FLOOR}"]


def suite_line(state, work):
    covering = covering_record(state, work)
    if covering:
        path, values, head = covering
        return [f"full suite: GREEN — {values.get('TESTS', '')} (at {head[:7]}, {path.name})"]
    final = state / "suite-final.md"
    if not final.exists():
        return ["full suite: not run (halted)"]
    values, _ = fields(final)
    status = values.get("STATUS", "none")
    at = values.get("HEAD", "no HEAD")[:7]
    refusal = run_kind_refusal(values, suite_declarations()["test-each"]) if status == "GREEN" else None
    if refusal:
        return [f"full suite: GREEN — {values.get('TESTS', '')} (at {at}; {refusal}, so it covers no head)"]
    if status == "GREEN":
        return [f"full suite: GREEN — {values.get('TESTS', '')} (at {at}; WORK is {work[:7]}, not run at WORK)"]
    return [f"full suite: {status} — {values.get('TESTS', '')} (at {at})"]


def reviewed_head(state, round_number):
    head_file = state / f"review-{round_number}-head"
    if head_file.exists():
        return commit_of(head_file.read_text().strip())
    _, report = fields(state / f"review-{round_number}.md")
    for line in report:
        if line.startswith("HEAD:"):
            return commit_of(line.partition(":")[2].strip())
    return None


def capped(state, work):
    rounds = [int(m.group(1)) for m in (REVIEW_REPORT.fullmatch(p.name) for p in state.iterdir()) if m]
    if not rounds:
        return []
    last = max(rounds)
    head = reviewed_head(state, last)
    if not head:
        return [f"capped: review round {last} recorded no reviewed head; unread commits unknown"]
    tickets, fixes = [], []
    for sha, ticket, keys in commits_between(head, work):
        if ticket:
            if ticket not in tickets:
                tickets.append(ticket)
        elif keys != {"Triage-Round"}:
            fixes.append(sha[:7])
    out = [f"capped: {ticket} — merged after review round {last}; no code-reading review" for ticket in tickets]
    if fixes:
        out.append(f"capped: {len(fixes)} fix commits after review round {last} ({' '.join(fixes)});"
                   " no code-reading review")
    return out


def followup_links(path):
    values, text = fields(path)
    if STATUS_FILE.fullmatch(path.name):
        raw = values.get("FOLLOWUPS", "none")
        return [] if raw == "none" else [link for link in re.split(r"[\s,]+", raw) if link]
    links = []
    for line in text:
        match = FOLLOW_UP_LINE.fullmatch(line.strip())
        if match:
            links.append(match.group(1).split()[0])
    return links


def merged_ids(state):
    ids = set()
    for path in sorted(state.glob("wave-*.md")):
        raw = fields(path)[0].get("MERGED", "none")
        if raw != "none":
            for part in re.sub(r"\([^)]*\)", " ", raw).replace(",", " ").split():
                match = TICKET_ID.match(part)
                if match:
                    ids.add(match.group(1))
    return ids


def triage_records(state):
    named, triaged = {}, set()
    for path in state.iterdir():
        match = TRIAGE_INPUT.fullmatch(path.name)
        if not match:
            continue
        result = state / f"triage-{match.group(1)}.md"
        verdict = fields(result)[0].get("STATUS") if result.exists() else None
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("SOURCE:"):
                named[Path(line.strip()).name] = verdict
        if verdict == "GREEN":
            for line in fields(result)[1]:
                hit = TRIAGED_LINE.match(line.strip())
                if hit:
                    triaged.add(hit.group(1))
    return named, triaged


def source_key(path):
    match = STATUS_FILE.fullmatch(path.name)
    if match:
        ticket = match.group(1)
        return (0, int(ticket) if ticket.isdigit() else 0, ticket)
    fix = FIX_FILE.fullmatch(path.name)
    return (1 if fix.group(1) == "review" else 2, int(fix.group(2)), path.name)


def untriaged(state):
    named, triaged = triage_records(state)
    merged = merged_ids(state)
    sources = [p for p in state.iterdir() if STATUS_FILE.fullmatch(p.name) or FIX_FILE.fullmatch(p.name)]
    out, seen = [], set(triaged)
    for path in sorted(sources, key=source_key):
        links = [link for link in followup_links(path) if link not in seen]
        if not links:
            continue
        values, _ = fields(path)
        ticket = STATUS_FILE.fullmatch(path.name)
        if path.name in named:
            verdict = named[path.name]
            if verdict == "GREEN":
                continue
            reason = "triager RED" if verdict else "triage cut off"
        elif ticket and values.get("STATUS") == "FAILED":
            reason = "ticket failed"
        elif ticket and ticket.group(1) not in merged:
            reason = "ticket not merged"
        else:
            reason = "halted"
        for link in links:
            seen.add(link)
            out.append(f"untriaged: {link} (from {path.name}) — {reason}")
    return out


def triage_totals(state):
    rounds = [p for p in state.iterdir() if TRIAGE_INPUT.fullmatch(p.name)]
    attached = 0
    for path in state.glob("triage-*.md"):
        raw = fields(path)[0].get("ATTACHED", "none")
        if raw != "none":
            attached += len(raw.replace(",", " ").split())
    return [f"triage rounds: {len(rounds)}, attached: {attached}"]


def owner_requests(state):
    rounds = []
    for path in state.iterdir():
        match = FIX_FILE.fullmatch(path.name)
        if match and match.group(1) == "user":
            rounds.append((int(match.group(2)), path))
    out = []
    for k, path in sorted(rounds):
        values, _ = fields(path)
        base_file = state / f"user-{k}-base"
        base = commit_of(read(base_file).strip()) if base_file.exists() else None
        head = commit_of(values["HEAD"]) if values.get("HEAD") else None
        status = values.get("STATUS", "none")
        if base and head:
            count = len(commits_between(base, head))
            commits = f"{base[:7]}..{head[:7]} ({count} commit{'' if count == 1 else 's'})"
        else:
            missing = []
            if not base:
                missing.append(f"user-{k}-base not a commit" if base_file.exists() else f"no user-{k}-base")
            if not head:
                missing.append("HEAD: line not a commit" if values.get("HEAD") else "no HEAD: line")
            commits = f"commits unknown ({', '.join(missing)})"
        out.append(f"user-{k}: {commits} — STATUS: {status}")
    return out


BODY_BUDGET = 60_000
OVERFLOW_MARKER = "<!-- run-spec:acceptance-overflow -->"
OVERFLOW_FILE = re.compile(r"pr-comment-\d+\.md")
ACCEPTANCE_HEADING = re.compile(r"#{2,} Acceptance")
ARTIFACTS_START = "<!-- run-spec:criterion-artifacts -->"
ARTIFACTS_END = "<!-- run-spec:criterion-artifacts-end -->"
DEFERRED_PREFIX = "- [DEFERRED] "
DEFERRED_LINE = re.compile(r"- \[DEFERRED\] (?P<criterion>.+?) — deferred-to-step-7: (?P<path>.+)")
NOT_VERIFIED = "**Not verified**"
ACCEPTANCE_COUNT = re.compile(r"COUNT: (?P<blocking>\d+) blocking, (?P<unverified>\d+) unverified, \d+ deferred")


def size(text):
    return len(text.encode("utf-8"))


def artifacts_range(lines):
    start = next((i for i, line in enumerate(lines) if line.strip() == ARTIFACTS_START), None)
    if start is None:
        return range(0)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].strip() == ARTIFACTS_END), len(lines) - 1)
    return range(start - 1 if start and lines[start - 1].startswith("#") else start, end + 1)


def acceptance_range(lines):
    inside = artifacts_range(lines)
    start = next((i for i, line in enumerate(lines)
                  if i not in inside and ACCEPTANCE_HEADING.fullmatch(line.strip())), None)
    if start is None:
        return range(0)
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith("COUNT:") or lines[i].startswith("#")), len(lines))
    return range(start + 1, end)


def acceptance_passes(lines):
    return [i for i in acceptance_range(lines) if lines[i].startswith("- [PASS]")]


def pack(moved, work):
    parts, current, used = [], [], 0
    for line in moved:
        line_size = size(line) + 1
        if current and used + line_size > BODY_BUDGET:
            parts.append(current)
            current = []
        if not current:
            used = size(overflow_text(len(parts) + 1, work, []))
        current.append(line)
        used += line_size
        if used > BODY_BUDGET:
            raise Unreadable(f"pr-body.md: one PASS line alone is over {BODY_BUDGET} bytes")
    return parts + ([current] if current else [])


def overflow_text(part, work, lines):
    return "\n".join([OVERFLOW_MARKER, f"Acceptance PASS lines, part {part}, verified at HEAD {work}", "",
                      *lines]) + "\n"


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f"{path}: {error}") from error


def write(path, text):
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        raise Unreadable(f"{path}: {error}") from error


def overflow_note(count, total, comments, work):
    return (f"- {count} of {total} PASS lines are in {comments} PR comment{'' if comments == 1 else 's'}"
            f" for HEAD {work[:7]}.")


def pr_fit(state, work):
    fitted_path = state / "pr-body-fitted.md"
    try:
        for path in state.iterdir():
            if OVERFLOW_FILE.fullmatch(path.name):
                path.unlink()
        fitted_path.unlink(missing_ok=True)
    except OSError as error:
        raise Unreadable(f"{state}: {error}") from error
    source = state / "pr-body.md"
    text = read(source)
    if size(text) <= BODY_BUDGET:
        write(fitted_path, text)
        return []
    lines = text.split("\n")
    section = size("\n".join(lines[i] for i in artifacts_range(lines)))
    if section > BODY_BUDGET:
        raise Unreadable(f"{source}: the Criterion artifacts section alone is over {BODY_BUDGET} bytes")
    crowded = f", and its Criterion artifacts section takes {section} bytes" if section else ""
    passes = acceptance_passes(lines)
    if not passes:
        raise Unreadable(f"{source}: over {BODY_BUDGET} bytes and no Acceptance PASS line to move out{crowded}")
    remaining = size(text)
    for count in range(1, len(passes) + 1):
        remaining -= size(lines[passes[-count]]) + 1
        shortest_note = overflow_note(count, len(passes), 1, work)
        if remaining + size(shortest_note) + 1 > BODY_BUDGET:
            continue
        moved_at = passes[-count:]
        parts = pack([lines[i] for i in moved_at], work)
        note = overflow_note(count, len(passes), len(parts), work)
        moved = set(moved_at)
        kept = [line for i, line in enumerate(lines) if i not in moved]
        kept.insert(moved_at[0], note)
        fitted = "\n".join(kept)
        if size(fitted) <= BODY_BUDGET:
            break
    else:
        raise Unreadable(f"{source}: over {BODY_BUDGET} bytes with every Acceptance PASS line moved out{crowded}")
    names = [f"pr-comment-{number}.md" for number in range(1, len(parts) + 1)]
    for number, (name, part) in enumerate(zip(names, parts), 1):
        write(state / name, overflow_text(number, work, part))
    write(fitted_path, fitted)
    return ["comments: " + " ".join(names)]


def normalized(text):
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n")).strip()


def artifact_text(path, state, work):
    if Path(path).is_absolute():
        if not Path(path).resolve().is_relative_to(state.resolve()):
            return None, "not a path in WORK or under $STATE"
        try:
            return Path(path).read_text(encoding="utf-8"), None
        except (OSError, UnicodeDecodeError):
            return None, "no such file under $STATE"
    shown = subprocess.run(["git", "show", f"{work}:{path}"], capture_output=True, text=True, errors="replace")
    if shown.returncode != 0:
        return None, "no such file at WORK"
    return shown.stdout, None


def pr_deferred(state, work):
    source = state / "pr-body.md"
    lines = read(source).split("\n")
    deferred = [i for i in acceptance_range(lines) if lines[i].startswith(DEFERRED_PREFIX)]
    if not deferred:
        return []
    fitted = read(state / "pr-body-fitted.md").split("\n")
    published = normalized("\n".join(fitted[i] for i in artifacts_range(fitted)))
    out, missed, dropped = [], [], set()
    for i in deferred:
        match = DEFERRED_LINE.fullmatch(lines[i].rstrip())
        if match:
            criterion, path = match["criterion"], match["path"].strip().strip("`").strip()
            content, reason = artifact_text(path, state, work)
        else:
            criterion, path = lines[i][len(DEFERRED_PREFIX):].split(" — ", 1)[0].strip(), "-"
            content, reason = None, "the DEFERRED line names no file"
        if reason is None and (not normalized(content) or normalized(content) not in published):
            reason = "its content is not in the PR body's Criterion artifacts section"
        if reason is None:
            lines[i] = (f"- [PASS] {criterion} — the content of `{path}` is in this body's "
                        "Criterion artifacts section (step 7)")
            out.append(f"pass: {path}")
        else:
            dropped.add(i)
            missed.append(f"- {criterion} — PR-content criterion: {path}: {reason}")
            out.append(f"not verified: {path}: {reason}")
    end = acceptance_range(lines).stop
    has_count = end < len(lines) and lines[end].startswith("COUNT:")
    if has_count:
        lines[end] = published_count(lines[end], len(missed))
    inserted = {}
    if missed:
        heading = next((i for i, line in enumerate(lines) if line.strip() == NOT_VERIFIED), None)
        if heading is None:
            inserted[end + 1 if has_count else end] = [NOT_VERIFIED, *missed]
        else:
            if heading + 1 < len(lines) and lines[heading + 1].strip() == "- none":
                dropped.add(heading + 1)
            inserted[heading + 1] = missed
    kept = []
    for i in range(len(lines) + 1):
        kept += inserted.get(i, [])
        if i < len(lines) and i not in dropped:
            kept.append(lines[i])
    write(source, "\n".join(kept))
    return out


def published_count(line, not_verified):
    match = ACCEPTANCE_COUNT.fullmatch(line.rstrip())
    if not match:
        return line
    return f"COUNT: {match['blocking']} blocking, {int(match['unverified']) + not_verified} unverified, 0 deferred"


STATE_COMMANDS = {"time-limit": time_limit, "untriaged": untriaged, "triage-totals": triage_totals, "owner-requests": owner_requests}
WORK_COMMANDS = {"suite-gate": suite_gate, "suite-line": suite_line, "capped": capped, "pr-fit": pr_fit,
                 "pr-deferred": pr_deferred}


def main():
    parser = argparse.ArgumentParser(prog="ledger.py")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in WORK_COMMANDS:
        command = sub.add_parser(name)
        command.add_argument("state")
        command.add_argument("work")
    for name in STATE_COMMANDS:
        sub.add_parser(name).add_argument("state")
    sub.add_parser("outcome").add_argument("record")
    args = parser.parse_args()
    try:
        if args.command == "outcome":
            out = outcome(args.record)
        elif args.command in STATE_COMMANDS:
            state = state_dir(args.state)
            out = STATE_COMMANDS[args.command](state)
        else:
            state = state_dir(args.state)
            work = commit_of(args.work)
            if not work:
                raise Unreadable(f"{args.work}: not a commit")
            out = WORK_COMMANDS[args.command](state, work)
    except Unreadable as error:
        print(f"ledger.py: {error}", file=sys.stderr)
        sys.exit(2)
    for line in out:
        print(line)


if __name__ == "__main__":
    main()
