# pstack for Claude Code

This is [pstack](https://github.com/cursor/plugins/tree/main/pstack), Lauren Tan's (poteto) plugin of engineering workflows and principles, rewritten so that every skill runs on Claude Code's own tools. It holds all 60 upstream skills, 24 of them principles, plus three skills that pstack calls from the `cursor-team-kit` plugin: `deslop`, `control-ui`, and `control-cli`.

It follows upstream version 0.15.51. [`NOTICE`](NOTICE) pins the commit and says how to sync the next one.

## Install

In Claude Code, version 2.1.292 or later:

```text
/plugin marketplace add rodrigorjsf/ai-study-library
/plugin install pstack@ai-study-library
```

To try a local checkout, start `claude --plugin-dir ai/plugins/pstack`.

Then:

1. Run `/pstack:setup-pstack` to pick a reasoning budget and a model for each role. It writes `~/.claude/rules/pstack-models.md`. You can skip it and use the defaults.
2. Start a task with `/pstack:poteto-mode`, a goal, and a check that can pass or fail:

```text
/pstack:poteto-mode the export writes duplicate rows when a retry lands mid-run. repro first, then fix and verify.
```

The [guide](docs/guide/README.md) covers the rest. `/pstack:poteto-help` answers questions about which skill fits.

## How the skills load

Every skill except `setup-pstack` has `disable-model-invocation: true`. Upstream does the same, except for the three `cursor-team-kit` skills, where this copy adds it. So the plugin adds almost nothing to a session's context until you type a command, and no skill starts expensive work on its own.

- **You** start a skill by typing `/pstack:<name>`.
- **Claude** runs one skill from another by reading its `SKILL.md`. The skills link to each other with relative paths for this, because the `Skill` tool refuses skills that only a person may start.
- **Principles** load the same way. `poteto-mode` holds the index of all 24, and reads the full rule of each one it applies.

The plugin has one hook. When Claude Code is about to ask you for permission to read a file, [`hooks/allow-own-reads.sh`](hooks/allow-own-reads.sh) approves it if the file is inside this plugin, and stays silent otherwise. Without it, each skill that runs another would stop for a prompt, in subagents too. The hook needs `sh` and does not match Windows paths, so on native Windows allow the reads when asked, or add a `Read` rule for the plugin's folder in `/permissions`.

### Task list

Claude Code leaves its task tools off by default for current models in an ordinary local session. The skills then keep their step list in the reply. To get the task list back, set `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` in the `env` block of `~/.claude/settings.json`.

## What changed from the Cursor version

| Cursor | Here |
|---|---|
| `/poteto-mode` kept on as a Custom Mode | Claude Code keeps an invoked skill in context for the session and restores it after a compaction |
| `Task` tool, `generalPurpose`, `poteto-agent` | `Agent` tool, `general-purpose` or `Explore`, `pstack:poteto-agent` |
| Model slugs such as `claude-opus-5-5-xhigh-fast` | An `Agent` call's `model` and `effort`, written `opus xhigh` |
| Panel of Fable, Opus, and Gemini | Panel of Fable, Opus, and Sonnet |
| `~/.cursor/rules/pstack-models.mdc` | `~/.claude/rules/pstack-models.md` |
| Cloud subagents, one machine each | `isolation: "worktree"`, or `"remote"` when the session offers it and you ask |
| Todo list, `AskQuestion` | `TaskCreate` or `TodoWrite`, `AskUserQuestion` |
| Watcher subagents and `/loop` | Background `Bash`, `Monitor`, and the bundled `/loop`; `/goal` when you set the finish condition |
| `create-skill` | `skill-creator` when it is installed |
| `.cursor/skills/`, `.cursor/rules/`, `.cursor/worktrees/` | `.claude/skills/`, `.claude/rules/`, `.claude/worktrees/` |
| Agent transcripts from the system prompt's path | `~/.claude/projects/<slug>/` |
| Bugbot comments only | Any review bot: Claude Code Review, Bugbot, CodeRabbit, and others. `watch-pr` detects them |
| `make-bot-ui` wakes a Grok Bot | `make-bot-ui` starts a Claude Code routine through its API trigger |
| `deslop`, `control-ui`, `control-cli` from another plugin | Bundled |

## What is left out

- **Model vendors.** Claude Code's `Agent` tool runs Claude models only, so review panels lose the vendor mix that upstream has. The panels use three Claude families, and `arena` uses another vendor's model as judge when an MCP server or CLI in your session offers one.
- **The fast tier per role.** Upstream runs its Opus roles on `-fast` slugs. An `Agent` call has no such choice here, so subagents run at standard speed unless [fast mode](https://code.claude.com/docs/en/fast-mode) applies to them.
- **The Benny automations.** Upstream's `automations/benny` starts on each new Slack message. Claude Code routines start on a schedule, a GitHub event, or an API call, and have no Slack trigger. Upstream does not register Benny as pstack skills, and leaves it out of its own Claude Code version too.
- **Images and the upstream tests of `statechart`.** This repository runs those tests in the copy that `run-spec-dev` vendors.

## Cursor and Claude Code

To use pstack in Cursor, install upstream with `/add-plugin pstack`. This copy is for Claude Code only. Its skills call the `Agent` tool with `model` and `effort`, read `~/.claude/` paths, and name commands with the `pstack:` prefix, and Cursor does none of these the same way.

Upstream also has a [Claude Code version](https://github.com/cursor/plugins/tree/main/harness/pstack), which keeps the Cursor text and adds a table that maps Cursor names to Claude Code names. The skills here name Claude Code's tools directly, so nothing needs translating during a run. Both use the `pstack:` prefix, so enable one of them.

## Checks

```bash
python3 -I ai/plugins/pstack/tests/test_conversion.py
claude plugin validate ai/plugins/pstack
```

The first checks that no Cursor term is left outside a short allowlist, that every link and `/pstack:` command resolves, and that every upstream skill is here. The pre-commit hook and CI run it when the plugin changes.

`watch-pr` needs `bun` and `gh`, and installs its own packages on its first run. Its tests run in `skills/poteto-mode/scripts/` with `bun test`.

## Licence

MIT, as upstream. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
