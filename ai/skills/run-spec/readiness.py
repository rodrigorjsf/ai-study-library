#!/usr/bin/env python3
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

CHECK_KEYS = ("typecheck", "lint", "test")
RUN_SPEC_FILE = "docs/agents/run-spec.md"
RECIPE_LOCATIONS = ((".claude/skills", "verify*"), (".claude/skills", "run-*"), (".cursor/skills", "verify-*"))
SEARCHED = ", ".join(f"{parent}/{pattern}/" for parent, pattern in RECIPE_LOCATIONS)
TICKETS = pathlib.Path(__file__).resolve().parent / "tickets.py"
CODE_SPAN = re.compile(r"`[^`]*[^`\s][^`]*`")
COMMENT_NOUN = r"(?:comments?|coment[aá]rios?|docstrings?|jsdoc|javadoc)"
COMMENT_WORD = re.compile(rf"\b{COMMENT_NOUN}\b", re.IGNORECASE)
REMOVAL_WORD = re.compile(rf"\b(?:remov\w*|delet\w*|drop(?:s|ped)?|apag\w*|exclu[ií](?:d\w*|r\w*)?|retir\w*)\b"
                          rf"|\b(?:no|sem|nenhum)\s+(?:\w+\s+)?{COMMENT_NOUN}\b", re.IGNORECASE)
PR_WORD = re.compile(r"\b(?:[Tt]he|[Nn][oa]|[Dd][oa]) (?:PR|[Pp]ull [Rr]equest)\b")
PR_CONTENT = ("asks for content in the pull request: only the body step 7 publishes can meet it, so review rounds defer "
              "that clause and step 7 checks it")
COMMENT_CONFLICT = ("asks for a code comment, which Code explains itself forbids: it is met when no stale or misleading "
                    "comment remains there, unless the owner decides otherwise")


FOREGROUND_MINUTES = 10
REAP_VARIABLE = "CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP"
MINUTES = re.compile(r"\d+(?:\.\d+)?")


def run_spec_lines(repo):
    try:
        text = (repo / RUN_SPEC_FILE).read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return []
    return text.replace("\r", "").split("\n")


def values_of(lines, key):
    return [line[len(key) + 1:].strip(" \t\v\f") for line in lines if line.startswith(f"{key}:")]


def first_value(lines, key):
    return next(iter(values_of(lines, key)), "")


def declared_commands(repo):
    lines = run_spec_lines(repo)
    commands = {}
    for key in CHECK_KEYS:
        command = first_value(lines, key)
        if command:
            commands[key] = command
    return commands


def suite_declarations(repo):
    lines = run_spec_lines(repo)
    minutes = first_value(lines, "test-minutes")
    wraps = []
    for value in values_of(lines, "wraps-test"):
        wrapper, _, remainder = value.partition("=>")
        wrapper, remainder = wrapper.strip(" \t\v\f"), remainder.strip(" \t\v\f")
        if wrapper:
            wraps.append((wrapper, remainder or "none"))
    return {
        "test-each": first_value(lines, "test-each"),
        "test-minutes": minutes,
        "test-minutes-valid": bool(MINUTES.fullmatch(minutes)) and float(minutes) > 0,
        "wraps-test": wraps,
    }


def suite_value_lines(suite):
    each = suite["test-each"] or None
    minutes = suite["test-minutes"] if suite["test-minutes-valid"] else None
    wraps = [f"{wrapper} => {remainder}" for wrapper, remainder in suite["wraps-test"]]
    return each, minutes, wraps


def check_command_lines(commands, suite):
    each, minutes, wraps = suite_value_lines(suite)
    lines = [f"{key.upper()}: {commands.get(key, 'none')}" for key in CHECK_KEYS]
    lines += [f"TEST_EACH: {each or 'none'}", f"TEST_MINUTES: {minutes or 'none'}"]
    lines += [f"WRAPS_TEST: {wrap}" for wrap in wraps] or ["WRAPS_TEST: none"]
    return "\n".join(lines)


def suite_report_lines(suite, environ):
    each, minutes, wraps = suite_value_lines(suite)
    lines = [f"test-each: declared ({each})" if each else "test-each: missing"]
    if minutes:
        lines.append(f"test-minutes: declared ({minutes})")
    elif suite["test-minutes"]:
        lines.append(f"test-minutes: invalid ({suite['test-minutes']}), expected a number of minutes above 0")
    else:
        lines.append("test-minutes: missing")
    lines += [f"wraps-test: declared ({wrap})" for wrap in wraps] or ["wraps-test: missing"]
    if reaper_warned(suite, environ):
        lines.append(f"warning: the declared suite takes {minutes} minutes, longer than one {FOREGROUND_MINUTES}-minute "
                     f"foreground chunk, and Claude Code was not started with {REAP_VARIABLE}=1: its low-memory reaper "
                     "can cut off a background suite run. Start Claude Code with it in its environment"
                     + ("" if each else ", or declare test-each"))
    return lines


def reaper_warned(suite, environ):
    _, minutes, _ = suite_value_lines(suite)
    reaper_disabled = environ.get(REAP_VARIABLE, "") not in ("", "0")
    return environ.get("CLAUDECODE") == "1" and bool(minutes) and float(minutes) > FOREGROUND_MINUTES \
        and not reaper_disabled


def find_recipe(repo):
    for parent, pattern in RECIPE_LOCATIONS:
        try:
            candidates = sorted((repo / parent).glob(pattern))
            for directory in candidates:
                if (directory / "SKILL.md").is_file():
                    return f"{parent}/{directory.name}/"
        except OSError:
            continue
    return None


def app_recipe_line(recipe):
    return f"APP_RECIPE: {recipe or 'none'}"


def read_tickets(repo, spec):
    tracker = "github" if re.fullmatch(r"#?\d+", spec) else "local"
    result = subprocess.run([sys.executable, "-I", str(TICKETS), "--tracker", tracker, "--spec", spec, "--criteria"],
                            cwd=repo, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        reason = next((line for line in reversed(result.stderr.splitlines()) if line.strip()), f"exit {result.returncode}")
        return None, reason.strip()
    try:
        return json.loads(result.stdout)["tickets"], None
    except (ValueError, KeyError):
        return None, "tickets.py printed no ticket list"


def surface_report(tickets, error):
    if error:
        return "unchecked", [f"could not read ticket criteria: {error}"]
    scoped = [ticket for ticket in tickets if ticket["in_scope"]]
    if not scoped:
        return "unchecked", ["no ticket in scope to check"]
    warnings = []
    for ticket in scoped:
        if not ticket["criteria"]:
            warnings.append(f"{ticket['id']}: no acceptance criteria found")
        warnings += [f"{ticket['id']}: {criterion}" for criterion in ticket["criteria"] if not CODE_SPAN.search(criterion)]
        warnings += [f"{ticket['id']}: {criterion} — {COMMENT_CONFLICT}" for criterion in ticket["criteria"]
                     if COMMENT_WORD.search(criterion) and not REMOVAL_WORD.search(criterion)]
        warnings += [f"{ticket['id']}: {criterion} — {PR_CONTENT}" for criterion in ticket["criteria"]
                     if PR_WORD.search(CODE_SPAN.sub("", criterion))]
    if warnings:
        return f"warnings: {len(warnings)}", warnings
    count = sum(len(ticket["criteria"]) for ticket in scoped)
    return "ok", [f"every criterion names a surface (tickets: {len(scoped)}, criteria: {count})"]


def render(spec, commands, suite, recipe, surface):
    missing = [key for key in CHECK_KEYS if key not in commands]
    summary = f"readiness {spec}: check commands {len(commands)} of {len(CHECK_KEYS)} declared"
    if missing:
        summary += f" (missing: {', '.join(missing)})"
    summary += f"; app recipe {recipe}" if recipe else "; no app recipe"
    surface_state, surface_lines = surface
    summary += f"; surface {surface_state}"
    if reaper_warned(suite, os.environ):
        summary += "; reaper warning"
    lines = [summary, "### Check commands"]
    lines += [f"- {key}: declared ({commands[key]})" if key in commands else f"- {key}: missing" for key in CHECK_KEYS]
    lines += [f"- {line}" for line in suite_report_lines(suite, os.environ)]
    lines.append("### App recipe")
    if recipe:
        lines.append(f"- found: {recipe}")
    else:
        lines.append(f"- none found in {SEARCHED}")
        lines.append("- suggestion: run Claude Code's `/run-skill-generator` to create one")
    lines.append("### Surface")
    lines += [f"- {line}" for line in surface_lines]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(prog="readiness.py")
    parser.add_argument("--repo", required=True, type=pathlib.Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--spec")
    mode.add_argument("--check-commands", action="store_true",
                      help="print only the Check commands prompt lines (TYPECHECK, LINT, TEST, TEST_EACH, TEST_MINUTES, "
                           "WRAPS_TEST), none for a key not declared")
    mode.add_argument("--app-recipe", action="store_true",
                      help="print only the APP_RECIPE prompt line: the recipe path, or none")
    args = parser.parse_args()
    if args.spec is not None and not args.spec.strip():
        parser.error("--spec is empty")
    if not args.repo.is_dir():
        parser.error(f"--repo {args.repo} is not a directory")
    if args.check_commands:
        print(check_command_lines(declared_commands(args.repo), suite_declarations(args.repo)))
        return
    if args.app_recipe:
        print(app_recipe_line(find_recipe(args.repo)))
        return
    print(render(args.spec, declared_commands(args.repo), suite_declarations(args.repo), find_recipe(args.repo), surface_report(*read_tickets(args.repo, args.spec))))


if __name__ == "__main__":
    main()
