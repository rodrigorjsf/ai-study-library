# Claude Prompt Optimization Protocol

Optimize prompts for the current Claude models (Opus 5.6, Sonnet 5.6, Haiku 5.5, Fable 5.2) across **single-shot tasks** and **long-running agentic workflows**.

> **Updated 2026-12-27** from a Claude 4.5 version. Sources: Anthropic's [prompting best practices](../../docs/claude-code/claude-prompting-best-practices.md) and its per-model guides. To choose the model and effort first, see [model selection](../../docs/models/claude-model-selection.md).

---

## QUICK DECISION TREE

**Is this a single-shot task?** (answer in one context window)  
→ Use **SECTION A: Single-Shot Optimization**

**Is this a long-running agent?** (multiple context windows, hours/days of work)  
→ Use **SECTION B: Long-Running Agent Harness**

**Unsure?**  
→ If the work will not fit in one context window, or must survive a restart, use Section B

---

# SECTION A: SINGLE-SHOT OPTIMIZATION

## INPUT

<original_prompt>
[PROMPT TO OPTIMIZE]
</original_prompt>

## STEP 1: DIAGNOSTIC

1. **Core intent**: What specific output is needed? (1 sentence)
2. **Complexity**: Simple retrieval | Multi-step reasoning | Long-form generation | Tool use
3. **Current weakness**: Ambiguity | Missing constraints | Wrong structure | Inefficient

## STEP 2: APPLY TECHNIQUES (Evidence-Based Priority)

### 🔴 CRITICAL - Apply if missing

**Be Explicit & Specific**

- Claude follows instructions literally - vague requests get minimal responses
- Bad: "Create a dashboard"
- Good: "Create an analytics dashboard with 5+ charts, user filtering, and export functionality"

**Provide Context (The "Why")**

- Explain WHY a constraint matters - Claude generalizes from reasoning
- Bad: "Never use ellipses"
- Good: "This will be read by TTS, so avoid ellipses which can't be pronounced"

**Clear Success Criteria**

- First sentence = exact task
- Define output format with examples
- Specify what to AVOID (often more important than what to include)

**XML Structure for Complex Inputs**

```xml
<documents>...</documents>
<examples>...</examples>
<instructions>...</instructions>
```

Use when: Multiple input types, need to separate data from instructions

### 🟡 CONDITIONAL - Apply when beneficial

**Structured Outputs** (when code reads the answer)
Use `output_config.format` with a JSON schema, or `strict: true` on tools.  
Do NOT prefill the assistant turn: Claude 4.6 and later return a 400 error.

**Reasoning depth**
Set the `effort` parameter (`low`, `medium`, `high`, `xhigh`, `max`) instead of asking for step-by-step reasoning.  
When a prompt still needs a nudge, prefer "think thoroughly" to a hand-written list of steps.  
Do NOT ask for the reasoning in the reply (`<thinking>` tags, "show your chain of thought"): the request can be refused.  
For an answer that is only a number at `low` or `medium` effort, add: "Before you give a number, work the calculation out step by step, in your thinking or with a tool."

**Few-Shot Examples**
When: Pattern isn't obvious from description  
Use: 3-5 varied examples

```xml
<examples>
<example>
<input>...</input>
<ideal_output>...</ideal_output>
</example>
</examples>
```

**Role Prompting**
ONLY when: Domain expertise changes reasoning (lawyer, doctor, security researcher)  
NOT for: Generic roles (assistant, expert, professional)

### 🟢 ADVANCED

**Prompt Chaining** (break into subtasks)
When: >3 distinct steps or requires intermediate validation  
Pattern:

1. Extract → 2. Analyze → 3. Synthesize → 4. Format

**Long Context (>100k tokens)**

- Put reference docs in `<documents>` tags
- Put documents at the top and the question at the end (up to 30% better answers in Anthropic's tests)
- Use: "Focus only on sections X and Y" to guide attention

**Tool Specification**

```xml
<tool_guidelines>
- Use web_search for: current events, anything after the model's knowledge cutoff
- Create artifact for: documents >200 words, code >50 lines
- Use code execution for: data analysis, calculations
</tool_guidelines>
```

## STEP 3: ANTI-PATTERNS TO REMOVE

❌ **Remove - they hurt performance:**

1. Motivational fluff: "You are the world's best..."
2. Redundant politeness: "Please", "if you don't mind"
3. Multiple personas: "As expert A and expert B..."
4. Obvious instructions: "Be accurate"
5. Hedge words: "Try to", "around", "approximately" (use exact numbers)
6. Shouting: "CRITICAL: You MUST..." makes current models overuse a tool or rule; write "Use this tool when..."
7. Settings the API now rejects: prefill, `budget_tokens`, and on the 5.6 models `thinking: disabled` and forced `tool_choice`

## STEP 4: MODEL-SPECIFIC TUNING

Add a line below only when you see the behaviour it fixes. Each one has a cost.

### Opus 5.6

Start at `medium` effort and try `low`.

- **Reads too much on research tasks:** "Keep each tool output small. Use narrow search terms and print only the few lines or the one section you need." Not for coding.
- **Asks for permission too often:** "Finish what the user asked for, and report minor side effects instead of stopping. Ask first if a step could cause serious harm they don't know about."
- **Starts work before saying what it will do:** "Before you start, tell the user in a sentence or two what you plan to do."
- **Too terse for a full record:** "Keep each point tight, but never shorten the work by leaving points out."

### Sonnet 5.6

Start at `medium` effort. Try `high` and `xhigh` before `max`.

- **Changes more than you asked:** "Make the smallest change that fully does what the user asked. If they only ask a question, answer it without changing anything."
- **Asks too many questions:** "If a detail is unclear, choose the most sensible option, keep going, and say what you chose."
- **Reports leave things out:** "When you report on your work, mention every change you made and anything important that failed, that you assumed, or that you didn't read or test."

### Haiku 5.5

Start at `medium` effort. Keep prompts under 100K tokens, where the price rises 5x.

- **Reports a change as done without checking:** tell it to run a check that exercises the change, and to say what it ran.
- **Stops early or skips a search:** raise `low` to `medium`.

### Fable 5.2

Start at `high` effort.

- **Stops with work left, mostly at `low` and `medium`:** tell it to finish the whole task, and to stop only for a decision that is the user's.

---

# SECTION B: LONG-RUNNING AGENT HARNESS

## When to use this section

- Task spans multiple context windows
- Work expected to take hours or days
- Requires state persistence across sessions
- Building complex software projects

## CORE PROBLEM

Agents working across multiple context windows face:

1. **No memory** between sessions
2. **Tendency to one-shot** complex tasks (leading to half-finished work)
3. **Premature completion** (declaring victory too early)
4. **Context fragmentation** (losing track of what was done)

## SOLUTION: TWO-AGENT PATTERN

### Agent 1: INITIALIZER (First context window only)

**Purpose**: Set up environment for all future coding sessions

**Required setup:**

1. **Feature list** (tests.json or features.json)

```json
{
  "tests": [
    {
      "id": "test_001",
      "category": "functional",
      "description": "User can create new chat and receive AI response",
      "steps": [
        "Navigate to main interface",
        "Click 'New Chat' button",
        "Type message and press enter",
        "Verify AI response appears"
      ],
      "passes": false
    }
  ]
}
```

1. **Progress tracking** (claude-progress.txt)

```text
Session 1 (2025-01-30 14:23):
- Set up initial React project structure
- Implemented basic chat interface
- Added message send/receive flow
- Next: Implement conversation history

Session 2 (2025-01-30 16:45):
- Fixed message rendering bug
- Added conversation persistence
- Marked test_001 as passing
- Next: Implement user authentication
```

1. **Init script** (init.sh)

```bash
#!/bin/bash
# Start development servers and run basic smoke test
npm run dev &
sleep 5
npm run test:smoke
```

1. **Git repository**

```bash
git init
git add .
git commit -m "Initial project setup by initializer agent"
```

**Initializer prompt template:**

```text
You are setting up a project that will be worked on by multiple coding agents across many context windows.

Project goal: [USER GOAL]

Your responsibilities:
1. Create a comprehensive feature list (tests.json) with 50+ granular, testable features
   - Mark all as "passes": false initially
   - Use JSON format (harder for future agents to accidentally corrupt)
   - Include: "It is UNACCEPTABLE to remove or edit tests - only change 'passes' field"

2. Create init.sh that can:
   - Start all necessary servers
   - Run a basic smoke test
   - Verify fundamental functionality

3. Create claude-progress.txt for tracking work across sessions

4. Initialize git repo with clear initial commit

5. Set up basic project structure (don't implement features yet)

Focus on creating a framework that enables incremental, verifiable progress.
```

### Agent 2: CODING AGENT (All subsequent context windows)

**Purpose**: Make incremental progress, leave clean state

**Session startup checklist:**

```text
Every coding session must start with:

1. Run `pwd` to confirm working directory
2. Read claude-progress.txt to understand recent work
3. Read git log (last 20 commits): `git log --oneline -20`
4. Read tests.json to see what's failing
5. Run init.sh to start servers
6. Run basic smoke test to verify app still works
7. Choose ONE failing test to work on
```

**Session completion checklist:**

```text
Before ending a session:

1. Verify the feature works end-to-end (use testing tools)
2. Update tests.json - change "passes": true ONLY if verified
3. Write clear git commit with descriptive message
4. Update claude-progress.txt with:
   - What was implemented
   - Any known issues
   - What should be worked on next
5. Ensure no uncommitted work or broken code
```

**Coding agent prompt template:**

```text
You are continuing work on a long-running project across multiple context windows.

STARTUP PROCEDURE:
1. pwd - confirm directory
2. Read claude-progress.txt
3. git log --oneline -20
4. Read tests.json
5. Run init.sh
6. Test basic functionality before new work

WORK PROTOCOL:
- Choose ONE failing test from tests.json
- Implement feature completely
- Test thoroughly (use browser automation if available)
- Update tests.json only after verification
- Commit with clear message
- Update progress notes

CRITICAL RULES:
- NEVER remove or edit tests in tests.json (only change "passes" field)
- NEVER start new features before fixing broken basics
- NEVER one-shot complex features (work incrementally)
- NEVER declare victory prematurely (many tests must still pass)
- If approaching context limit, save state and commit work

Context: Your context will be compacted automatically. Do not stop work because of token concerns. Save progress as you go.
```

## STATE MANAGEMENT BEST PRACTICES

### Use JSON for structured data

- Test results, feature lists, configuration
- Claude is less likely to corrupt JSON than Markdown

### Use plain text for progress notes

- Freeform, human-readable
- Easy to scan and understand

### Use git for code versioning

- Provides rollback points
- Clear history of what changed
- Claude uses git history well to recover state

### Emphasize incremental progress

```text
Work on ONE feature at a time. Complete it fully before moving to the next.
Prefer 5 small, complete features over 1 large, half-finished feature.
```

## TESTING & VERIFICATION

**Critical**: Claude tends to mark features complete without proper testing

**Solutions:**

1. **Provide testing tools**
   - Browser automation (Puppeteer MCP)
   - Computer use for UI testing
   - Unit test frameworks

2. **Explicit testing instructions**

```text
TESTING REQUIREMENTS:
- Test ALL features as a real user would (not just code inspection)
- Use browser automation to click buttons, fill forms, verify UI
- Only mark "passes": true after end-to-end verification
- If test fails, fix the bug before moving to next feature
```

1. **Smoke tests in init.sh**

```bash
# Basic test that runs on every session start
npm run dev &
sleep 5
curl http://localhost:3000/health || exit 1
npx playwright test smoke.spec.js || exit 1
```

## CONTEXT AWARENESS

Only Sonnet 4.5 and Haiku 4.5 are told how many tokens they have left. Current models are not, so the harness has to do it: show the remaining context after each step, or turn on compaction. On a long programming benchmark, showing the remaining tokens raised Opus 5.6 from 78.6% to 95.4%.

If your harness compacts automatically, tell the model:

```text
Your context window will be automatically compacted as it approaches limit, allowing you to continue indefinitely. Therefore:
- Do NOT stop tasks early due to token budget concerns
- As you approach limit, save progress and state to files
- Be persistent and complete tasks fully
- Never artificially stop work regardless of context remaining
```

## AVOIDING COMMON FAILURES

| Problem                         | Initializer Solution                          | Coding Agent Solution                                  |
|---------------------------------|-----------------------------------------------|--------------------------------------------------------|
| Declares victory too early      | Create comprehensive feature list (50+ tests) | Read feature list, choose ONE failing test             |
| Leaves broken code              | Set up git + progress tracking                | Start session by testing basics, end with clean commit |
| Marks features done prematurely | Create structured test format                 | Only mark passing after thorough verification          |
| Wastes time on setup            | Write init.sh script                          | Run init.sh at session start                           |
| One-shots complex features      | Emphasize incremental work in instructions    | Explicitly: "ONE feature at a time"                    |
| Ignores past work               | Set up progress.txt and git                   | Read progress notes and git log at startup             |

## ADVANCED: MULTI-AGENT ARCHITECTURES

**Open question**: Single general agent vs. specialized agents?

Potential specialized agents:

- Testing agent (runs comprehensive test suites)
- QA agent (code review, quality checks)
- Cleanup agent (refactoring, documentation)
- Debug agent (focused on fixing broken features)

**Current recommendation**: Start with single agent, add specialization if needed

---

# OUTPUT FORMAT (Both Sections)

### 📋 Optimized Prompt

```
[Clean, executable prompt - no placeholders]
```

### 🔧 Optimization Summary

**Applied Techniques:**

- [Technique]: [Why it improves performance]

**Removed:**

- [What was cut and why]

**Expected Improvement:**

- Clarity: [Specific ambiguity resolved]
- Reliability: [How consistency improves]

### ⚙️ Usage Guidance

**For single-shot (Section A):**

- When to iterate: [scenarios]
- Tool recommendations: [if applicable]

**For long-running (Section B):**

- Session duration: [recommended length]
- When to start new context: [trigger conditions]
- Monitoring: [what to check between sessions]

---

# VALIDATION CHECKLIST

**Single-Shot Tasks:**

- [ ] First sentence clearly states task
- [ ] Success criteria are measurable
- [ ] Examples align with desired behavior
- [ ] All constraints are specific numbers
- [ ] No motivational fluff
- [ ] XML structure if >2 input types
- [ ] Effort level set for the difficulty; no request to print reasoning

**Long-Running Agents:**

- [ ] Initializer prompt creates: tests.json, progress.txt, init.sh, git repo
- [ ] Coding agent prompt has startup checklist
- [ ] Coding agent prompt has completion checklist
- [ ] Testing requirements are explicit
- [ ] Incremental progress emphasized
- [ ] Remaining context shown to the model, or compaction on
- [ ] State management strategy defined
