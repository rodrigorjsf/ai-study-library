import re
import sys
from functools import partial
from pathlib import Path
from typing import NamedTuple

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from route import AXES, COUNT_LINE, SECTIONS, UnreadableReport, read_review, round_numbers, sections

OUTCOMES = ("fixed", "dismissed", "follow-up", "needs-human", "unproven")
USER_AXIS = "user"
NO_LOCATION = "-"
SCOPE_CREEP_HEADING = "scope-creep:"
PREFIX_AXES = {section.id_prefix: name for name, section in SECTIONS.items()}
ID_PREFIX = re.compile(r"([A-Z]+)[0-9]+")
LOCATION = re.compile(r"(?:\[[^\]]*\] )?(?P<location>[^\s:\"`\[]+:[0-9]+(?:-[0-9]+)?)(?=[\s:]|$)")
OUTCOME_LINE = re.compile(rf"- (?P<id>[A-Z]+[0-9]+) (?P<outcome>{'|'.join(OUTCOMES)})(?:\s+(?P<note>.*))?")
REVIEW_FILE = re.compile(r"review-([0-9]+)(-fix)?\.md")
USER_FIX_FILE = re.compile(r"user-([0-9]+)-fix\.md")
ROUND = re.compile(r"[0-9]+|user-[0-9]+")
OWN_ITEM_PREFIX = "X"
QUOTE_WORDS = 8
FAILED_CHECK = "CHECK-FIX: mismatch"
TAG = re.compile(r"\[[^\]]*\] ")


class UnreadableFixFile(UnreadableReport):
    pass


class Finding(NamedTuple):
    round: str
    axis: str
    location: str
    text: str
    outcome: str


class Reported(NamedTuple):
    axis: str
    location: str
    text: str


class Outcome(NamedTuple):
    outcome: str
    note: str


def single_line(text):
    return " ".join(text.split())


def finding_lines(axis, body):
    found, under_scope_creep = [], False
    for line in body:
        if not line.startswith("- "):
            under_scope_creep = line.strip() == SCOPE_CREEP_HEADING
        elif line.strip() != "- none" and (axis != "Acceptance" or under_scope_creep or line.startswith("- [FAIL]")):
            found.append(line)
    return found


def reported_findings(path):
    counts, _ = read_review(path)
    found = sections(Path(path).read_text(encoding="utf-8"))
    reported, unreadable = {axis: {} for axis in AXES}, {}
    for section in AXES:
        body = found[section]
        end = next((i for i, line in enumerate(body) if COUNT_LINE.fullmatch(line)), len(body))
        bullets = [single_line(line[2:]) for line in finding_lines(section, body[:end])]
        counted = counts[section].blocking + counts[section].advisory
        if not counted and section != "Acceptance":
            continue
        if len(bullets) != counted:
            unreadable[section] = f"{section} has {len(bullets)} finding lines, but its COUNT line counts {counted}"
            continue
        for number, text in enumerate(bullets, start=1):
            location = LOCATION.match(text)
            reported[section][f"{SECTIONS[section].id_prefix}{number}"] = Reported(
                SECTIONS[section].log_key, location["location"] if location else NO_LOCATION, text)
    return reported, unreadable


def outcome_lines(lines):
    joined = []
    for line in lines:
        if line.startswith("- "):
            joined.append(line)
        elif joined and line[:1].isspace() and line.strip():
            joined[-1] = f"{joined[-1]} {line.strip()}"
        else:
            break
    return joined


def fixer_outcomes(path):
    try:
        lines = [line.rstrip() for line in Path(path).read_text(encoding="utf-8").splitlines()]
    except (OSError, UnicodeDecodeError) as error:
        raise UnreadableFixFile(f"{path}: {error}") from error
    if "FINDINGS:" not in lines:
        raise UnreadableReport(f"{path}: no FINDINGS: line")
    outcomes = {}
    for line in outcome_lines(lines[lines.index("FINDINGS:") + 1:]):
        if line == "- none":
            continue
        match = OUTCOME_LINE.fullmatch(single_line(line))
        if not match:
            raise UnreadableReport(f"{path}: unreadable outcome line '{line}'")
        if match["id"] in outcomes:
            raise UnreadableReport(f"{path}: {match['id']} appears twice")
        outcomes[match["id"]] = Outcome(match["outcome"], single_line((match["note"] or "").lstrip("—- ")))
    return outcomes


def finding_body(text):
    tag = TAG.match(text)
    return text[tag.end():] if tag else text


def finding_quotes(reported):
    bodies = {id: finding_body(found.text).split() for axis in reported.values() for id, found in axis.items()}
    quotes = {}
    for id, words in bodies.items():
        length = min(QUOTE_WORDS, len(words))
        while length < len(words) and any(other != id and theirs[:length] == words[:length]
                                          for other, theirs in bodies.items()):
            length += 1
        quotes[id] = " ".join(words[:length])
    return quotes


def quote_disagreement(quotes, outcomes):
    problems = []
    for id, outcome in outcomes.items():
        if id not in quotes or quotes[id] in outcome.note:
            continue
        carried = [other for other, quote in quotes.items() if other != id and quote in outcome.note]
        problems.append((id, carried))
    return problems


def quote_problem(quotes, id, carried):
    return f"carries the quote of {' '.join(carried)}" if carried else f"does not echo its quote: {quotes[id]}"


def wrong_quotes(quotes, outcomes, strict):
    return "; ".join(f"{id} {quote_problem(quotes, id, carried)}"
                     for id, carried in quote_disagreement(quotes, outcomes) if carried or strict)


def failed_check(fix):
    return fix.exists() and FAILED_CHECK in fix.read_text(encoding="utf-8", errors="replace").splitlines()


def disagreement(reported, outcomes):
    without_outcome = [id for id in reported if id not in outcomes]
    without_finding = [id for id in outcomes if id not in reported]
    parts = []
    if without_outcome:
        parts.append(f"no outcome for {' '.join(without_outcome)}")
    if without_finding:
        parts.append(f"no finding for {' '.join(without_finding)}")
    return "; ".join(parts)


def review_round(state, number):
    report, fix = state / f"review-{number}.md", state / f"review-{number}-fix.md"
    reported, unreadable = reported_findings(report) if report.exists() else ({axis: {} for axis in AXES}, {})
    outcomes = fixer_outcomes(fix) if fix.exists() else {}
    by_axis, stray = {axis: {} for axis in AXES}, {}
    for id, outcome in outcomes.items():
        prefix = ID_PREFIX.fullmatch(id)[1]
        axis = PREFIX_AXES.get(prefix)
        if axis or prefix != OWN_ITEM_PREFIX:
            (by_axis[axis] if axis else stray)[id] = outcome
    quotes, strict = finding_quotes(reported), failed_check(fix)
    findings, problems = [], []
    for axis in AXES:
        if axis in unreadable:
            problems.append(f"{report}: {unreadable[axis]}")
            continue
        mismatch = disagreement(reported[axis], by_axis[axis])
        mismatch = mismatch or wrong_quotes(quotes, by_axis[axis], strict)
        if mismatch:
            problems.append(f"{report}: {axis} findings do not match {fix.name}: {mismatch}")
            continue
        findings += [Finding(str(number), found.axis, found.location, found.text, by_axis[axis][id].outcome)
                     for id, found in reported[axis].items()]
    if stray:
        problems.append(f"{report}: findings do not match {fix.name}: no finding for {' '.join(stray)}")
    return findings, problems


def user_round(state, number):
    outcomes = fixer_outcomes(state / f"user-{number}-fix.md")
    return [Finding(f"user-{number}", USER_AXIS, NO_LOCATION, outcome.note or id, outcome.outcome)
            for id, outcome in outcomes.items()], []


def state_findings(state):
    state = Path(state)
    reads = [partial(review_round, state, number) for number in round_numbers(state, REVIEW_FILE)]
    reads += [partial(user_round, state, number) for number in round_numbers(state, USER_FIX_FILE)]
    findings, problems = [], []
    for read in reads:
        try:
            found, skipped = read()
        except UnreadableReport as error:
            problems.append(str(error))
        else:
            findings += found
            problems += skipped
    return findings, problems


def print_ids(report):
    reported, unreadable = reported_findings(report)
    quotes = finding_quotes(reported)
    for axis in AXES:
        for id in reported[axis]:
            print(f"{id} {quotes[id]}")
    for problem in unreadable.values():
        print(f"{report}: {problem}", file=sys.stderr)
    return 1 if unreadable else 0


def check_fix(report, fix):
    reported, unreadable = reported_findings(report)
    quotes = finding_quotes(reported)
    try:
        outcomes = fixer_outcomes(fix)
    except UnreadableFixFile:
        raise
    except UnreadableReport as error:
        print(error)
        return 1
    given = {id: outcome for id, outcome in outcomes.items() if ID_PREFIX.fullmatch(id)[1] != OWN_ITEM_PREFIX}
    problems = [(id, "no outcome line") for id in quotes if id not in given]
    problems += [(id, f"no such finding in {Path(report).name}") for id in given if id not in quotes]
    problems += [(id, quote_problem(quotes, id, carried)) for id, carried in quote_disagreement(quotes, given)]
    order = list(quotes) + [id for id in given if id not in quotes]
    for id, problem in sorted(problems, key=lambda item: order.index(item[0])):
        print(f"{id}: {problem}")
    for problem in unreadable.values():
        print(f"{report}: {problem}")
    return 1 if problems or unreadable else 0


def main():
    usage = "usage: findings.py ids <review-N.md> | findings.py check-fix <review-N.md> <review-N-fix.md>"
    commands = {("ids", 1): print_ids, ("check-fix", 2): check_fix}
    command = commands.get((sys.argv[1] if len(sys.argv) > 1 else "", len(sys.argv) - 2))
    if not command:
        print(usage, file=sys.stderr)
        return 2
    try:
        return command(*sys.argv[2:])
    except UnreadableReport as error:
        print(f"findings.py: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
