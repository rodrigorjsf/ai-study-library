## Planning

- ALWAYS when planning or before write a plan, work back and forth with me, starting with your open questions and outline before writing the plan.
- ALWAYS delegate a plan review to the advisor before claiming it is ready for execution.

## Harness coverage

- Cover Cursor IDE beside Claude Code in every study, analysis, plan and diagram in this repository: install path, hook events, how context reaches the agent, MCP, and parity gaps.
- Check each integration against the harness's own hook, plugin and MCP docs (`ai/docs/claude-code/`, `ai/docs/cursor/`), not the tool's description of itself.
- In diagrams, give Cursor and Claude Code separate nodes when their mechanisms differ.

## Agent skills

### Issue tracker

Issues live in GitHub Issues of rodrigorjsf/ai-study-library, via `gh`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five labels: needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix. See `docs/agents/triage-labels.md`.

### Domain docs

Multi-context: `GLOSSARY-MAP.md` points to per-context glossaries and ADRs. See `docs/agents/domain.md`.

### run-spec runs

A `/run-spec` run keeps its records (`review-N.md`, `handoffs/`, `reports/`) in `.git/run-spec/<N>-<slug>/`. See "Run records" in `ai/skills/run-spec/README.md`.

## Applied Learning

When something fails repeatedly, when User has to re-explain, or when a workaround is found for a platform/tool limitation, add a one-line bullet here. Keep each bullet under 15 words. No explanations. Only add things that will save time in future sessions.

- Mirror vendor docs with `curl` on the `.md` suffix (code.claude.com, platform.claude.com, cursor.com/docs).
- `harness-kb build` bundles `ai/docs/` but needs `graphify-out/manifest.json`, removed from the repo.
- No Chrome in WSL: archify `visual-check` skips; set `ARCHIFY_CHROME` first.
- No osv-scanner installed: query `api.osv.dev/v1/querybatch` with lockfile versions.
- archify `deliver` with `meta.repository` needs `--repo-root <checkout>`.
- cursor.com blocked in cloud sandbox; read `@cursor/sdk` `.d.ts`/README from npm tarball.
- `cursor.com/docs` now redirects to `docs.grok.com`; `cursor.com/evals` still works.
- Cursor SDK login URL expires in minutes: generate it only when the user is ready.
- `rm` on a temp-file glob, or with cwd inside the target, is denied; `mv` instead.
- Mermaid validate MCP returns the full SVG and overflows; read only `.valid` from the saved file.
- `gh issue view` text mode prints nothing here (Projects classic): use `--json`.
- TLC jar: `~/.local/share/mise/installs/http-tla2tools/1.7.4/tla2tools.jar`; the `mise/shims` one isn't a jar.
- Plugin skills reading sibling files prompt for permission: approve with a `PermissionRequest` hook.
- `statechart` Lean signal tests fail in cloud sandbox: PID 1 reaps zombies late.
- Anthropic system-card PDFs are served from `assets.claude.com`; allow it in the sandbox.
