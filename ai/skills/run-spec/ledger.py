#!/usr/bin/env python3
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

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


def fields(path):
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f"{path}: {error}") from error
    values = {}
    for line in text.splitlines():
        key, separator, value = line.partition(":")
        if separator and key.isupper() and key not in values:
            values[key] = value.strip()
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


def covering_record(state, work):
    for path in suite_records(state):
        values, _ = fields(path)
        head = commit_of(values.get("HEAD", "")) if values.get("HEAD") else None
        if values.get("STATUS") == "GREEN" and head and covers(head, work):
            return path, values, head
    return None


def suite_gate(state, work):
    covering = covering_record(state, work)
    if covering:
        path, _, head = covering
        return [f"skip: {path.name} GREEN at {head[:7]}"]
    final = state / "suite-final.md"
    if not final.exists():
        return ["run: no suite-final.md"]
    values, _ = fields(final)
    if values.get("STATUS") != "GREEN":
        return [f"run: suite-final.md reads STATUS: {values.get('STATUS', 'none')}"]
    if not values.get("HEAD"):
        return ["run: suite-final.md has no HEAD: line"]
    return [f"run: suite-final.md GREEN at {values['HEAD'][:7]}, WORK is {work[:7]}"]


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


def main():
    parser = argparse.ArgumentParser(prog="ledger.py")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("suite-gate", "suite-line", "capped"):
        command = sub.add_parser(name)
        command.add_argument("state")
        command.add_argument("work")
    for name in ("untriaged", "triage-totals"):
        sub.add_parser(name).add_argument("state")
    args = parser.parse_args()
    try:
        state = state_dir(args.state)
        if args.command in ("untriaged", "triage-totals"):
            out = untriaged(state) if args.command == "untriaged" else triage_totals(state)
        else:
            work = commit_of(args.work)
            if not work:
                raise Unreadable(f"{args.work}: not a commit")
            out = {"suite-gate": suite_gate, "suite-line": suite_line, "capped": capped}[args.command](state, work)
    except Unreadable as error:
        print(f"ledger.py: {error}", file=sys.stderr)
        sys.exit(2)
    for line in out:
        print(line)


if __name__ == "__main__":
    main()
