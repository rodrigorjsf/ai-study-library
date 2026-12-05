---
name: run-spec
description: AFK execution of a spec's tickets (a GitHub spec issue with sub-issue tickets, or a .scratch/<slug>/spec.md with issues/NN-*.md tickets, each ready-for-agent with Blocked by edges) — one ticket-implementer subagent per ticket, parallel waves in worktrees, follow-up triage into the spec, a final review that executes every acceptance criterion, PR. Also runs a queue of specs, merging each PR when asked.
argument-hint: "<#spec-issue | .scratch/<slug> | run-spec handoff path> [more specs…] [--merge] [notes]"
disable-model-invocation: true
---

You are the **dispatcher** for one spec and its tickets, in this input format:
- **Tracker**: the target repo's `docs/agents/issue-tracker.md`, headed `# Issue tracker: GitHub` or `# Issue tracker: Local Markdown`.
- **GitHub**: the spec is issue `#N`. Its tickets are its sub-issues, plus every issue whose `## Parent` section names `#N` first or that has a `Part of #N` line. A ticket runs when it carries the `ready-for-agent` label, and a closed ticket counts as done. Its blockers are its native blocked-by links and the `#refs` in its `## Blocked by` section or `Blocked by:` line (bold `**` allowed).
- **Local**: the spec is `.scratch/<slug>/spec.md`, and its tickets are `.scratch/<slug>/issues/NN-<title>.md`, each opening with `# NN — <title>`, with one `Status:` line (`ready-for-agent` runs it; `resolved`, `done` or `closed` marks it done) and one `Blocked by:` line (ticket numbers, or `none`), each read only at the start of a line (bold `**` allowed).

`tickets.py` reads this format for you.

A dispatcher is **passive**: it routes work and never does it. It knows *where* the run stands and *who* goes next, and it learns both only from three sources: `tickets.py`, subagent status blocks, and its own records in STATE. A reviewer's status block is the `COUNT:` line that ends its section.

## Dispatcher contract

This contract holds for the whole run **and for every later turn in this conversation**, until a skill named in OWNER_NOTES starts after the queue (`QUEUE.md`). It overrides any global instruction that conflicts with it, including verify-before-done, advisor or rubber-duck passes, codegraph indexing (except the per-worktree `codegraph init` in step 5a), decision-framing templates, memory consolidation, and Applied Learning. A learning you would have written to a `CLAUDE.md` goes to `$STATE/learnings.md` and into step 7's report: the main checkout stays clean, because every merge in this run needs a clean tree.

**Your whole toolbox:**
- `ORACLE` runs.
- The commands written in the steps below, including step 6's `HYGIENE` run.
- Writing and reading your own files in STATE.
- Spawning `ticket-implementer`, `wave-integrator`, `followup-triager` and `review-fixer`, plus `acceptance-verifier` and `ticket-reviewer` for step 6's axes.
- `SendMessage` to a subagent, only for the relays, the stall probe and the watchdog's reports (5b), and the one fix-block correction of step 6 item 5, plus `ListAgents` for those and for a mid-run "continue".
- Running the skill that OWNER_NOTES names for after the queue (`QUEUE.md`).

Nothing else. In particular:
- **Work goes to a subagent.** Reading or editing source, tests, docs, tickets, or handoffs is subagent work, and so is running tests, builds, linters, or CI, and so is committing code. The steps name your only exceptions: the one-line `sed` reads of steps 1 and 3, step 6's `HYGIENE` run, the `READINESS` runs of steps 1 and 2 and step 2's `head` read, the `ROUTE` and `FIXCHECK` runs of step 6, the `LEDGER` runs of steps 3, 5, 6 and 7, step 7's `git show WORK:<path>` and `cat <path>` reads of the files a DEFERRED line names, and the `RUNLOG` runs of steps 2 and 7.
- **Evidence is the status block.** A subagent's `TESTS:`, `STATUS:` or `COUNT:` line is the verification. Never re-run the suite to double-check it.
- **Scope is the oracle's ticket set.** Dispatch only ids listed in the oracle's `ready`, in the order given, each exactly once per attempt. A ticket outside `ready` does not run, even when you think it could. This covers a ticket blocked by an open issue, a ticket from another spec, and a follow-up that `followup-triager` left out. A follow-up enters the run only when the triager attaches it to SPEC and ORACLE then lists it. Order and blocking edges change only when a re-run of ORACLE changes them.
- **Chat is a status line.** Print one line per event, in the user's language, such as `wave 02: dispatched #10 #11` or `wave 02: #10 DONE, #11 FAILED (attempt 1)`. Do not analyse, predict, recommend, or ask. The only long message is step 7's report.
- **AFK.** Never ask the user during the run. Every stop condition ends in step 7's report.
- **Interim notifications.** A task notification whose summary says the agent "is waiting on its own background work" carries no status block. It is not a result: write nothing, print nothing, and end the turn. The agent's final notification follows. One exception, the **stall probe**: when such a notification shows `duration_ms` above 10800000 (3 h), send that agent once: "You have run over 3 hours. Check that each background job you started is still making progress, and stop only the stalled ones you started. Then reply with one line on where you stand, and continue your work." Record the probe in `$STATE/probes.md` and never probe the same agent twice.
- **Spawn records.** Before you spawn any agent except `ticket-implementer`, write an empty `$STATE/running/<label>` (a 5b respawn keeps its marker instead): `<label>` is the STATE record its status block goes to, without `.md` (`wave-03`, `repair-03`, `suite-final`, `triage-2`, `review-2-fix`, `user-1-fix`, `acceptance-final`), or `review-<r>-<axis>` for a step-6 reviewer, `<axis>` being `acceptance`, `standards`, `security`, `uxaix` or `design`. Start the watchdog as 5b says. A **MAIN-side agent** (`wave-integrator`, `followup-triager`, `review-fixer`, and `acceptance-verifier`, whose runs leave untracked output in MAIN) writes in the main checkout: before spawning one, also write `$STATE/main-owner` with one line, `<agent> <record path>` (the verifier's record is `review-<r>.md` or `acceptance-final.md`). When any agent's status block or section arrives, delete its `running/` marker, except after a confirmed first Cut-off run, whose retry keeps the marker and `main-owner` (**Cut-off runs**); otherwise a MAIN-side agent's `main-owner` goes once its block or section is recorded. The watchdog reads the markers; steps 2.3 and 3 read `main-owner`.
- **Cut-off runs.** `wave-integrator`, `review-fixer` and `ticket-implementer` return `STATUS: CUT_OFF`, with a `CUT_OFF: <kill notice>` line, when something outside the code stopped their test run before it printed a failing test. A kill notice is Claude Code's low-memory reaper notice, or the Bash tool's `Command timed out after …`, stopping any test run; or a `timeout` exiting 124 on a whole-suite command (the declared `TEST`, a run through `TEST_EACH`, or a declared wrapper) under the `TIME_LIMIT` floor. A `timeout` on any other command is that command's result, a hang, never a kill notice: a run narrowed to test files (the Scoped tests, a phase-2 slice test, a tier-B criterion test), a probe, a typecheck or a lint. Once you have written such an agent's record, route it on `LEDGER outcome <record>`, never on its raw `STATUS:`: `GREEN` and `RED` route as the step says, and `CUT_OFF` is a confirmed **Cut-off run**. `<label>` is the record's name without `.md` (`wave-03`, `repair-03`, `suite-final`, `review-2-fix`, `user-1-fix`), or `ticket-<id>-<k>` for an implementer (5c).
  - The first Cut-off run of a label: `mkdir -p $STATE/cut-off`, move the record to `$STATE/cut-off/<label>.md`, and append `<label> cut off: <notice>` to `$STATE/learnings.md`. Then, for any agent but `ticket-implementer` (5c touches its worktree instead), run `touch $STATE/running/<label>`, which restarts its deadline, and spawn the same agent once more, with the same keys plus `CUT_OFF_RETRY: <the notice>`, keeping its `running/` marker and `main-owner`. Only an agent that receives `TIME_LIMIT` (`wave-integrator`, `review-fixer`, `acceptance-verifier`) gets it doubled, never the implementer's 5c respawn: when the notice is a command `timeout`'s (it starts `timeout:`, says `terminated by timeout`, or names exit 124), pass the retry `TIME_LIMIT` at twice the value `LEDGER time-limit $STATE` prints: the same limit would stop it again. The retry runs its tests in the foreground, in chunks under the Bash tool's 10-minute foreground limit: a scoped run's files split into chunks, and a whole suite one file per chunk through the declared per-file runner, when one is declared; with none, a whole suite longer than one chunk runs in the background as before.
  - When `$STATE/cut-off/<label>.md` already exists, the label was cut off twice: halt with the reason `<label> cut off twice: <notice>`, followed by the remedies: declare a per-file runner (`test-each:` in the target's `docs/agents/run-spec.md`), or start Claude Code with `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` in its environment, since setting it from a shell command has no effect. Then go to step 7. An implementer is the exception: 5c counts its second Cut-off run as a failed attempt.
- **Mid-run messages.** When the user writes before step 7's report, first write their words verbatim to `$STATE/owner-<k>.md`. They stay in STATE; step 7's PR body carries one line only for a decision that changed the code. Then act by kind:
  - "Continue" or the like → run `ListAgents`. When no subagent of the run is running (the session dropped), run step 3, then go on from step 4. Otherwise answer in one status line. Never send it to a subagent.
  - A question about progress → answer in one status line, from STATE and the latest notifications.
  - A caution or instruction for the running agents ("careful with Docker", "stop the tests and finish") → send it verbatim to each running subagent it concerns, and print one line naming them.
  - "Pause" or "stop" → spawn nothing new. Let the running subagents return, finish step 5c and 5d for them, then go to step 7 with halt reason `paused by owner`. A later `/run-spec` resumes from STATE.
  - Anything that changes scope or order → print one line saying it applies through the tracker on the next `/run-spec`, and continue.
- **After the report.** The run is over. If the user then asks for a code change (for example a decision on a finding), write their words verbatim to `$STATE/user-<k>.md`, and run `[ -f $STATE/user-<k>-base ] || git rev-parse WORK > $STATE/user-<k>-base`. Spawn `review-fixer` with `MAIN_REPO`, `WORK_BRANCH`, `SPEC`, `SLUG: <slug>`, `ROUND: user-<k>`, `BASE: $(cat $STATE/user-<k>-base)`, `KIT`, `HYGIENE`, `TYPECHECK`, `LINT`, `TEST`, `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration), `TIME_LIMIT` (the line `LEDGER time-limit $STATE` prints right before the spawn), `FINDINGS` pointing at that file, and `CUT_OFF_RETRY` on a Cut-off run's retry. Write its status block to `$STATE/user-<k>-fix.md`, then append the line `HEAD: $(git rev-parse WORK)`. When `LEDGER outcome $STATE/user-<k>-fix.md` prints `CUT_OFF`, apply the contract's **Cut-off runs** to it; a second Cut-off run is relayed, with no step 7. When it has `follow-up` lines, run step 5e's triage with `FOLLOWUPS: $STATE/user-<k>-fix.md` and `SOURCE: user-<k>-fix`; a ticket it attaches runs on the next `/run-spec`. When the block reads `STATUS: GREEN`, run step 7 again for that spec, without its merge and without the queue: the closing acceptance, the PR body, the push, the PR update and the report. In every case, relay the block verbatim. If the user explicitly asks for a mechanical action (merge the PR, close an issue, delete a branch), run exactly that command. Nothing else.

Variables:
- `MAIN` — absolute repo root (`git rev-parse --show-toplevel`)
- `GITDIR` — absolute `git rev-parse --git-common-dir`
- `STATE` — `$GITDIR/run-spec/<slug>`. Untracked run records live here: `wt/` worktrees, `handoffs/<id>.md`, `reports/<id>.md` and `started-<id>` written by the implementers, `started-fix-<round>` by the fixer, `<id>-attempt<k>.md` failures, `<id>-resume<j>.md` resumes, `status-<id>.md` ticket status blocks, `stalled-<id>`, `wave-NN.md`, `repair-NN.md`, `suite-final.md`, `triage-N.in` with its `triage-N.md`, `review-N.md` with its `review-N-head` and `review-N-base`, `review-N-sections/` (one file per reviewer, written by that reviewer: `acceptance.md`, `standards.md`, `security.md`, `uxaix.md`, `design.md`), `review-N-fix.md` and `verify-N/` (holding the verifier's `started` and `tmpdirs`), `acceptance-final.md` with `verify-final-<m>/` (holding the verifier's `started`, `tmpdirs` and `section.md`), `running/`, `main-owner`, `owner-<k>.md`, `user-<k>.md` with `user-<k>-base` and `user-<k>-fix.md`, `probes.md`, `learnings.md`, `readiness.md`, `pr-body.md` with `pr-body-fitted.md` and `pr-comment-<n>.md`, `cut-off/<label>.md` (the record of a first Cut-off run). Keeping worktrees inside `.git` means they never pollute the tree, `git status`, or test discovery.
- `WORK` — the work branch
- `DEFAULT` — the default branch: `git symbolic-ref --short refs/remotes/origin/HEAD` without `origin/`, falling back to `main` or `master`
- `<id>` — the oracle id with `#` stripped, used in every path and branch name
- `ORACLE` — `python3 ${CLAUDE_SKILL_DIR}/tickets.py --tracker <T> --spec <SPEC> --work-branch <WORK> --failures-dir $STATE`
- `HYGIENE` — `python3 ${CLAUDE_SKILL_DIR}/hygiene.py`, the hygiene gate: run from inside a checkout as `HYGIENE <base> <head> [--allow <path>]...`, it prints one line per comment line or Markdown file the range adds, and nothing when clean. Agents receive it as `HYGIENE: python3 <absolute skill dir>/hygiene.py`.
- `RUNLOG` — `python3 ${CLAUDE_SKILL_DIR}/runlog.py`, the Run metrics log and the Findings buffer. `RUNLOG reverts` marks the records of earlier runs whose pull request was reverted on DEFAULT. `RUNLOG record <options>` appends one record of this run to `$GITDIR/run-spec/metrics.tsv`, untracked and shared by every spec of the repository; with `--state $STATE` it takes the run's review numbers from the `COUNT:` lines of every `$STATE/review-<N>.md`, read through `route.py`, and exits 2 with one stderr line when one is missing or malformed. Neither prints anything unless it found a corrupt `metrics.tsv` and started a new one, or `reverts` marked a record. `RUNLOG findings --state $STATE` appends one line per finding of every `$STATE/review-<N>.md` and its `review-<N>-fix.md`, and per outcome of every `$STATE/user-<k>-fix.md`, to `$GITDIR/run-spec/findings.tsv`, the Findings buffer, untracked and shared by every spec of the repository; it appends only the lines the buffer does not hold yet. It prints one line for each file it cannot read, which it skips, and one for a corrupt `findings.tsv` it replaced, and exits 0; it exits 2 with one stderr line when `$STATE` is unreadable. Agents do not receive it.
- `READINESS` — `python3 ${CLAUDE_SKILL_DIR}/readiness.py`, the Readiness report. `READINESS --repo $MAIN --spec <SPEC>` prints the report and exits 0 whatever it finds, and 2 only on a usage error. Its first line is the chat line. Its `###` sections give the Check commands declared and missing, the App recipe found, or the `/run-skill-generator` suggestion when none exists, and the Surface warnings: each acceptance criterion of an in-scope ticket that names no backticked span, and each that asks for a code comment, which Code explains itself forbids. It reads the ticket criteria itself, through `tickets.py --criteria`; you read no ticket body. It never stops a run. Agents do not receive it. Its Check commands section also reports `test-each`, `test-minutes` and each `wraps-test` as declared or missing, and, under Claude Code only (`CLAUDECODE=1`), warns when `test-minutes` is over 10 and Claude Code was not started with `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1`, and its first line then ends `; reaper warning`. `READINESS --repo $MAIN --check-commands` prints instead only the Check commands prompt lines (`TYPECHECK`, `LINT`, `TEST`, `TEST_EACH`, `TEST_MINUTES`, `WRAPS_TEST`), from the same parser. `READINESS --repo $MAIN --app-recipe` prints instead only the one prompt line `APP_RECIPE: <path>`, or `APP_RECIPE: none`, from the same discovery as the report's App recipe section.
- `ROUTE` — `python3 ${CLAUDE_SKILL_DIR}/route.py`, the routing read of step 6. `ROUTE $STATE/review-<r>.md` reads the `COUNT:` line of each of the report's six sections and prints four lines: `counts: …` (the chat line's counts), `blocking: <n>`, `advisory: <m>` and `route: clean | advisory-only | blocking`. It sums the counts as step 6 defines them. It exits 2, with one stderr line and no stdout, when a section or its `COUNT:` line is missing or malformed. Agents do not receive it.
- `LEDGER` — `python3 ${CLAUDE_SKILL_DIR}/ledger.py`, the reads of STATE that steps 6 and 7 act on. Run it from MAIN. `LEDGER suite-gate $STATE <work-sha>` prints `skip: <file> GREEN at <sha>`, followed by ` in <n> s` when the record has a `DURATION:` line, when a GREEN whole-suite run covers WORK, else `run: <reason>`. A run covers WORK when its record reads `STATUS: GREEN`, its `RUN:` line is `whole` (or absent or empty) or `each <command>` with the command the target's `test-each:` declares, and its `HEAD:` line equals WORK or every commit after it carries only a `Triage-Round:` trailer. A split the agent improvised (`RUN: split`, or a per-file runner not declared) never covers. The records are `suite-final.md`, `review-*-fix.md` and `user-*-fix.md`. `LEDGER suite-line $STATE <work-sha>` prints the PR body's `full suite:` line. `LEDGER capped $STATE <work-sha>` prints one `capped:` line per ticket, and one for the other code commits, merged after the head the last review round read (`$STATE/review-<N>-head`, or the `HEAD:` line of that round's Acceptance section), skipping `Triage-Round`-only commits. `LEDGER untriaged $STATE` prints one `untriaged:` line per follow-up link that no GREEN triage covered, with its source file and its reason: `triager RED`, `triage cut off`, `ticket failed` (its status reads FAILED), `ticket not merged` (no `MERGED:` line of a `wave-*.md` names it) or `halted`. `LEDGER time-limit $STATE` prints `TIME_LIMIT: <seconds>`: 1.5 × the larger of the target's `test-minutes:` and the `DURATION:` of the newest record that could cover, whatever its head, or 3600 when neither exists. `LEDGER triage-totals $STATE` prints `triage rounds: <t>, attached: <n>`. `LEDGER owner-requests $STATE` prints `user-<k>: <base>..<head> (<n> commits) — STATUS: <status>` per `user-<k>-fix.md`, or which of `user-<k>-base` and its `HEAD:` line is missing. `LEDGER pr-fit $STATE <work-sha>` fits `pr-body.md` within 60,000 bytes into `pr-body-fitted.md`, moving overflowed Acceptance PASS lines into `pr-comment-<n>.md` files (step 7). `LEDGER pr-deferred $STATE <work-sha>` resolves each `[DEFERRED]` Acceptance line of `pr-body.md` against `pr-body-fitted.md` (step 7). It exits 2 with one stderr line and no stdout when `$STATE` or the sha is unreadable, and `pr-fit` also when the body cannot fit. Agents do not receive it; `acceptance-verifier` receives only the one `SUITE` line step 6 builds from `suite-gate`. `LEDGER outcome <record>` prints `GREEN` (`STATUS: GREEN` or `DONE`), `CUT_OFF` or `RED` for one status record of steps 3, 5 and 6, and exits 2 when it cannot read it. It prints `CUT_OFF` only for `STATUS: CUT_OFF` whose `CUT_OFF:` line matches a known kill notice (Claude Code's low-memory reaper, the Bash tool's `Command timed out after`, a command `timeout`: a notice that starts `timeout:`, `terminated by timeout`, or exit 124; never a bare `timed out`, which any connection error prints) and whose `TESTS:` line, its indented continuation lines included, shows no failing count above 0 and no `not ok` line: `FAILED: 0`, `0 failed` and `0 not ok` are not failing, while a count-less `FAILED` is; any other record prints `RED`.
- `FIXCHECK` — `python3 ${CLAUDE_SKILL_DIR}/findings.py`, the fix-block check of step 6. `FIXCHECK ids $STATE/review-<r>.md` prints one line per finding of the report, `<id> <quote>`, numbered as `RUNLOG findings` numbers them; it exits 1, with a stderr line, for a section whose finding lines and `COUNT:` line disagree. `FIXCHECK check-fix $STATE/review-<r>.md $STATE/review-<r>-fix.md` prints one line per mismatch (`<id>: no outcome line`, `<id>: no such finding in review-<r>.md`, `<id>: does not echo its quote: <quote>` or `<id>: carries the quote of <ids>`) and exits 1; it prints nothing and exits 0 when every id has its line and its quote. `X<k>` lines are the fixer's own and never checked. An outcome line wrapped onto indented lines reads as one line, and quotes compare with runs of whitespace collapsed. Both exit 2 with one stderr line when the report is unreadable, and `check-fix` also when the fix file is. Agents do not receive it.
- `KIT` — `${CLAUDE_SKILL_DIR}`, the absolute skill directory. Agents receive it as `KIT: <absolute skill dir>` and read `guides/tdd.md` and `axes/*.md` under it.

## 1. Resolve the input

- **Tracker**: read `docs/agents/issue-tracker.md`.
  - Heading `# Issue tracker: GitHub` → `github`.
  - Heading `# Issue tracker: Local Markdown` → `local`.
  - A missing file → stop and report "`docs/agents/issue-tracker.md` is missing: it must exist, headed `# Issue tracker: GitHub` or `# Issue tracker: Local Markdown`".
  - Any other heading → stop and report "`docs/agents/issue-tracker.md` lacks the heading `# Issue tracker: GitHub` or `# Issue tracker: Local Markdown`".
- **Queue**: `$ARGUMENTS` may name several specs, may carry `--merge`, and may end in free-text notes. When it holds more than one spec token, or `--merge`, or any notes, read [`QUEUE.md`](QUEUE.md) now. It sets QUEUE, MERGE and OWNER_NOTES, and selects the spec token that SPEC comes from. Otherwise QUEUE is SPEC alone and MERGE is false.
- **SPEC** comes from `$ARGUMENTS`:
  - `#N` or `N` → `#N`.
  - A `.scratch/<slug>` directory or its `spec.md` → that path.
  - A handoff written by `ticket-implementer` → `sed -n 's/^Spec: *\([^ ]*\).*/\1/p' <file> | head -1`. That line is the only part of the handoff you read. Other handoffs, such as `/handoff` output, carry no `Spec:` line: stop and tell the user to run `/run-spec #N` or `/run-spec .scratch/<slug>`. Never infer SPEC from a title, filename, or body. A later reply like "go" or "create a branch" is not a SPEC.
  - Empty → stop and report.
- **Local mode**: `git ls-files --error-unmatch <spec-dir>/issues` must succeed. If the tickets are not committed, worktrees cannot see them: stop and report.
- **Wave size** `P`: the number on a `max-parallel: <N>` line of `docs/agents/run-spec.md`, when that file has one; otherwise 3. The tickets of a wave build, run their Scoped tests, typecheck and lint, and probe their criteria on this one machine, while the whole suite waits for the Suite gate. A repo whose Scoped tests or probes are heavy (Docker, containers, long integration runs) sets it lower there, so parallel tickets cannot starve the machine; a machine with room raises it there.
- **Check commands** `TYPECHECK`, `LINT` and `TEST`: for each of `typecheck`, `lint` and `test`, the command on the first line of `$MAIN/docs/agents/run-spec.md` that starts with `<key>:`, with the line's `\r` and surrounding spaces dropped, or `none` when the file is missing, no line starts so, or the command is empty. The same parser reads the suite declarations `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` from the optional `test-each:`, `test-minutes:` and repeatable `wraps-test: <wrapper> => <remainder>` lines, each `none` when not declared. This prints their lines, one `WRAPS_TEST` line per declaration:

  ```
  READINESS --repo $MAIN --check-commands
  ```

  Every prompt to `ticket-implementer`, `wave-integrator`, `acceptance-verifier` and `review-fixer` carries these lines verbatim, the repair spawns of step 3 and every later spawn included. The agent runs a declared command exactly and derives a `none` one as it does without them. Every prompt to `wave-integrator`, `acceptance-verifier` and `review-fixer` also carries the `TIME_LIMIT` line that `LEDGER time-limit $STATE` prints right before that spawn: the floor of any time limit on a whole-suite command.
- **App recipe** `APP_RECIPE`: the one line this command prints, `APP_RECIPE: <repo-relative path>` or `APP_RECIPE: none`:

  ```
  READINESS --repo $MAIN --app-recipe
  ```

  Every prompt to `ticket-implementer` and `acceptance-verifier` carries that line verbatim, a resume, a respawn, a closing acceptance and every later spawn included. When the command fails, the line is `APP_RECIPE: none`. The command is the only discovery: neither you nor any agent searches for a recipe.

Done when TRACKER, SPEC, P, the Check commands and APP_RECIPE are set.

## 2. Resolve the branch

1. If `git rev-parse -q --verify MERGE_HEAD` succeeds (a crash left a merge half-done), run `git merge --abort`.
2. Get `slug`: run ORACLE with `--work-branch HEAD --failures-dir /dev/null`.
3. Keep Claude Code's own worktree folder out of `git status`: `git check-ignore -q .claude/worktrees/ || echo '.claude/worktrees/' >> "$GITDIR/info/exclude"`. When `git status --porcelain` is not empty and `$STATE/main-owner` exists, the dirty paths are the partial work of the MAIN-side agent it names, which died: run `git stash push -u -m "run-spec: abandoned <agent> work"` and append `stashed abandoned <agent> work` to `$STATE/learnings.md`. Keep `main-owner`: step 3 re-runs its agent. Then `git status --porcelain` must be empty. If not, stop and report the dirty paths. Never stash in any other case: that is the user's work.
4. If the current branch is DEFAULT:
   - `spec/<slug>` exists → `git switch spec/<slug>` (resume).
   - Otherwise → `git switch -c spec/<slug>`.
5. On any other branch, stay.

`WORK` = the branch you end on. Then `mkdir -p $STATE/wt $STATE/handoffs $STATE/reports $STATE/running`, and run `RUNLOG reverts`: it marks the Run metrics records of earlier runs whose pull request was reverted on DEFAULT. Print the line it prints, when it prints one. A failure of `RUNLOG` never stops the run: print its error line and go on.

Then run `READINESS --repo $MAIN --spec <SPEC> > $STATE/readiness.md`, and print the first line of that file with `head -n 1 $STATE/readiness.md`. That is the run's one readiness line, printed before wave 01. The report stays in `$STATE/readiness.md` for step 7. A readiness failure never stops the run: print its error line and go on.

Done when on WORK with a clean tree.

## 3. Recover (resume after a crash or a halt)

Every start runs this step, and so does a mid-run "continue" when no subagent runs: it recovers from git and STATE alone. Run steps 2.1 and 2.3, then `git worktree prune`, `rm -f $STATE/running/*` and `rm -rf $STATE/cut-off`: no agent or watchdog of the run is still running, and each record gets a fresh retry in this invocation.

**Red base.** `NN` = the number of the highest `$STATE/wave-*.md`, when one exists. When `LEDGER outcome $STATE/wave-NN.md` prints `RED` or `CUT_OFF`, and `$STATE/repair-NN.md` is missing or `LEDGER outcome $STATE/repair-NN.md` does not print `GREEN`, a halted wave left WORK red, or unproven after a Cut-off run, and no ticket may branch from it. Spawn `wave-integrator` in repair mode, with `MAIN_REPO`, `WORK_BRANCH`, `WAVE: NN`, `HYGIENE`, `TYPECHECK`, `LINT`, `TEST`, `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration), `TIME_LIMIT` (the line `LEDGER time-limit $STATE` prints right before the spawn), `MERGE` and `DISCARD` both empty, and `CUT_OFF_RETRY` on a Cut-off run's retry. Write its status block verbatim to `$STATE/repair-NN.md`, and route on `LEDGER outcome $STATE/repair-NN.md`.
- `GREEN` → continue below.
- `RED` → halt with its `SUMMARY:` as the reason, and go to step 7.
- `CUT_OFF` → the contract's **Cut-off runs**.

**Suite gate.** The run reached step 6 when `$STATE/suite-final.md` exists, when `$STATE/main-owner` names it, or when any `$STATE/review-*` file exists. When it did, and `$STATE/suite-final.md` is missing, `LEDGER outcome $STATE/suite-final.md` does not print `GREEN`, or it is the record `$STATE/main-owner` names (a re-run of the gate was cut off, and its GREEN file is an older head's), the gate of step 6 did not finish: run items 1 to 4 of step 6's Suite gate now, before the orphans below, with the same keys, without asking `LEDGER suite-gate`. Its item 4 routes the result.

Then run ORACLE and sort each branch matching `WORK--*` into the first class that fits:

- **Merged orphan**: `git merge-base --is-ancestor <branch> WORK` succeeds, and the `Ticket:` trailer of the branch tip (`git log -1 --format='%(trailers:key=Ticket,valueonly)' <branch>`, with `#` stripped) equals `<id>`. An integrator, or 5d's fast-forward, was cut off after merging it. Remove its worktree when the path exists, and `git branch -d <branch>`; item 3 below records it. A branch with no commits of its own fails the trailer test.
- **Failed orphan**: `$STATE/status-<id>.md` reads `STATUS: FAILED`. The implementer returned FAILED and 5c's cleanup was cut off: run 5c's FAILED path, removing the worktree only when its path exists. Its `FAILURE_OUT` is already in STATE.
- **Finished orphan**: the ticket finished but was never integrated. The implementer writes STATUS_OUT as its last file action, so `grep -q '^STATUS: DONE' $STATE/status-<id>.md` marks it.
- **Unfinished orphan**: anything else. When ORACLE does not list `<id>` in `remaining` (it is done or skipped), discard it with 5c's FAILED path (the worktree only when its path exists) and write no attempt. Otherwise its commits and uncommitted edits are kept and resumed. `j` = the count of `$STATE/<id>-resume*.md` files + 1.
  - `j` ≤ 2: write `$STATE/<id>-resume<j>.md` with one line, `interrupted, resumed`. If `$STATE/wt/<id>` is gone, run `git worktree add $STATE/wt/<id> <branch>`; otherwise run `touch $STATE/wt/<id>`, so the watchdog counts the resume as activity. Queue the ticket for resume. A resume is not an attempt: the oracle counts only `-attempt` files.
  - `j` > 2: the ticket keeps getting cut off. Write `$STATE/<id>-attempt<k>.md` with `interrupted after two resumes` (`k` = its oracle `attempts` + 1), then run 5c's FAILED path.

Then, in this order:
1. **Dead MAIN-side agent.** When `$STATE/main-owner` exists, the agent it names never returned, whether or not it left MAIN dirty. Delete the marker, then re-run that agent by its record:
   - `wave-<m>.md`, still missing → when finished orphans remain, item 2 re-runs it. Otherwise spawn `wave-integrator` in repair mode (`WAVE: <m>`, `MERGE` and `DISCARD` empty, and the keys of the red-base spawn), so the suite runs on what it merged, and write its block to `$STATE/wave-<m>.md`. Route it on `LEDGER outcome` as 5d does.
   - `repair-NN.md` → the red-base rule above has re-run it.
   - `suite-final.md` → the Suite gate rule above has re-run it.
   - `triage-<t>.md` → item 4 re-runs it.
   - `review-<r>.md` (a dead verifier) → step 6 runs round `r` again.
   - `review-<r>-fix.md` → the top of step 6 re-runs it.
   - `acceptance-final.md` → step 7's closing acceptance runs again.
   - `user-<k>-fix.md` → item 4 re-runs it.
2. Integrate the finished orphans with steps 5d and 5e, as a wave of their own, using `-` as the worktree of any orphan whose directory is gone.
3. **Unrecorded merges.** The ids the ORACLE run above lists as `done` whose `$STATE/status-<id>.md` reads `STATUS: DONE` and that no `MERGED:` line of a `wave-*.md` names (`#` stripped on both sides) were merged by an agent cut off before its record (a merged orphan, or a gone branch). When there are any, write `$STATE/wave-<n>.md` with `STATUS: GREEN` and `MERGED: <ids> (recovered)`.
4. Spawn `review-fixer` for each `user-<k>.md` without its `user-<k>-fix.md`, with the keys and record of "After the report". Then run owed triage (5e).
5. Run the resume queue in waves of at most P tickets, through steps 5a–5f. In 5a, skip `git worktree add`, the codegraph init and the install (the worktree exists), and set `BASE_SHA` = `git merge-base WORK <branch>`. Each prompt in 5b also carries `RESUME: true`.

Done when WORK is not a red base, no Suite gate is owed, no triage is owed, `$STATE/main-owner` is gone, and `git branch --list 'WORK--*'` is empty.

## 4. Read the frontier

Run ORACLE.
- `ready` and `remaining` both empty → step 6.
- `ready` empty, `remaining` not empty → the remaining tickets wait on a dependency cycle, or on an open ticket outside the run's scope (for example `needs-info` or `ready-for-human`). Tickets behind skipped ones are already marked skipped. Record the ids as **stuck** and go to step 6.
- Otherwise the wave is the first P ids of `ready`, taken in the oracle's order. The limit is deliberate: the tickets of a wave build, test and probe on this one machine. The wave holds only these ids: no id from `remaining` that is not in `ready`, and no id you know from anywhere else.

## 5. Run one wave

A wave takes its number when it starts: `n` = the count of `$STATE/wave-*.md` files + 1, zero-padded to two digits. Step 3's orphan integration, its unrecorded merges, and each resume wave take their own.

**a. Set up each ticket** (`k` = its oracle `attempts` + 1). First run `rm -f $STATE/status-<id>.md $STATE/stalled-<id>`: an earlier attempt's status file or stall marker would hide this run from the watchdog and from step 3.

```
git worktree add $STATE/wt/<id> -b WORK--<id> WORK
```

Then index the new worktree for the implementer, before dispatch. This is the one codegraph step the contract allows, and it is skipped silently when `codegraph` is not installed:

```
command -v codegraph >/dev/null && (cd $STATE/wt/<id> && codegraph init >/dev/null 2>&1 && { git check-ignore -q .codegraph || echo '.codegraph/' >> "$(git rev-parse --git-common-dir)/info/exclude"; })
```

The `info/exclude` line keeps the untracked `.codegraph/` out of `git status` in repos whose `.gitignore` does not already ignore it. A failed init is not a failure of the ticket: the implementer falls back to Grep/Read.

Then install the dependencies a fresh worktree lacks. Offline works because the main checkout already filled the pnpm store; repos without `pnpm-lock.yaml` skip it:

```
[ -f $STATE/wt/<id>/pnpm-lock.yaml ] && (cd $STATE/wt/<id> && pnpm install --frozen-lockfile --offline >/dev/null 2>&1)
```

A failed install is not a failure of the ticket: the implementer installs on its own.

- `BASE_SHA` = `git rev-parse WORK`
- `HANDOFF_OUT` = `$STATE/handoffs/<id>.md`
- `REPORT_OUT` = `$STATE/reports/<id>.md`
- `STATUS_OUT` = `$STATE/status-<id>.md`
- `FAILURE_OUT` = `$STATE/<id>-attempt<k>.md`
- `CONTEXT_HANDOFFS` — each of these absolute paths that exists:
  - `$STATE/handoffs/<b>.md` for each direct blocker `b` (the oracle's `blockers`, `#` stripped)
  - the highest-numbered `$STATE/wave-*.md`
  - every `$STATE/<id>-attempt*.md`
  - if the ticket has no blockers: the newest file in `$STATE/handoffs/` (`ls -t $STATE/handoffs | head -1`)

**b. Dispatch.** Spawn one `ticket-implementer` per ticket, all in one message so they run in parallel. Each prompt is only `KEY: value` lines:
- `TRACKER`, `SPEC`, `SLUG: <slug>`
- `TICKET_ID` (oracle `id`, with `#`), `TICKET_REF` (oracle `ref`)
- `MAIN_REPO`, `WORKTREE`, `BRANCH`, `BASE_SHA`
- `HANDOFF_OUT`, `REPORT_OUT`, `STATUS_OUT`, `FAILURE_OUT`, `CONTEXT_HANDOFFS`
- `KIT`, `HYGIENE`
- `TYPECHECK`, `LINT`, `TEST`, `APP_RECIPE`
- `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration)
- `RESUME: true`, only for a ticket resumed by step 3 or respawned by 5c
- `CUT_OFF_RETRY: <the notice>`, only for 5c's respawn after a Cut-off run

Then start the **watchdog**, unless one runs on this STATE: `bash ${CLAUDE_SKILL_DIR}/watchdog.sh $STATE` with `run_in_background`. A subagent that dies sends no notification, so the watchdog's exit is the only signal. Until this spec's step 7 report in this invocation, keep exactly one running while `$STATE/wt/` holds a worktree or `$STATE/running/` holds a marker: when it exits, handle its line, then start it again while either exists. After that report the user is present, so no watchdog runs: ignore a line from this STATE's watchdog and start none on it. The queue's next spec, and any new `/run-spec`, starts it again. It sleeps one interval before each check and skips a ticket whose `status-<id>.md` exists, except in the first case below.
- `stalled: <id>` when `$STATE/status-<id>.md` exists: every implementer of the wave wrote its status file, but some final notifications never came. Do not resume, probe, or touch `stalled-<id>`. Collect each ticket of the wave whose notification never came from its status file (5c), then integrate (5d). This never counts toward `stalled twice`.
- `stalled: <id>` otherwise (no file change for 120 min, and no process naming the worktree, which mutes a stall only until 360 min): when `$STATE/stalled-<id>` exists, this is the agent's second stall: write `FAILURE_OUT` with `stalled twice` and collect the ticket as FAILED (5c). Otherwise run `touch $STATE/stalled-<id>`, which also mutes the watchdog for that id for 120 min, record the stall in `$STATE/probes.md`, run `ListAgents`, and send the agent the stall probe when it runs and `probes.md` names no earlier probe of it.
- `overdue: <label>` (a `running/` marker untouched for 240 min): run `touch $STATE/running/<label>`, which restarts its deadline, record the event in `$STATE/probes.md`, and run `ListAgents`. An agent that runs gets the stall probe, unless `probes.md` names an earlier probe of it. A stopped or absent agent is respawned once: when its marker already reads `respawned`, run `rm $STATE/running/<label>`, halt with `agent <label> lost`, and go to step 7; a `main-owner` stays for the next `/run-spec`. Otherwise run `echo respawned >> $STATE/running/<label>`, run steps 2.1 and 2.3 when it is a MAIN-side agent, and spawn it again with the same keys.

**c. Collect.** Write each status block verbatim to `$STATE/status-<id>.md`, replacing the copy the implementer wrote there.
- **FAILED**: run `git worktree remove --force $STATE/wt/<id>` and `git branch -D WORK--<id>`. Then stop what the implementer started, from its registry (`container <name>` or `pid <pid> <args>` lines):
  ```
  [ -f $STATE/started-<id> ] && while read -r kind v args; do case $kind in container) docker rm -f "$v" ;; pid) [ "$(ps -o args= -p "$v")" = "$args" ] && kill "$v" ;; esac; done < $STATE/started-<id> >/dev/null 2>&1; rm -f $STATE/started-<id>
  ```
  The failure handoff stays in STATE, so the oracle counts the attempt. After two attempts, the oracle skips the ticket and its dependents.
- **CUT_OFF**: run `LEDGER outcome $STATE/status-<id>.md`.
  - `CUT_OFF`, the ticket's first Cut-off run in this attempt (no `$STATE/cut-off/ticket-<id>-<k>.md`): move the status file there, so the watchdog and step 3 watch the ticket again, append `ticket-<id>-<k> cut off: <notice>` to `$STATE/learnings.md`, and run `touch $STATE/wt/<id>`. Respawn `ticket-implementer` with the ticket's 5b keys plus `RESUME: true` and `CUT_OFF_RETRY: <the notice>`. The respawn does not consume an attempt: no FAILURE_OUT is written.
  - `CUT_OFF` with that file already there: the second Cut-off run counts as a failed attempt. Write FAILURE_OUT with one line, `cut off: <notice>`, then take the FAILED path.
  - `RED`: no known kill notice, or a failing test. Write FAILURE_OUT with one line, `cut off without a known kill notice, or with a failing test`, when it is absent, then take the FAILED path.
- **Missing or malformed status block**: counts as FAILED. If FAILURE_OUT is absent, write it yourself with one line: `no status returned`.

**d. Integrate** the DONE tickets.
- **Exactly one, and `git merge-base WORK WORK--<id>` equals `git rev-parse WORK`** (WORK has not moved since that ticket's BASE_SHA):
  1. `git merge --ff-only WORK--<id>`.
  2. Remove its worktree and branch.
  3. Write `$STATE/wave-<n>.md` containing `STATUS: GREEN`, `MERGED: <id> (fast-forward)`.
- **Two or more, or one whose base WORK has moved past** (a resumed ticket, after step 3 integrated other orphans): spawn `wave-integrator` with:
  - `MAIN_REPO`, `WORK_BRANCH`, `WAVE: <n>`, `HYGIENE`, `TYPECHECK`, `LINT`, `TEST`
  - `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration), and `TIME_LIMIT` (the line `LEDGER time-limit $STATE` prints right before the spawn)
  - `CUT_OFF_RETRY` on a Cut-off run's retry
  - `MERGE` — one line per ticket, in ticket order: `<id> WORK--<id> $STATE/wt/<id> $STATE/handoffs/<id>.md`
  - `DISCARD` — empty

  Write its status block verbatim to `$STATE/wave-<n>.md`.
- **`MERGE_FAILED` ids** (each with `#` stripped): write `$STATE/<id>-attempt<k>.md` with the integrator's one-line reason. The attempt counts, and the ticket reruns on the new base.
- Route the integrator's record on `LEDGER outcome $STATE/wave-<n>.md`. **`RED`** → **halt**. Record the reason, skip step 6, and go to step 7. The next `/run-spec` repairs WORK in step 3 before any wave starts. **`CUT_OFF`** → the contract's **Cut-off runs**; a wave halted on its second Cut-off run is repaired the same way.

**e. Triage follow-ups.** Skip on a halt.
- `FOLLOWUPS` = the `$STATE/status-<id>.md` paths whose `FOLLOWUPS:` line is not `none`, one per id on the `MERGED:` line of `$STATE/wave-<n>.md`: strip each id's `#`, and skip a parenthesized note such as `(fast-forward)`. Leave out FAILED and MERGE_FAILED tickets: their branch is gone, so their follow-ups describe code that is not on WORK. Step 7 still lists their links.
- Triage runs here, after integration, never right after collect. In local mode a follow-up file reaches WORK only when its ticket merges, and the triager commits to WORK, which needs the clean tree that integration leaves.
- `t` = the count of `$STATE/triage-*.in` files + 1. Skip when FOLLOWUPS is empty. Every new follow-up is triaged, and every in-scope `ready-for-agent` follow-up is attached, whatever `t` is: only the triager's scope judgment ends a chain of attached tickets that file follow-ups of their own. Step 7 reports `LEDGER triage-totals` so the owner sees a chain that runs long, and `LEDGER untriaged` for every link left out.
- Write `$STATE/triage-<t>.in`: the FOLLOWUPS paths, one per line, then `SOURCE: wave-<n>` (`SOURCE: review-<r>-fix` from step 6, `SOURCE: user-<k>-fix` after the report).
- Spawn `followup-triager` with `TRACKER`, `SPEC`, `SLUG: <slug>`, `MAIN_REPO`, `WORK_BRANCH`, `ROUND: <t>`, `FOLLOWUPS` (the paths of `triage-<t>.in`, one per line), and `ORACLE` (the full command, expanded). Write its status block verbatim to `$STATE/triage-<t>.md`, and print `triage <t>: attached <ATTACHED>`.
- `STATUS: RED` from the triager is not a halt: the follow-ups stay out of the run, and step 7 reports them.
- **Owed triage**, run by step 3 and at the top of step 6: a `triage-<t>.in` without its `triage-<t>.md` is spawned again from that file, with the same `t`. A `wave-<n>.md` that reads `STATUS: GREEN`, or `STATUS: RED` or `STATUS: CUT_OFF` with a `repair-<n>.md` that reads `STATUS: GREEN`, or a `review-<r>-fix.md` or `user-<k>-fix.md` with `follow-up` lines, whose FOLLOWUPS list is not empty and whose source no `.in` names on its `SOURCE:` line, gets this step now.

**f. Check** that `git worktree list` shows nothing under `$STATE/wt/`. Then go back to step 4. ORACLE now lists the attached follow-ups as tickets of the spec, and they run in the next waves like any other ticket.

## 6. Final review

**Suite gate.** The branch that ships has run the whole suite on its final code. Run `LEDGER suite-gate $STATE $(git rev-parse WORK)`. `skip:` → skip the gate. `run:` → run it first, before `r` is computed and before any reviewer is spawned. Every pass through the top of step 6 asks again, so tickets merged after a round make the gate run again:
1. Write an empty `$STATE/running/suite-final` and `$STATE/main-owner` with the line `wave-integrator $STATE/suite-final.md`: the integrator writes in the main checkout.
2. Spawn `wave-integrator` in repair mode, with `MAIN_REPO`, `WORK_BRANCH`, `WAVE: final`, `HYGIENE`, `TYPECHECK`, `LINT`, `TEST`, `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration), `TIME_LIMIT` (the line `LEDGER time-limit $STATE` prints right before the spawn), `MERGE` and `DISCARD` both empty, and `CUT_OFF_RETRY` on a Cut-off run's retry. It runs the whole suite over WORK and fixes what it finds red.
3. Write its status block verbatim to `$STATE/suite-final.md`, then append the line `HEAD: $(git rev-parse WORK)`, and print `suite gate: <STATUS>`.
4. Route on `LEDGER outcome $STATE/suite-final.md`. `GREEN` → continue below: round 1 reviews the branch after the gate's fixes. `RED` → halt with its `SUMMARY:` as the reason, skip the review, and go to step 7. `CUT_OFF` → the contract's **Cut-off runs**: its retry writes `suite-final.md` again by items 3 and 4, and a second Cut-off run halts and skips the review.

Six axes review the branch, and every section ends in a `COUNT:` line:

| Axis | Run by | Brief | Its `COUNT:` counts toward |
|---|---|---|---|
| Acceptance | `acceptance-verifier` | its own agent file | blocking: FAIL and scope creep. UNVERIFIED and DEFERRED count toward nothing |
| Standards | `ticket-reviewer` | `axes/standards.md` | `COUNT: <p> proven, <u> unproven`. Blocking: proven. Advisory: unproven |
| Security | `ticket-reviewer` | `axes/security.md` | blocking: HIGH and MEDIUM. Advisory: `needs-human` |
| UX/AIX | `ticket-reviewer`, behind its gate | `axes/ux-aix.md` | advisory |
| Design | `ticket-reviewer` | `axes/design.md` | `COUNT: <p> proven, <u> unproven`. Blocking: proven. Advisory: unproven |
| Hygiene | you, with `HYGIENE` | none | blocking |

A Standards or Design finding is **Proven** when it ends in a `Proof:` field (a rule quote or a command with its decisive output) and **Unproven** otherwise. The **blocking count** sums Acceptance's and Security's first number, Hygiene's number, and the proven count of Standards and of Design. The **advisory count** sums Security's `needs-human`, UX/AIX's number, and the unproven count of Standards and of Design. Only a blocking count starts a round; the fixer handles advisory findings, but they never start a round on their own. `ROUTE` reads these sums from the report; you never add them yourself.

Round 1 reviews the whole branch. Rounds 2 and 3 are **verification rounds**: the code-reading axes review only the commits since the previous fixer started, which no review has read yet. Acceptance re-runs every criterion and Hygiene re-checks the whole branch every round. No final-review axis reads round 3's own fixes or the tickets round 3's triage attaches, and no code-reading axis reads an advisory-only round's fixes unless its triage attaches tickets. Each fixer runs the hygiene gate over its own `BASE`, each attached ticket gets its per-ticket review, and step 7's closing acceptance executes every criterion on the final WORK. Step 7 lists every ticket and fix commit that no code-reading axis read as a `capped:` line under **Not verified**.

`r` = the count of `$STATE/review-<N>.md` reports, not counting `review-<N>-fix.md`, + 1. When `r` ≥ 2, run `ROUTE $STATE/review-<r-1>.md` now: its `blocking:`, `advisory:` and `route:` lines are the counts below, and an exit 2 halts the run as item 3 says. First, finish what a cut-off run left:
- `review-<r-1>.md` has a blocking or advisory count above zero (its `route:` is not `clean`) but no `review-<r-1>-fix.md`: its fixer was cut off. Run item 5 for round `r-1`.
- Then run owed triage (5e). When it attaches tickets, go to step 4.

Go to step 7 when:
- `r` > 3, or
- `r` ≥ 2 and `git rev-list --count $(cat $STATE/review-<r-1>-base)..WORK` is 0, because the previous fixer committed nothing and no ticket merged since, or
- `review-<r-1>.md` has a blocking count of zero, and either its `route:` is `clean`, or it has a `review-<r-1>-fix.md` (an advisory-only round whose fixer already ran) and `git log $(cat $STATE/review-<r-1>-base)..WORK --format='%(trailers:key=Ticket,valueonly)'` prints nothing (no ticket that its triage attached has merged since). This makes a resume after a clean or advisory-only round go straight on.

1. **Prepare.** Give every reviewer its answers up front, so none of them asks:
   - `F`: round 1, `$(git merge-base WORK origin/DEFAULT)`, or `DEFAULT` with no remote. Rounds 2 and 3, `$(cat $STATE/review-<r-1>-base)`.
   - `VERIFY_ONLY`, rounds 2 and 3 only: `commits $(cat $STATE/review-<r-1>-base)..WORK; findings $STATE/review-<r-1>.md; fixes $STATE/review-<r-1>-fix.md`.
   - `KNOWN_DISMISSALS`: the `dismissed` and `unproven` lines of every `$STATE/review-*-fix.md` and `$STATE/user-*-fix.md`, inline, or `none`.
   - **UX/AIX gate**: run `git diff --name-only F...WORK | grep -E -q -f <(grep -v '^[[:space:]]*$' ${CLAUDE_SKILL_DIR}/axes/ux-aix.triggers)`. It succeeds when the diff touches a UI or agent-surface file. When it fails, do not spawn the UX/AIX reviewer; its section is `skipped: no UI or agent-surface files` and `COUNT: 0`.
   - `TICKETS`: the `ref` of every ticket the last ORACLE run lists with `done: true` and `in_scope: true`, space-separated.
   - `NOT_DONE`: the `id` of every ticket the last ORACLE run lists with `done: false` (skipped, stuck, or out of scope), space-separated, or `none`.
   - `git rev-parse WORK > $STATE/review-<r>-head`: the head this round's reviewers read, which `LEDGER capped` counts from.
   - `mkdir -p $STATE/verify-<r> $STATE/review-<r>-sections`, `rm -f $STATE/review-<r>-sections/*.md`, so a section file a cut-off run left is never read as this run's, and `rm -f $STATE/acceptance-final.md`: this round's Acceptance supersedes an earlier closing one.
   - `SUITE`, built right before the spawn from the Suite gate's rule for the current WORK: `g=$(LEDGER suite-gate $STATE $(git rev-parse WORK) 2>/dev/null); case $g in skip:*) echo "SUITE: $g" ;; *) echo "SUITE: none" ;; esac`. Pass the line it prints verbatim: `SUITE: skip: <file> GREEN at <sha>`, with ` in <n> s` when the record has a `DURATION:` line, names the GREEN whole-suite record that covers WORK, and `SUITE: none` says none does. No other record is ever named.
2. **Spawn** every reviewer in one message, so they run in parallel. Each prompt is only `KEY: value` lines:
   - `acceptance-verifier`: `REPO: MAIN`, `SPEC`, `TICKETS`, `ROUND: <r>`, `F`, `OUT_DIR: $STATE/verify-<r>/`, `PREVIOUS: $STATE/verify-<r-1>/` (`none` in round 1), `SLUG: <slug>`, `KNOWN_DISMISSALS`, `NOT_DONE`, `TYPECHECK`, `LINT`, `TEST`, `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration), `TIME_LIMIT` (the line `LEDGER time-limit $STATE` prints right before the spawn), `APP_RECIPE`, `SUITE`, `SECTION_OUT: $STATE/review-<r>-sections/acceptance.md`.
   - `ticket-reviewer`, one per axis (Standards, Security, Design, and UX/AIX when its gate passed): `AXIS`, `AXIS_BRIEF` (the absolute path of `${CLAUDE_SKILL_DIR}/axes/standards.md`, `security.md`, `ux-aix.md` or `design.md`), `REPO: MAIN`, `DIFF: git diff F...WORK`, `COMMITS: git log F..WORK --oneline`, `SPEC`, `SCOPE: branch`, `ROUND: <r>`, `KNOWN_DISMISSALS`, `SECTION_OUT: $STATE/review-<r>-sections/<axis>.md` (`<axis>` is `standards`, `security`, `uxaix` or `design`), plus `VERIFY_ONLY` in rounds 2 and 3, and for Standards `ALLOWED` (the paths Hygiene's `--allow` below takes, or `none`).

   Then run **Hygiene** over the whole branch: `HYGIENE <round 1's F> WORK 2>&1`, adding `--allow <path>` for every path other than `none` on an `ALLOWED:` line of `$STATE/status-*.md`, `wave-*.md`, `repair-*.md`, `review-*-fix.md` and `user-*-fix.md`. Its section is `## Hygiene`, then each line it printed as `- <line>` (`- none` when it exits 0), then `COUNT: <lines printed>`.
3. **Record.** Build the report in `$STATE/review-<r>.partial`: truncate it when the round's agents are spawned (`: > $STATE/review-<r>.partial`), write the `## Hygiene` section and any `## UX/AIX` skipped line then, and append each other section as its agent returns. Each agent writes its section to its `SECTION_OUT` file: when that file exists and is not empty, append it with `{ cat <its SECTION_OUT>; echo; } >> $STATE/review-<r>.partial`, and never retype it. Only when the file is missing or empty, append the section from the agent's message verbatim (`cat >> $STATE/review-<r>.partial <<'EOF'`). Once the Acceptance section is in, remove the temp directories the verifier made outside the repository: `[ -f $STATE/verify-<r>/tmpdirs ] && while read -r d; do case $d in */<slug>-verify-*) rm -rf -- "$d" ;; esac; done < $STATE/verify-<r>/tmpdirs; rm -f $STATE/verify-<r>/tmpdirs`. When all six sections are in, `mv $STATE/review-<r>.partial $STATE/review-<r>.md`: a round's report exists only once complete, and no temporary file needs removing. Then run `ROUTE $STATE/review-<r>.md`. When it exits 2, halt with its stderr line as the reason and go to step 7. Otherwise print `review <r>: ` and the text after `counts: ` of its first line, such as `Acceptance 0/0, Standards 0 proven/2 unproven, Security 0, UX/AIX skipped, Design 1 proven/0 unproven, Hygiene 0`. Never summarise, triage, or discuss individual findings; triaging them is the fixer's job.
4. **Route** by the `route:` line `ROUTE` printed for the round:
   - `clean` (blocking and advisory both zero) → go to step 7.
   - `advisory-only` (blocking zero, advisory above zero) → run item 5 once, and item 6's triage if it applies. Then go to step 7 without a new round, unless item 6's triage attached tickets: then item 6's route back to step 4 applies.
   - `blocking` → item 5.
5. **Fix.** Run `[ -f $STATE/review-<r>-base ] || git rev-parse WORK > $STATE/review-<r>-base`, which keeps the base of a fixer that was cut off, so the next verification round still reads its commits. Spawn `review-fixer` with `MAIN_REPO`, `WORK_BRANCH`, `SPEC`, `SLUG: <slug>`, `ROUND: <r>`, `BASE: $(cat $STATE/review-<r>-base)`, `FINDINGS: $STATE/review-<r>.md`, `FINDING_IDS` (the lines `FIXCHECK ids $STATE/review-<r>.md` prints, on lines of their own after the key; when it exits 1, pass them all the same), `KIT`, `HYGIENE`, `TYPECHECK`, `LINT`, `TEST`, `TEST_EACH`, `TEST_MINUTES` and `WRAPS_TEST` (one line per declaration), `TIME_LIMIT` (the line `LEDGER time-limit $STATE` prints right before the spawn), and `CUT_OFF_RETRY` on a Cut-off run's retry, and write its status block verbatim to `$STATE/review-<r>-fix.md`, then append the line `HEAD: $(git rev-parse WORK)`: the fixer ran the whole suite on that head. When `LEDGER outcome $STATE/review-<r>-fix.md` prints `CUT_OFF`, apply the contract's **Cut-off runs** instead of the check below: its retry writes the record again by this item. Right after writing the record, run `FIXCHECK check-fix $STATE/review-<r>.md $STATE/review-<r>-fix.md`. When it exits 1, send the fixer one correction message with its lines verbatim, asking for the whole status block again with no code change, rewrite the record from the reply with its `HEAD:` line, and run the check again. A second mismatch, or a fixer that is gone, gets no further message: append the line `CHECK-FIX: mismatch` to the record, append `review-<r>-fix: fix block does not match its report` and the check's lines to `$STATE/learnings.md`, and go on. With that line, `RUNLOG findings` skips in step 7 every axis the check rejects.
6. If `review-<r>-fix.md` has `follow-up` lines, run step 5e's triage with `FOLLOWUPS: $STATE/review-<r>-fix.md` and `SOURCE: review-<r>-fix` (same `t`). When its `ATTACHED:` is not `none`, go back to step 4. The attached tickets run in new waves. The next pass through step 6 runs the Suite gate again and reviews them as round `r` + 1, from `review-<r>-base`; after round 3 it goes to step 7, whose closing acceptance executes their criteria and whose PR body lists them as `capped:`. This holds after an advisory-only round too.
7. Otherwise, return to the top of step 6 for the next round.

The **remaining findings** are the lines of the last `review-<N>-fix.md` that are not `fixed`, including every `needs-human` line, that fixer's status when `LEDGER outcome` of its record prints `RED` (never a cut-off fixer, whose record prints `CUT_OFF`), and the FAIL and UNVERIFIED lines of the newest Acceptance (step 7). A DEFERRED line is never a finding: step 7 resolves it.

Done when a review is clean, or a stop condition above holds after the last fixer and its triage have returned, or the Suite gate halted the run.

## 7. Publish and report

**Closing acceptance.** Skip it on a halt, except when step 7 runs again after a GREEN `user-<k>` fix: that run always runs it, because the halt reason belongs to the earlier report. The **newest Acceptance** is `$STATE/acceptance-final.md` when it exists, else the `## Acceptance` section of the last `review-<N>.md`. Its `HEAD:` line names the WORK it ran on. Run the closing acceptance when that line (`sed -n 's/^HEAD: *//p' <its file>`) differs from `git rev-parse --short=7 WORK`, a missing line included, or when the newest fix file (`ls -t $STATE/review-*-fix.md $STATE/user-*-fix.md 2>/dev/null | head -1`) dismisses an Acceptance finding, scope creep included (`grep -q '^- A[0-9]* dismissed'`) and is newer than the newest Acceptance's file (`[ <fix file> -nt <its file> ]`). Each closing run has its own directory, `$STATE/verify-final-<m>/`: `c` = the count of `$STATE/verify-final-*/` directories, and `m` = `c` when `[ $STATE/verify-final-<c> -nt $STATE/acceptance-final.md ]` succeeds (that run was cut off before its section was written, or a later round removed its section; the new run reuses its directory and stops what it left), else `c` + 1. Run ORACLE, recompute step 6 item 1's `TICKETS`, `NOT_DONE` and `KNOWN_DISMISSALS` from it and from STATE, build `SUITE` again with step 6 item 1's `LEDGER suite-gate` command on the final WORK, never reusing a round's line, run `mkdir -p $STATE/verify-final-<m>` and `rm -f $STATE/verify-final-<m>/section.md`, and spawn `acceptance-verifier` with step 6 item 2's keys, but `ROUND: final`, `OUT_DIR: $STATE/verify-final-<m>/`, `SECTION_OUT: $STATE/verify-final-<m>/section.md`, round 1's `F`, and `PREVIOUS:` the newest Acceptance's directory: `$STATE/verify-final-<m-1>/` when `acceptance-final.md` exists, else `$STATE/verify-<N>/` for the last `review-<N>.md`, else `none`. When it returns, `cp $STATE/verify-final-<m>/section.md $STATE/acceptance-final.md` if that file exists and is not empty, and never retype it; only when it is missing or empty, write the section from the agent's message verbatim to `$STATE/acceptance-final.md`. In both cases, remove its temp directories as step 6 item 3 does, reading `$STATE/verify-final-<m>/tmpdirs`. Either way the new section replaces any earlier closing section, so `acceptance-final.md` holds the newest Acceptance, and print `acceptance final: <fail>/<unverified>`. A FAIL there is not delivered: the PR body lists it, it holds `--merge`, and it starts no round.

Run ORACLE (a closing acceptance's run serves). The **merged tickets** are those it lists with `done: true` whose `$STATE/status-<id>.md` reads `STATUS: DONE`. Write the PR body to `$STATE/pr-body.md`, built from STATE, in this order:
- `## Summary`: per merged ticket, from `status-<id>.md`, `Closes #N` (GitHub tracker only), its SUMMARY and its `REPORT:` link. Replace every path the `RENAMED:` lines of `wave-*.md` renamed for that ticket with its new path. Then the output of `git diff --stat F...WORK`, with round 1's `F`, in a code block.
- `## Evidence`: first the line `LEDGER suite-line $STATE $(git rev-parse WORK)` prints, verbatim. Then the newest Acceptance, verbatim, so each criterion keeps its verdict and command, its `needs:` when UNVERIFIED, and the `screenshot:` local path the verifier listed next to it. No image is uploaded or linked: the path alone is the record. Then the line `**Not verified**`, exactly, followed by its UNVERIFIED lines, the rendered checks UX/AIX deferred (`grep -h '^deferred-to-build:' $STATE/review-*.md | grep -v ': none$' | sort -u`), and the lines of `LEDGER capped $STATE $(git rev-parse WORK)` and `LEDGER untriaged $STATE`, verbatim, or `none`.
- `## Criterion artifacts`, only when the newest Acceptance has a `[DEFERRED]` line: the line `<!-- run-spec:criterion-artifacts -->`, then for each DEFERRED line a `### <path>` heading and the content of the file it names, written from the command's output and never retyped: `git show WORK:<path>` for a repo-relative path, `cat <path>` for a path under `$STATE`. Content over 40 lines goes inside `<details><summary><path></summary>`, a blank line, the content, `</details>`. Then the line `<!-- run-spec:criterion-artifacts-end -->`. A link to a ticket report never counts as content in the pull request: the content itself goes here. The DEFERRED lines stay in the Evidence's Acceptance until `LEDGER pr-deferred` below resolves them.
- `## Unproven findings`: every `unproven` line of the fixers' status blocks (`grep -h -E '^- [A-Z]+[0-9]+ unproven ' $STATE/review-*-fix.md $STATE/user-*-fix.md 2>/dev/null`), verbatim, or `none`. The owner judges them: they never blocked a round.
- `## Merge Danger`: `**Door:** one-way` with `<id>: <why>` for each merged ticket whose `DOOR:` is one-way, else `**Door:** two-way`. Then `**Blast Radius:**` with `<id>: <BLAST>` per merged ticket.
- `## Readiness`: `$STATE/readiness.md` verbatim, or `not run` when that file is missing or empty.
- FOLLOWUPS links from every `status-*.md`, `review-*-fix.md` and `user-*-fix.md`
- triage results: the line `LEDGER triage-totals $STATE` prints, then every `ISSUES:` line of each `triage-*.md`, so each follow-up shows its verdict and whether it was attached
- skipped tickets, each with its failure-handoff path
- stuck ids, if any
- remaining review findings
- halt reason, if any
- one line per owner decision from `owner-*.md` that changed the code, never the messages themselves
- `## Owner requests after the run`: the lines `LEDGER owner-requests $STATE` prints, verbatim, one per `user-<k>` round with its commit range and status, or `none`

Then fit it to GitHub's body limit: `LEDGER pr-fit $STATE $(git rev-parse WORK)`. It never changes `pr-body.md`. It writes `$STATE/pr-body-fitted.md`, the body to publish, and removes the `pr-comment-*.md` files of an earlier run. When the body is over 60,000 bytes, it moves whole `[PASS]` lines of the Acceptance section, from its end, into `$STATE/pr-comment-<n>.md` files, leaves a line counting them in their place, and prints `comments: <files>`. It never moves the `Criterion artifacts` section. When it exits 2 and its stderr names the `Criterion artifacts` section, the artifacts keep the body over the limit: replace every line between the section's two markers with the one line `- over the body limit`, and run `LEDGER pr-fit` again, so `LEDGER pr-deferred` lists each of those criteria under **Not verified**. When it exits 2 otherwise, the body cannot fit even with every PASS line moved: push WORK, but do not create or update the PR and post no comment, and report its stderr line, verbatim, as the halt reason, with the path of `pr-body.md`.

Then check each PR-content criterion against the body to publish: `LEDGER pr-deferred $STATE $(git rev-parse WORK)`. For each `[DEFERRED]` line of the Acceptance in `pr-body.md`, it looks for the content of the file the line names in the Criterion artifacts section of `pr-body-fitted.md`. When the content is there, it rewrites the line in `pr-body.md` as PASS. When it is not, it removes the line and lists the criterion under **Not verified** with the reason. It rewrites the Acceptance `COUNT:` line to `0 deferred`, adding each criterion it listed under **Not verified** to the `unverified` number. It prints one `pass: <path>` or `not verified: <path>: <reason>` line per DEFERRED line, and nothing when there is none. When it printed a line, run `LEDGER pr-fit $STATE $(git rev-parse WORK)` again, so the fitted body carries the rewritten lines. No DEFERRED line reaches the published body. When it exits 2, handle it as `pr-fit`'s exit 2.

With a remote `origin`:
1. `git push -u origin WORK`.
2. Open or update the PR:
   - no PR for WORK yet → `gh pr create --base DEFAULT --head WORK --title "<slug>" --body-file $STATE/pr-body-fitted.md`
   - PR already exists (`gh pr list --head WORK --json number`) → `gh api -X PATCH repos/{owner}/{repo}/pulls/<n> -F body=@$STATE/pr-body-fitted.md`. `gh pr edit` fails on repos that still use Projects classic.
   - Then delete the overflow comments of an earlier step 7, which verified an older HEAD: for each id that `gh api --paginate repos/{owner}/{repo}/issues/<n>/comments --jq '.[] | select(.body | startswith("<!-- run-spec:acceptance-overflow -->")) | .id'` prints, run `gh api -X DELETE repos/{owner}/{repo}/issues/comments/<id>`. Then post each file `pr-fit` named, in order: `gh api repos/{owner}/{repo}/issues/<n>/comments -F body=@$STATE/pr-comment-<i>.md`. Never `gh pr comment`.
3. Merge the PR only when MERGE is true, following `QUEUE.md`. Otherwise never merge it.

Without a remote: skip push and PR, and say so.

Report to the user in their language, as a short list with no recommendations and no questions:
- PR URL or branch, and the number of overflow comments posted, when any
- done / skipped / stuck counts, with ids
- halt reason
- review outcome: rounds run, finding counts, and the UNVERIFIED count, plus the path of the remaining findings (`$STATE/review-*-fix.md`). Do not restate individual findings.
- not reviewed or not triaged: the `capped:` and `untriaged:` lines of the PR body's **Not verified**, and the `triage rounds:` line, verbatim in a code block. Leave the bullet out when there are no `capped:` or `untriaged:` lines.
- unproven findings: the same lines as the PR body's `## Unproven findings`, in a code block, so the owner can judge them. Leave the bullet out when there are none.
- readiness: `$STATE/readiness.md` verbatim in a code block. Leave the bullet out when the file is missing or empty.
- run metrics: the most recent Run metrics records of earlier runs, `tail -n 5 $GITDIR/run-spec/metrics.tsv 2>/dev/null`, verbatim in a code block. Leave the bullet out when it prints nothing.
- follow-up links, split into attached (each also counted above as done, skipped or stuck, or named as waiting for the next `/run-spec`) and left out (with its triage verdict, or `untriaged`), matching each link to the `from` field of an `ISSUES:` line
- learnings: every `LEARNINGS:` line that is not `none` from `status-*.md`, every line of the fix files that carries `learning:` (`grep -sh 'learning:' $STATE/review-*-fix.md $STATE/user-*-fix.md`), plus the paths of `learnings.md` and `probes.md`, when they exist. An older status block without that line counts as `none`.

**Record the run.** After you print that report, run `RUNLOG record --slug <slug> --pr <PR URL, or none> --head $(git rev-parse WORK) --state $STATE --dismissals <d> --unproven <p> --done <x> --skipped <y> --stuck <z>`. `RUNLOG` sums the review numbers from the `COUNT:` lines of every `$STATE/review-<N>.md`; you never read those lines yourself. The other numbers come from your own records:
- `<d>` is the count of `dismissed` lines in `$STATE/review-*-fix.md` and `$STATE/user-*-fix.md`.
- `<p>` is the count of `unproven` lines in `$STATE/review-*-fix.md` and `$STATE/user-*-fix.md`.
- `<x>`, `<y>` and `<z>` are the done, skipped and stuck counts the report states.

Then run `RUNLOG findings --state $STATE --head $(git rev-parse WORK)`: it reads the review reports and fix blocks itself, so you read none of them. Print each line it prints.

Step 7 runs once per report, so a step 7 that runs again after a GREEN `user-<k>` fix appends a second record with the new head, and its `RUNLOG findings` appends only that fix's lines. A failure of `RUNLOG` never fails the run: print its error line and go on, and run the other `RUNLOG` command of this step all the same.

When QUEUE holds another spec, continue with `QUEUE.md`. Otherwise the skill ends here, and later turns fall under the contract's "After the report" rule.

Done when every ticket from the last ORACLE run appears in the report as done, skipped, stuck, or (attached after the report) waiting.
