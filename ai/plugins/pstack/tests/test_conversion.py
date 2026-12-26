"""Checks that the pstack plugin is a complete Claude Code conversion."""

import json
import os
import re
import subprocess
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[2]
SKILLS = PLUGIN / "skills"

UPSTREAM_SKILLS = set(
    """
    architect
    arena
    automate-me
    benchmark-checklist
    blast-radius
    bro
    correct
    create-formal-verification-skill
    create-verification-skill
    figure-it-out
    how
    in-your-own-words
    interrogate
    ketchup
    ketchup-video
    maintain-formal-verification-skill
    maintain-verification-skill
    make-bot-ui
    no-comments
    no-prose
    poteto-help
    poteto-mode
    principle-attack-the-premise
    principle-boundary-discipline
    principle-build-the-lever
    principle-encode-lessons-in-structure
    principle-exhaust-the-design-space
    principle-experience-first
    principle-explain-the-number
    principle-fix-root-causes
    principle-foundational-thinking
    principle-guard-the-context-window
    principle-laziness-protocol
    principle-make-operations-idempotent
    principle-migrate-callers-then-delete-legacy-apis
    principle-minimize-reader-load
    principle-model-the-domain
    principle-never-block-on-the-human
    principle-outcome-oriented-execution
    principle-prove-it-works
    principle-redesign-from-first-principles
    principle-separate-before-serializing-shared-state
    principle-sequence-verifiable-units
    principle-subtract-before-you-add
    principle-test-behavior-not-implementation
    principle-type-system-discipline
    recall
    reflect
    reframe
    setup-pstack
    sharpen
    show-me-your-work
    statechart
    swarm
    tdd
    teach
    technical-writing
    typescript-best-practices
    unslop
    why
    """.split()
)
TEAM_KIT_SKILLS = {"deslop", "control-ui", "control-cli"}

CURSOR_TERMS = re.compile(
    r"(?<![a-z])cursor|generalPurpose|\bTask tool\b|AskQuestion|\btodo ?list|inherit-parent|gemini|grok|"
    r"\.mdc\b|custom mode|create-skill|agent-transcripts|\bcloud[- ]agent|"
    r"claude-(?:opus|fable|sonnet|haiku)-\d",
    re.IGNORECASE,
)
ALLOWED = {
    "README.md": None,
    "NOTICE": None,
    "LICENSE": None,
    "tests/test_conversion.py": None,
    "skills/poteto-mode/SKILL.md": r"cloud agents and the tool offers",
    "skills/poteto-mode/playbooks/autopilot-full.md": r"cloud agents and the tool offers",
    "skills/setup-pstack/SKILL.md": r"`inherit-parent` and `auto` become `inherit`",
    "skills/poteto-help/SKILL.md": r"For Cursor, install \[the original\]",
    "skills/poteto-mode/scripts/watch-pr/github.ts": r"[cC]ursor|CURSOR_AUTOMATION_ID",
    "skills/poteto-mode/scripts/watch-pr/github.test.ts": r"[cC]ursor|CURSOR_AUTOMATION_ID",
}

FENCE = re.compile(r"^(`{3,}|~{3,}).*?^\1\s*$", re.MULTILINE | re.DOTALL)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
COMMAND = re.compile(r"/pstack:([a-z][a-z-]*)")
BARE_COMMAND = re.compile(r"(?<![\w/.:\-)\]>}~*])/([a-z][a-z-]+)(?![\w/\-.])")


def text_files():
    for path in sorted(PLUGIN.rglob("*")):
        rel = path.relative_to(PLUGIN)
        if path.is_file() and not {"node_modules", "__pycache__"} & set(rel.parts):
            yield rel.as_posix(), path.read_text(encoding="utf-8")


def markdown_files():
    return [(rel, text) for rel, text in text_files() if rel.endswith(".md")]


def frontmatter(text):
    block = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    return block.group(1) if block else ""


def slug(heading):
    heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "")
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


class Conversion(unittest.TestCase):
    def test_every_upstream_skill_is_here(self):
        found = {path.parent.name for path in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(found, UPSTREAM_SKILLS | TEAM_KIT_SKILLS)

    def test_frontmatter(self):
        for path in SKILLS.glob("*/SKILL.md"):
            with self.subTest(skill=path.parent.name):
                head = frontmatter(path.read_text(encoding="utf-8"))
                self.assertRegex(head, rf"(?m)^name: {re.escape(path.parent.name)}$")
                self.assertRegex(head, r"(?m)^description: \S")
                user_only = "disable-model-invocation: true" in head
                self.assertEqual(user_only, path.parent.name != "setup-pstack")

    def test_no_cursor_term_is_left(self):
        for rel, text in text_files():
            allowed = ALLOWED.get(rel, "")
            if allowed is None:
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if CURSOR_TERMS.search(line) and not (allowed and re.search(allowed, line)):
                    self.fail(f"{rel}:{number}: {line.strip()[:160]}")

    def test_links_resolve(self):
        for rel, text in markdown_files():
            for target in LINK.findall(FENCE.sub("", text)):
                if re.match(r"[a-z]+:", target) or "<" in target:
                    continue
                name, _, anchor = target.partition("#")
                path = ((PLUGIN / rel).parent / name).resolve() if name else PLUGIN / rel
                with self.subTest(file=rel, target=target):
                    self.assertTrue(path.exists(), "missing target")
                    self.assertTrue(path.is_relative_to(PLUGIN), "leaves the plugin")
                    if anchor:
                        body = FENCE.sub("", path.read_text(encoding="utf-8"))
                        slugs = {slug(h) for h in re.findall(r"(?m)^#+ (.+)$", body)}
                        self.assertIn(anchor, slugs)

    def test_commands_resolve_and_carry_the_prefix(self):
        names = {path.parent.name for path in SKILLS.glob("*/SKILL.md")}
        for rel, text in markdown_files():
            for name in COMMAND.findall(text):
                if name != "principle-":
                    self.assertIn(name.rstrip("-"), names, rel)
            if rel != "README.md":
                for name in BARE_COMMAND.findall(text):
                    self.assertNotIn(name, names, f"{rel}: /{name} needs the pstack: prefix")

    def test_playbooks_match_the_index(self):
        mode = (SKILLS / "poteto-mode/SKILL.md").read_text(encoding="utf-8")
        line = next(x for x in mode.splitlines() if x.startswith("Investigation, Bug fix"))
        listed = {t.strip(" .").lower().replace(" ", "-") for t in line.split(",")}
        found = {p.stem for p in (SKILLS / "poteto-mode/playbooks").glob("*.md")}
        self.assertEqual(listed, found)

    def test_every_principle_is_in_the_index(self):
        mode = (SKILLS / "poteto-mode/SKILL.md").read_text(encoding="utf-8")
        index = mode.split("## Principles", 1)[1].split("## Autonomy", 1)[0]
        titles = re.findall(r"(?m)^- \*\*(.+?)\.?\*\*", index)
        named = set(re.findall(r"principle-[a-z-]+[a-z]", index))
        leaves = named | {"principle-" + re.sub(r"[^\w\- ]", "", t).lower().replace(" ", "-") for t in titles}
        for path in SKILLS.glob("principle-*"):
            self.assertIn(path.name, leaves)

    def test_hook_approves_only_reads_of_plugin_files(self):
        root = str(PLUGIN)

        def approved(path, **extra):
            call = {"tool_name": "Read", "tool_input": {"file_path": path, **extra}}
            run = subprocess.run(
                ["sh", str(PLUGIN / "hooks/allow-own-reads.sh")],
                input=json.dumps(call),
                env={**os.environ, "CLAUDE_PLUGIN_ROOT": root},
                capture_output=True,
                text=True,
                check=True,
            )
            return '"behavior":"allow"' in run.stdout

        self.assertTrue(approved(root + "/skills/why/SKILL.md"))
        self.assertTrue(approved(root + "/skills/why/SKILL.md", limit=20))
        self.assertFalse(approved("/etc/hostname"))
        self.assertFalse(approved(root + "/../../../CLAUDE.md"))
        self.assertFalse(approved(root + "-other/file"))
        self.assertFalse(approved(root + "/missing.md"))
        self.assertFalse(approved("/etc/hostname", note='"file_path":"' + root + '/README.md"'))

    def test_manifests_agree(self):
        plugin = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        entry = next(p for p in market["plugins"] if p["name"] == plugin["name"])
        self.assertEqual((REPO / entry["source"]).resolve(), PLUGIN)
        self.assertIn(plugin["version"], (PLUGIN / "NOTICE").read_text(encoding="utf-8"))
        self.assertIn(plugin["version"], (PLUGIN / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
