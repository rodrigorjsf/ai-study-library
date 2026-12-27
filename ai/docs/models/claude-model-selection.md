# Claude models: benchmarks, and which model and effort fit which job

> **Updated 2026-12-27** for Claude Opus 5.6 and Sonnet 5.6 (both released 2026-12-21). Also covers Haiku 5.5 and Fable 5.2, which are still current, with the 5.5 Opus and Sonnet for comparison. First compiled 2026-10-11 for the 5.5 models; that version is in git history as `claude-5-5-model-selection.md`.
>
> **Where the numbers come from.** Nothing here was measured by us.
> - `[card]`: the Opus 5.6 and Sonnet 5.6 system card (2026-12-21), text extracted from the PDF.
> - `[doc]`: official docs at `platform.claude.com/docs` and `code.claude.com/docs`, and the launch page on `anthropic.com`.
> - `[3p]`: third parties, namely Cursor's CursorBench and Artificial Analysis (AA), read from their own pages on 2026-12-27.
> - `[analysis]`: my inference from the above.
>
> Links are in [Sources](#9-sources).

## 1. The short answer

| If the job is… | Start with | Move when |
|---|---|---|
| Anything that needs judgement, and most agent work | **Opus 5.6 `medium`** | Down to `low` as soon as your checks still pass. Up to `high` for hard work. |
| Well-specified coding where cost dominates | **Sonnet 5.6 `medium`** | Up to `high`. Past that, switch to Opus `low` instead of Sonnet `xhigh`. |
| High-volume, narrow, checkable work with prompts under 100K tokens | **Haiku 5.5 `medium`** (`low` for simple requests) | If it needs `xhigh`, switch to Sonnet 5.6 `low`. |
| A task Opus 5.6 `xhigh` still fails | Test **Fable 5.2 `high`** | Keep it only for a gain you measured. |
| Finished documents where polish matters more than cost | **Opus 5.6 `medium`**, then compare **Opus 5.5 `xhigh`** | Opus 5.5 rates higher from `xhigh` up; below that, 5.6 is level or ahead. |

Three things changed since the 5.5 models:

1. **Opus 5.6 barely gains from more effort on coding.** `low` scores within about 3 points of `xhigh` at about half the cost. Finished documents are different: they still improve with effort.
2. **Sonnet `xhigh` is no longer the default choice for tickets.** Opus 5.6 `low` scores higher and costs less.
3. **5.6 is not better at everything.** On two rankings of professional deliverables, Opus 5.6 falls below Opus 5.5 at `xhigh` and `max`, although it leads at `medium`.

```mermaid
flowchart LR
    Q([a task]) --> A{narrow, checkable,<br/>prompt under 100K?}
    A -- yes --> H[Haiku 5.5<br/>medium]
    A -- no --> B{well specified, and<br/>cost dominates?}
    B -- yes --> S[Sonnet 5.6<br/>medium, then high]
    B -- no --> O[Opus 5.6<br/>medium]
    H -. "needs xhigh" .-> SL[Sonnet 5.6<br/>low]
    S -. "needs xhigh" .-> OL[Opus 5.6<br/>low]
    O -. "checks still pass" .-> OL
    O -. "hard work" .-> OX[Opus 5.6<br/>high]
    OX -. "measured gain only" .-> F[Fable 5.2 high,<br/>or Opus 5.6 max]

    classDef o fill:#efe6ff,stroke:#7a3fd1,color:#2d0f66
    classDef s fill:#e8f1ff,stroke:#2f6fde,color:#0b2a66
    classDef h fill:#e2f7e6,stroke:#2e9e4f,color:#0e4a20
    classDef f fill:#fff4d6,stroke:#c98a00,color:#5a3d00
    class O,OL,OX o
    class S,SL s
    class H h
    class F f
```

**Why effort is part of the choice.** Every current model takes an effort setting: `low`, `medium`, `high`, `xhigh` or `max`. It controls how much the model thinks and how many tokens it spends. Headline benchmark tables are mostly measured at `max`, which few people run, while the defaults are much lower. So the useful question is which model at which effort, at what cost per finished task.

**Retest after an upgrade.** The levels are calibrated differently from 5.5: "A level doesn't produce the same amount of thinking as on Claude Opus 5.5" `[doc]`. A setting tuned on 5.5 does not carry over.

## 2. Price and limits

`[doc]` First-party API rates per million tokens.

| | Input | Output | Cache read | Context / max output | Default effort (API) | Released |
|---|---|---|---|---|---|---|
| **Fable 5.2** | $8.00 | $40.00 | $0.20 | 1M / 128K | high | 2026-11-09 |
| **Opus 5.6** | $4.00 | $20.00 | $0.20 | 1M / 128K | medium | 2026-12-21 |
| **Sonnet 5.6** | $2.00 | $10.00 | $0.10 | 1M / 128K | **medium** (5.5 was `high`) | 2026-12-21 |
| **Haiku 5.5**, prompt ≤100K | $0.10 | $0.50 | $0.01 | 1M / 128K | medium | 2026-10-07 |
| **Haiku 5.5**, prompt >100K | $0.50 | $2.50 | $0.05 | same | same | same |

Things the table hides:

- **Opus and Sonnet kept their 5.5 prices, but cost per task moved.** On the AA index both cost less per task than 5.5 at `medium`. In Claude Code, Sonnet 5.6 costs about 10% more than 5.5 at default levels, because it pulls more into its context `[doc]`.
- **Haiku has a price cliff.** Above 100K prompt tokens the whole request is repriced at 5×. Cached tokens count toward the 100K.
- **Opus 5.6 and Fable 5.2 need 30-day data retention** unless your organisation is eligible or authorised for zero data retention on them. If it is not, use Opus 5.5.
- **Fast mode** (up to 2.5× speed at 2× price) is on Fable 5.2 and Opus 5.5. For Opus 5.6 it is only on Google Cloud so far.
- **The Batch API takes 50% off** for work nobody is waiting on.

## 3. Headline benchmarks

`[card]` Table 8.1.A (p.218–219), plus the sections on ProgramBench (8.10.1), Chartography (8.13.1), BenchCAD (8.13.2) and OSWorld (8.13.3). Highest effort setting unless marked `(xh)` for `xhigh`. The Opus and Sonnet 5.6 runs had safeguards on unless noted.

| Benchmark | What it measures | Opus 5.6 | Sonnet 5.6 | Opus 5.5 | Sonnet 5.5 | Fable 5.2 |
|---|---|---|---|---|---|---|
| FrontierCode 2.0 | Agentic coding | **57.6** (xh) | 52.1 (xh) | 47.3 | 42.2 | 50.2 (xh) |
| Terminal-Bench 4.1 | Terminal work | **73.0** | 67.9 | 69.2 | 68.8 | 68.0 |
| Terminal-Bench-Science 0.1 | Scientific terminal workflows | **79.3** | 74.9 | 58.7 | 59.9 | 74.6 |
| ProgramBench | Long-context programming | 78.6 | 80.5 | **91.2** | 79.7 | 85.6 |
| AutomationBench 1.5 | Business workflows | **63** | 50 | 27 | 35 | 45 |
| OSWorld 2.1 offline, partial / strict | Computer use | **89.9 / 57.6** | 89.1 / 56.1 | 87.2 / 54.1 | 84.0 / 48.8 | 89.6 / 56.3 |
| HLE-Diamond, no tools / with tools | Hard knowledge and reasoning | 78.5 / **90.2** | 69.3 / 84.3 | 66.5 / 83.4 | 51.7 / 77.9 | **79.3** / 88.3 |
| Chartography, no tools / with tools | Reading charts | 77.8 / **92.0** | **78.2** / 89.4 | 64.4 / 89.0 | 61.6 / 90.2 | 73.4 / 91.6 |
| BenchCAD, no tools / with tools | CAD from images | **89.5 / 91.4** | 64.5 / 82.0 | 49.0 / 65.3 | 46.8 / 60.9 | 75.4 / 83.5 |
| Harvey LAB 2.0 (Elo) | Legal work | **2219** | 2109 | 2031 | 2029 | 2132 |
| GDPval-AA v2.1 (Elo) | Professional deliverables | 1766 | 1801 | **1866** | 1838 | 1833 |
| AA-Briefcase v1.1 (Elo) | Long knowledge-work projects | 1758 | 1733 | 1789 | **1804** | 1776 |
| AA Intelligence Index v5.1 | Composite | **65** | 59 | 55 | 52 | 62 |

**Against other vendors**, same table: AA index GPT-6.3 Astra 61, Gemini 4 Neon 59; FrontierCode 2.0 Astra 44.1, Neon 46.2 (`high`); Terminal-Bench 4.1 Astra 67.3, Neon 65.2; AutomationBench Neon **71**, ahead of Opus 5.6. Scores for other vendors come from the developer or the benchmark's operator, and setups may differ.

**Reading it** `[analysis]`:

- **Opus 5.6 leads on coding, terminal work, science and legal work.** On computer use, Opus 5.6, Sonnet 5.6 and Fable 5.2 are within a point of each other. Anthropic's own summary of the Sonnet: it is "very similar to Claude Opus 5.5 in capabilities but costs half as much per token" `[card]`.
- **Finished documents went backwards at the top of the range.** At `max`, Opus 5.6 is 100 Elo below Opus 5.5 on GDPval-AA and 31 below on AA-Briefcase. Section 4 shows this reverses at `medium`.
- **ProgramBench measures a harness problem as much as a model.** The harness did not tell the model how much context was left; Opus 5.6 ran out before submitting on 52% of tasks and Sonnet 5.6 on 60%. With a counter of remaining tokens shown, they scored 95.4 and 92.6, against 91.1 for Opus 5.5 `[card]`. For long runs, show the remaining context or compact.
- **Tools still narrow the vision gap.** With a tool, every model here reads charts at 89–92.
- **Do not look for SWE-bench or DeepSWE scores for 5.6.** Anthropic retired both "due to benchmark contamination and memorization issues" `[card]`.
- **Haiku 5.5 has no column in this table.** Its launch numbers are on older benchmark versions; the per-effort sweeps below do include it.

## 4. The numbers that matter: per effort, with cost

### CursorBench 4.1: agentic coding in Cursor

`[3p]` Score and dollars per task. Runs where another model stepped in after a safeguard were not counted: about 5% for Opus 5.6 at `max` and about 3% at its other levels `[card]`.

| Effort | Opus 5.6 | | Sonnet 5.6 | | Haiku 5.5 | | Fable 5.2 | | Opus 5.5 | | Sonnet 5.5 | |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| | score | $ | score | $ | score | $ | score | $ | score | $ | score | $ |
| low | **58.9** | **2.27** | 48.5 | 0.72 | 27.8 | 0.08 | 53.4 | 4.26 | 42.7 | 1.43 | 31.8 | 0.44 |
| medium | 58.6 | 2.56 | **51.1** | **0.92** | 34.2 | 0.17 | 54.2 | 5.01 | 50.0 | 2.85 | 34.3 | 0.63 |
| high | 61.0 | 3.25 | 53.7 | 1.57 | 37.5 | 0.31 | 56.5 | 10.51 | 54.5 | 3.87 | 43.8 | 1.41 |
| xhigh | 60.9 | 4.62 | 57.0 | 2.57 | 45.2 | 0.56 | 58.8 | 17.84 | 56.7 | 6.54 | 49.9 | 3.13 |
| max | 63.9 | 15.62 | 58.9 | 6.24 | 48.4 | 1.14 | 61.3 | 48.11 | 58.1 | 11.88 | 54.4 | 8.63 |

Other vendors on the same board: GPT-6.3 Astra 62.1 at $4.27 (`high`) and 67.7 at $11.36 (`max`), the highest score; Gemini 4 Neon 65.4 at $10.67 (`xhigh`); GPT-6.2 Sol 57.3 at $1.67 (`max`), which undercuts Sonnet 5.6 `xhigh`. Scores are not comparable with CursorBench 4.0, which the 2026-10 version of this report used.

### Artificial Analysis Intelligence Index v5.1.1: general composite

`[3p]` Score, dollars per task, and minutes per task.

| Effort | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 | Fable 5.2 | Opus 5.5 |
|---|---|---|---|---|---|
| low | **59** / $1.44 / 4.4 | 46 / $0.56 / 2.6 | 17 / $0.18 / 3.0 | 51 / $3.74 / 7.0 | 32 / $1.16 / 3.5 |
| medium | **59** / $1.62 / 4.7 | 49 / $0.74 / 3.4 | 22 / $0.46 / 5.3 | 54 / $4.57 / 8.7 | 45 / $2.91 / 7.8 |
| high | 61 / $2.20 / 6.1 | 54 / $1.42 / 5.9 | 26 / $0.84 / 8.0 | 58 / $11.00 / 18.8 | 48 / $4.17 / 10.5 |
| xhigh | 62 / $3.48 / 9.3 | 57 / $2.84 / 10.3 | 31 / $1.33 / 11.3 | 59 / $18.22 / 30.5 | 54 / $7.40 / 18.3 |
| max | 65 / $11.54 / 26.5 | 59 / $7.96 / 21.9 | 34 / $2.28 / 18.2 | 62 / $32.67 / 51.6 | 55 / $12.22 / 27.9 |

Output speed `[3p]`: Opus 5.6 about 117–125 tokens/s, Sonnet 5.6 156–170, Haiku 5.5 221–257.

### Finished documents: GDPval-AA v2.1 and AA-Briefcase v1.1, by effort

`[3p]` Elo, run by Artificial Analysis. Each cell is GDPval-AA / AA-Briefcase.

| Effort | Opus 5.6 | Opus 5.5 | Sonnet 5.6 | Sonnet 5.5 | Fable 5.2 |
|---|---|---|---|---|---|
| medium | **1659 / 1646** | 1597 / 1609 | 1612 / 1496 | 1331 / 1433 | 1595 / 1615 |
| high | 1685 / **1677** | 1709 / 1673 | 1712 / 1604 | 1554 / 1626 | **1719** / 1672 |
| xhigh | 1720 / 1700 | **1848 / 1750** | 1754 / 1665 | 1751 / 1729 | 1762 / 1731 |
| max | 1769 / 1757 | **1866** / 1787 | 1804 / 1731 | 1838 / **1804** | 1833 / 1778 |

At `max` these differ by a few points from the card's figures in section 3, which were taken earlier.

### FrontierCode 2.0: agentic coding in Claude Code

`[card]` and launch page `[doc]`. Not comparable with v1.1 in the previous version.

- **Opus 5.6:** 55.7 to 57.6 at every effort, a spread that may be noise. Cost per task: $1.28 at `low`, $3.12 at `xhigh`, $12.68 at `max` (likely an underestimate, because some attempts are missing). At `medium` it scores 56 against 31 for Opus 5.5, for less money.
- **Sonnet 5.6:** 42.1 at `low` ($0.48), 47 at `medium` ($0.59), 52.1 at `xhigh` ($1.61). `max` costs $3.79. Sonnet 5.5 at `medium` scored 15 for $0.37.
- **Fable 5.2:** its best score, 50.2, cost $14.19 at `xhigh`.

### What the sweeps show

`[analysis]`

1. **Opus 5.6 is nearly flat on coding and on the composite.** On all three, `low` is within about 3 points of `xhigh`. `low` and `medium` are the same score within noise, and `low` is about 11% cheaper on both CursorBench and AA. `medium` stays the recommended start because Anthropic recommends it, and because number-only answers at `low` and `medium` need the prompt fix in section 5.
2. **Opus `high` is the cheap step up.** It adds about 2 points on both sweeps for $0.58–0.69 a task over `medium`. `xhigh` adds nothing on CursorBench and 1 point on AA.
3. **Opus `max` costs about 5× `high` for 3 to 4 points.** Use it to find the ceiling, or where one failure costs more than the run.
4. **Opus 5.6 `low` beats Sonnet 5.6 `xhigh`**: 58.9 at $2.27 against 57.0 at $2.57 on CursorBench, and 59 at $1.44 against 57 at $2.84 on AA. FrontierCode agrees: Opus `low` costs less than Sonnet `xhigh` and scores higher. Sonnet's useful range is `low` to `high`.
5. **Sonnet 5.6 `medium` does the job of Opus 5.5 `medium` at a third of the cost** on CursorBench (51.1 at $0.92 against 50.0 at $2.85). On AA it leads by 4 points for a quarter of the cost.
6. **Haiku `max` is a bad buy, and `xhigh` a marginal one.** Haiku `max` (48.4 at $1.14) loses to Sonnet 5.6 `low` (48.5 at $0.72) on CursorBench. Haiku `xhigh` is slightly cheaper than Sonnet `low` there (45.2 at $0.56), but on AA it costs twice as much ($1.33 against $0.56) for 31 against 46. Haiku pays on simple work it finishes in few tokens.
7. **Fable 5.2 costs more than Opus 5.6 and scores less** at every matching effort on CursorBench and AA, and at `xhigh` on FrontierCode.
8. **For finished documents, effort matters and the best model depends on it.** At `medium`, Opus 5.6 leads both rankings. At `high`, it is about level with Opus 5.5 and Fable 5.2. From `xhigh` up, Opus 5.5 leads Opus 5.6 clearly on GDPval-AA (by 128 and 97) and more narrowly on AA-Briefcase (50 and 30).

## 5. How each model behaves, and fails

From the prompting guides and "What's new" pages `[doc]`.

| | Strongest at | Known failure modes |
|---|---|---|
| **Opus 5.6** | Long-running agentic coding, vision, computer use, science | Reads more than a research task needs. Pauses to ask over minor side effects, and can treat another agent's warning as a rule. Starts calling tools before it states a plan. Writes tersely; "in rare cases" too tersely for legal review. An answer that is only a number is occasionally wrong at `low` and `medium`. Can spend a long time on tests and builds. |
| **Sonnet 5.6** | Well-scoped coding, bug fixes, office and agent work | At `low`, checks its work less. Asks questions, or makes changes nobody asked for. Reports sometimes omit important details. Long web research can overflow the context, mostly at `max`. On very long tasks it can fill the window and stop with no final message. At `max` it can use up `max_tokens` and return nothing. |
| **Haiku 5.5** | Classification, extraction, routing, short tool tasks | At `low` in long agent prompts, more likely to skip a search, stop early or skip a check. At `low` and `medium`, sometimes reports a code change as done without checking it. At `xhigh` in multi-turn chats, can return no visible text. |
| **Fable 5.2** | Hours-long sessions, deep research, finished documents | Stops before the work is done more often at `low` and `medium`. Slow at `high` and above, even for a greeting. |

### Prompt fixes worth carrying into agent definitions

Anthropic's advice is to add these only when you see the behaviour. It says Claude Code's own requests do not need them; using them in custom agent definitions is my suggestion, so test each one.

- **Opus research agents that over-read:** "Keep each tool output small. Use narrow search terms and print only the few lines or the one section you need." Cut cost 10–33% on document and research tasks, with slightly lower web-research scores. Not recommended for coding.
- **Opus that asks too often:** tell it to treat other agents' warnings "as things to check, not rules", to finish the task, and to ask first only before serious harm. The full text also makes it a little less obedient to other rules, so enforce hard limits in code.
- **Opus and numbers:** "Before you give a number, work the calculation out step by step, in your thinking or with a tool, even when the user asks for the number only."
- **Sonnet that edits too much:** "Make the smallest change that fully does what the user asked." Works well on office tasks, less on coding.
- **Sonnet as a subagent:** "When you report on your work, mention every change you made and anything important that failed, that you assumed, or that you didn't read or test."
- **Long commands:** the 1-hour cache cut the cost of Opus 5.6 tasks with slow commands by 20–25%.

### API and safeguard differences that can break a migration

- **These return a 400 on Opus 5.6 and Sonnet 5.6:** turning thinking off, `budget_tokens`, forced tool choice, a prefilled assistant turn, and editing earlier turns of a conversation that has thinking blocks.
- **Leave room for thinking.** It counts toward `max_tokens`. Set 128,000 for agentic coding, at least 64,000 for other work at `xhigh` or `max`, and at least 16,000 for compaction summaries (64,000 at `xhigh` or `max`).
- **Structured output can end with `stop_reason: "schema_enforcement_failed"`.** Discard that response, run none of its tool calls, and send the request again. Amazon Bedrock returns an error instead.
- **More requests can be refused.** New classifiers cover cryptanalysis, including some benign mathematics and theoretical computer science, and, on Opus 5.6, LLM pretraining research. Both models also block kernel work for some nonstandard accelerators. Biology blocks are new to Sonnet. Cybersecurity refusals include defensive work, though writing secure code and fixing flaws is allowed. On the API, a fallback to another model happens only if you ask for it.

Claude Code re-runs a refused request on another model. On the Anthropic API `[doc]`:

| Model | Cybersecurity | Biology | Cryptanalysis | LLM research |
|---|---|---|---|---|
| Opus 5.6 | Opus 4.8 | Opus 5 | Opus 5.5 | Opus 5.5 |
| Sonnet 5.6 | Sonnet 5 | Sonnet 5.5 | Sonnet 5.5 | Sonnet 5 |
| Fable 5.2 | Opus 4.8 | Opus 5 | Fable 5.1 | Opus 5 |

In the main conversation, the session then **stays** on the fallback model until you run `/model`. In a subagent, only that subagent moves. Either way, a security review can finish on an older model than the one you chose.

## 6. Which model for which job

### Anthropic's own guidance

`[doc]` "Choosing the right model", "Effort", and "Optimizing for cost and intelligence".

- **"Most workloads start with Claude Opus 5.6."** Fable 5.2 is for sessions that run for hours, multistep deep research, and analysis carried through to a finished document. Sonnet 5.6 is for well-scoped work. Haiku 5.5 is for the lowest latency and price.
- **"Tuning effort often works better than switching models."** Move from Opus to Fable only if your evals at `xhigh` or `max` still fall short.
- **Starting effort:** `medium` for Opus 5.6, Sonnet 5.6 and Haiku 5.5; `high` for Fable 5.2. On Sonnet, try `high` and `xhigh` before `max`.

Its cost measurements were run on 5.5 and earlier models and Fable, not on 5.6, so treat the numbers as direction only:

- **Run low, retry high.** Where a check can tell pass from fail, running everything at `low` and re-running failures at `high` cost about 40% less than running everything at `high`, at the same pass rate (Opus 5.5).
- **An orchestrator with cheaper workers paid off in two cases only:** work larger than one context window, and routine work with a long cost tail (measured on earlier models only). On a defect search too big for one window, Opus 5.5 with Sonnet 5.5 subagents matched Opus 5.5 alone for about a third less.
- **Haiku subagents on coding were no better than lowering effort:** 32% cheaper, about 4 points worse.
- **An advisor rarely paid.** The one pairing that consulted often gained 1.7 points for 2.1× the cost, about what more effort buys.
- **Low effort can hurt research and defect finding.** Opus 5.5 at `low` lost 13.3 points against `medium` on the DRACO research benchmark, and about 34 on defect search. Opus 5.6 may behave differently. Measure before using `low` for either.

### Recommendations by role

`[analysis]`, for a coding pipeline such as the one in [the software-factory study](../software-factory/05-unified-factory-study.md).

| Role | Recommendation | Why |
|---|---|---|
| **Deciding what runs next** | A script. Failing that, Opus 5.6 `medium` | The cheapest reliable orchestrator is not a model. |
| **Alignment, spec writing, task breakdown** | Opus 5.6 `medium`; `high` for hard designs | Low volume, and every later stage inherits its mistakes. |
| **Implementing a well-specified ticket** | Opus 5.6 `low`; Sonnet 5.6 `medium` when cost dominates | Opus `low` beats every Sonnet level below `max`. On CursorBench, Sonnet `medium` costs about 60% less than Opus `low` and scores about 8 points lower. |
| **Many tickets with reliable tests** | Sonnet 5.6 `medium`, re-run failures on Opus 5.6 `medium` or `high` | The low-then-retry pattern, applied across models. Not measured in this form. |
| **Implementing something ambiguous or long-horizon** | Opus 5.6 `medium`–`high` | Highest scores on agentic coding. Show the remaining context, or compact. |
| **Code review, fixing review findings** | Opus 5.6 `medium` | A reviewer reads a diff, so cost is low and judgement is the job. Do not drop to `low` without testing: that is where 5.5 lost defect-finding ability. I found no official guidance that names a review model. |
| **Security review, merge approval** | Opus 5.6 `high`; plan for refusals | The costliest mistakes. Check which model finished the run. |
| **UI and UX review of a running app** | Sonnet 5.6 `medium`–`high` with browser and image tools | At `max` it is within a point of Opus on computer use (89.1 against 89.9); lower efforts were not published as numbers. |
| **Mechanical, checkable steps** (render, measure, validate, run and report) | Sonnet 5.6 `low` with an explicit check, or `medium` | `low` checks its own work less, so the check has to be in the prompt or the script. |
| **High-volume narrow work** (classify, extract, route, summarise a log) | Haiku 5.5 `medium`; `low` for simple requests | Its stated purpose. Keep prompts under 100K, make the output checkable, and handle `refusal`. |
| **Search and exploration subagents** | Haiku 5.5 `medium` for lookups; Sonnet 5.6 `low` when it must judge relevance | The caller verifies what comes back. |
| **Deep research** | Opus 5.6 `medium` with the focus prompt; compare Fable 5.2 | Fable showed no measurable gain over Sonnet 5.5 on DeepResearch Bench II, at 4.3× the cost `[doc]`. |
| **Finished reports, decks, spreadsheets** | Opus 5.6 `medium`. For maximum polish, compare Opus 5.5 `xhigh` | Opus 5.6 leads at `medium`; Opus 5.5 leads from `xhigh` up. Anthropic suggests Fable 5.2 here, but these rankings do not show it ahead of Opus 5.5. |

### Where each model should not be used

- **Haiku 5.5** for hard agentic coding, unsupervised verification, or prompts over 100K tokens. Anthropic does suggest it at `medium` for agentic coding; its scores make that sensible only for small, checked changes.
- **Sonnet 5.6 at `xhigh` or `max`** for coding: Opus `low` is better and cheaper.
- **Opus 5.6 at `xhigh` or `max`** by default: the gain over `high` is small or absent.
- **Fable 5.2** as a general upgrade over Opus 5.6.
- **A multi-model cascade** before trying one model at lower effort.

### Claude Code: what changes the answer

`[doc]` `code.claude.com/docs/en/model-config` and `sub-agents`.

- **Versions.** Opus 5.6 and Sonnet 5.6 need v2.1.354 or later; Fable 5.2 needs v2.1.321. The `haiku` alias points to Haiku 5.5 from v2.1.293.
- **Defaults.** Default effort is `medium` for all four models, including Fable 5.2, whose API default is `high`. The default model is Opus 5.6 on Pro, Max, Ultra, Team and the API. On Enterprise it is Opus 5.5 until an admin allows 5.6.
- **Saved effort is per model,** so a level saved for 5.5 does not apply to 5.6.
- **Set `effort` in every subagent definition.** A subagent on the main conversation's model runs at the session's level; on another model that level does not apply.
- **Order of precedence for effort:** `CLAUDE_CODE_EFFORT_LEVEL`, the per-invocation effort, the definition's `effort`, the effort of the subagent or skill that spawned it, `CLAUDE_CODE_SUBAGENT_EFFORT`, then the session level.
- **Order of precedence for the model:** per-invocation (aliases only), the definition's `model`, then `CLAUDE_CODE_SUBAGENT_MODEL`. Adding `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` (v2.1.257+) puts that model on every subagent except forks and `model: inherit` skills.
- **Aliases move.** From v2.1.354, `opus` and `sonnet` resolve to 5.6 on every provider, except that some Bedrock regions keep older versions and a Claude apps gateway sets its own. `haiku` is Haiku 5.5 on the Anthropic API and Haiku 4.5 on AWS, Google Cloud, Bedrock and Foundry. A subagent with `model: opus` can run its parent's Opus version instead of the alias target. Pin full IDs (`claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5`, `claude-fable-5-2`) where a run must be repeatable.
- **Built-in Explore uses the parent's model,** so an Opus session explores on Opus. Under Fable it runs on Opus with a subscription, a Console account or an LLM gateway. Define your own `Explore` with `model: haiku` or `sonnet` to change that.
- **Check what ran** with `/tasks`, which shows each subagent's model, and its effort if one was set.

### Cursor: what changes the answer

`[doc]` The [Cursor mirrors](../cursor/README.md) in this repository, captured 2026-11-11, plus `cursor.com/evals`. Cursor's docs now redirect to `docs.grok.com`, which could not be opened for this update, so **check these against the live docs**.

- **Effort goes inside the model ID.** Subagent frontmatter has no `effort` field; you write `model: claude-opus-5[effort=high]` ([subagents](../cursor/subagents/subagents-guide.md)). By the same pattern Opus 5.6 would be `claude-opus-5-6[effort=low]`, which is **not verified**.
- **Custom subagents default to `inherit`,** the parent's model. Built-in Explore uses a faster model, unlike Claude Code's. No `opus` or `sonnet` alias is documented.
- **The model can change without you asking.** If an admin, plan or Max Mode limit blocks the model, Cursor falls back to a compatible one.
- **Finding valid IDs.** In the SDK, `Cursor.models.list()` returns model IDs and their parameters ([SDK](../cursor/sdk/typescript.md)).
- **Seeing what ran.** The subagent task card and the usage dashboard show the model ([subagents](../cursor/subagents/subagents-guide.md)). Hook payloads also carry `model_id` and `model_params`, including effort ([hooks](../cursor/hooks/hooks-guide.md)).
- **Bugbot has its own effort setting** (`low`, `default`, `high`, `smart`) and no model choice in that setting ([Bugbot](../cursor/bugbot/bugbot.md)).
- **Billing.** On current individual plans, Claude models need Premium or higher and are billed at API list price, so the costs in section 4 apply. Teams and Enterprise add $0.25 per million tokens, cached tokens included, on eligible third-party models ([pricing](../cursor/pricing/models-and-pricing.md)).
- **Evidence fit.** CursorBench ran in Cursor's own harness and FrontierCode in Claude Code. Weight the first for Cursor and the second for Claude Code. Both give the same ranking of Opus 5.6 and Sonnet 5.6.

| | Claude Code | Cursor |
|---|---|---|
| Set a subagent's model | `model:` alias, full ID or `inherit` | `model:` full ID or `inherit` |
| Set its effort | separate `effort:` field | `[effort=…]` suffix on the model ID |
| Override per call | `model` (alias) and `effort` | the parent can name a model; effort not documented |
| Force one model everywhere | `CLAUDE_CODE_SUBAGENT_MODEL` with `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` | not documented in the mirror |
| See what ran | `/tasks` | task card, usage dashboard, hook payload |

## 7. What changed since the 2026-10-11 version

| The report said | Now |
|---|---|
| Opus `medium` and Sonnet `xhigh` are the same point on quality and cost | True for 5.5. On 5.6, Opus `low` beats Sonnet `xhigh` on both. |
| Implement tickets with Sonnet `xhigh` plus a stop-and-report line | Opus 5.6 `low`, or Sonnet 5.6 `medium` when cost dominates. |
| Haiku `max` matches Sonnet `high` | Sonnet 5.6 `low` now matches Haiku `max` for less. |
| Sonnet leads on terminal work | Opus 5.6 leads (73.0 against 67.9). |
| Mechanical steps: Sonnet `high`, never `low` | Sonnet 5.6 `low` is usable if the check is explicit. |
| "The most cost-effective configuration is a frontier advisor over a mid-tier executor" | Dropped. Anthropic's current measurements show an advisor rarely pays. |
| No measurement used a 5.5 model as an orchestrator's worker | Now measured (section 6). |
| An omitted subagent `effort` inherits the session's | Only when the subagent runs on the main conversation's model. |
| Fable 5.1 for reference | Replaced by Fable 5.2, 20% cheaper. |
| SWE-bench Pro and DeepSWE as headline coding scores | Retired by Anthropic. |

## 8. Gaps

- **5.6 is six days old.** No long-run field evidence exists.
- **No effort sweep for 5.6 on review or defect finding,** where 5.5 lost most at `low`. The card has research sweeps, but only as charts without numbers.
- **No mixed-model orchestrator, advisor or retry measurement uses 5.6.** The card tests teams of a single model only.
- **No benchmark read here reports a separate score for code review.**
- **Haiku 5.5 is missing from the 5.6 card's table,** so it can be compared with 5.6 only on CursorBench and AA.
- **Safeguard fallbacks affect some scores.** On Terminal-Bench 4.1 a fallback model handled 15.2% of Opus 5.6's requests and 4.8% of Sonnet 5.6's `[card]`.
- **Launch-page AA costs are Anthropic's estimates;** the AA table above uses AA's own figures.
- **Cursor's 5.6 model IDs and current docs were not verified** (section 6).
- **Benchmarks are proxies.** None measures your repository. Section 6 is a starting configuration to test against your own runs.

**To re-check a choice yourself:** take a few real tasks with a pass/fail check, run Opus 5.6 `low` and `medium` and Sonnet 5.6 `medium`, and compare cost per *passed* task, counting retries.

## 9. Sources

- Anthropic, [Claude Opus 5.6 launch page](https://www.anthropic.com/news/claude-opus-5-6), which links the system card
- Anthropic docs: [models overview](https://platform.claude.com/docs/en/about-claude/models/overview), [pricing](https://platform.claude.com/docs/en/about-claude/pricing), [choosing a model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model), [effort](https://platform.claude.com/docs/en/build-with-claude/effort), [cost and intelligence](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence)
- What's new: [Opus 5.6](https://platform.claude.com/docs/en/models/opus-5-6/whats-new-opus-5-6), [Sonnet 5.6](https://platform.claude.com/docs/en/models/sonnet-5-6/whats-new-sonnet-5-6)
- Prompting guides: [Opus 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6), [Sonnet 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6), [Haiku 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5), [Fable 5.2](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2)
- Claude Code: [model configuration](https://code.claude.com/docs/en/model-config), [subagents](https://code.claude.com/docs/en/sub-agents) ([local mirror](../claude-code/subagents/creating-custom-subagents.md))
- Third party: [CursorBench](https://cursor.com/evals), [Artificial Analysis](https://artificialanalysis.ai/models/claude-opus-5-6)
