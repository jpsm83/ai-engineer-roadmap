### Your Starting Context

**Question: What is your starting context?**
Everything the agent sees before your first message: the **system prompt**, project instructions such as `CLAUDE.md` or `AGENTS.md`, tool definitions, and often the repository's file tree.

**Question: Why is the starting context often already large?**
The system prompt can be tens of thousands of tokens, every tool adds a schema, MCP servers add more, and a long instruction file is loaded in full. You pay for all of it on every request.

**Question: How do you measure the starting context?**
Use the request logger or the harness's context display to see the token count. If the first turn is already large, the problem is configuration, not the task.

**Question: What belongs in the always-loaded layer?**
Only instructions that apply to every session: build and test commands, hard constraints, and conventions the code cannot make obvious. Everything else should be behind a skill or a pointer.

### Killing Bloat

**Question: What counts as context bloat?**
Unused MCP servers, verbose instruction files, irrelevant skills, large tool schemas, pasted documentation, and stale tool results. Anything loaded without serving the current task is bloat.

**Question: How do you kill bloat?**
Disable unused MCP servers, shorten `AGENTS.md` to the lines that apply everywhere, move detail into skills, and replace long explanations with **context pointers**.

**Question: Why is a large tool set harmful?**
Every tool definition occupies context, and many similarly described tools make the model worse at choosing the right one. A narrow, well-described tool set is easier to use than a broad, fuzzy one.

**Question: Does removing context lose information?**
Only if the information is gone entirely. A pointer keeps it reachable; a skill keeps it loadable. Progressive disclosure moves detail out of the always-on layer without deleting it.

**Question: What is the first thing to check when the agent seems forgetful?**
The size and relevance of the context. If the window is full of stale tool output, the fix is clearing or compacting, not adding more instructions.

### Showing Context in the Status Line

**Question: What is the context status line?**
A harness display, often customisable, that shows model, token usage, context percentage, or other session state. It makes the invisible budget visible while you work.

**Question: Why is a status line useful?**
It gives you an early warning before the dumb zone. You can compact or hand off at a phase boundary instead of discovering the degradation after a bad change.

**Question: What should you watch?**
The context percentage and the growth rate. A fast-growing session is a sign that tool results are dominating or that the task is too broad for one context.

### Codebase Exploration

**Question: Why explore the codebase before changing it?**
The agent needs to find the existing patterns, types, routes, and tests. Without exploration it reinvents helpers, duplicates logic, and ignores the conventions the project already enforces.

**Question: How should you direct exploration?**
Start with the structure: `package.json`, routes, database schema, and test layout. Then point at the files closest to the feature and ask the agent to explain how they connect.

**Question: Why use a subagent for exploration?**
A broad search produces pages of tool results that matter only long enough to find the answer. A subagent burns its own context and reports back the few paths and facts you need.

**Question: What should an exploration report contain?**
The relevant files, the existing pattern to follow, the tests that cover the area, and any constraints or gotchas. Ask for paths, not a long narrative.

**Question: How do you verify the agent's understanding?**
Ask it to describe the data flow or the proposed change in its own words, then check that description against the code. A plausible summary is not evidence; the files are.

### The /teach Skill

**Question: What is `/teach`?**
A skill that turns a directory into a teaching workspace and teaches one topic across many sessions. It writes a mission, vetted resources, short lessons, and a record of what you have learned.

**Question: When should you use `/teach`?**
When learning is the project: an unfamiliar codebase, a framework, a language, or a new stack. It is not for a single explanation inside a working session.

**Question: How does it avoid relying on the model's memory?**
It treats **parametric knowledge** as untrusted. It finds high-trust resources, records them in `RESOURCES.md`, cites them in every lesson, and recommends a primary source to read yourself.

**Question: Why is it stateful?**
The mission, resources, lessons, and learning records live as files. A fresh session continues from those files instead of depending on what is left of the previous conversation.

**Question: How does `/teach` connect to grilling?**
If a grilling session hits something you do not understand, hand off to a teaching workspace, learn the topic, then return to the original thread. Do not stop the grilling to learn mid-decision.

### Build a Feature

**Question: What is the feature-building loop?**
Explore the relevant code, agree on the approach, implement in small steps, run the checks, and review the diff. The loop repeats until the feature is done and verified.

**Question: Why build a feature in small steps?**
Each step is easier to review and easier to revert. A large change hides mistakes, fills the context with tool results, and makes it hard to tell which decision caused a failure.

**Question: What should the agent do before editing?**
Read the files it will change and the tests that cover them. It should state the plan and the acceptance criteria, then make the smallest change that satisfies them.

**Question: How do you verify a feature?**
Run the automated checks, exercise the behaviour, and read the diff. Passing tests mean the asserted properties hold; they do not mean the feature is the right one.

**Question: What is the most common feature-building mistake?**
Letting the agent build the whole feature in one turn without a checkpoint. The context fills, the review becomes impossible, and the first real inspection happens after the mess is complete.

### Plan mode

**Question: What is plan mode?**
An **agent mode** that blocks edits and steers the agent toward research and planning. It is useful for reading and proposing, but it is not a substitute for a real design conversation.

**Question: Why does plan mode often disappoint?**
It makes the agent hurry to produce a plan and treat that plan as settled. The plan looks complete, but the decisions you never made are filled with defaults.

**Question: What should you do instead of relying on plan mode?**
**Grill** the idea first. Make the agent ask questions until the requirements and trade-offs are explicit, then write the plan from that shared understanding.

**Question: When is plan mode still useful?**
For safe exploration and for producing a first draft when the problem is already well specified. Use it as a read-only workspace, not as a substitute for thinking.

### The Grill-Execute-Clear Loop

**Question: What is grilling?**
A Socratic interview in which the agent asks you one decision at a time, often with a recommended answer, until the design concept is stable. No handoff artifact is written until the concept is shared.

**Question: Why grill before building?**
Agents fill gaps silently. Asked to build from a vague prompt, the model picks defaults and writes them in, so you discover the guesses late, at review or in production.

**Question: What is the grill-execute-clear loop?**
Grill until the requirements are shared, execute the work in a focused session, then clear the context before the next piece. Each phase gets a fresh, sharp window.

**Question: How do you know grilling is finished?**
The agent stops asking questions because the frontier is empty, and you can defend each decision to someone who was not there. Then you confirm the shared understanding before work starts.

**Question: What if a question cannot be answered in conversation?**
**Prototype** it. Build a rough version, react to the artifact, and return to the conversation with an answer. Some questions need something to look at, not more words.

**Question: What is the main risk in grilling?**
Passivity. If you answer "agreed" to every question, you end up with a plan the agent wrote and you nodded at. Push back, change scope, and say "I don't know" when true.

### Compaction

**Question: What is compaction?**
A **handoff** done in memory: the session history is summarised, and the summary seeds a fresh session. It trades detail for headroom.

**Question: Why is compaction lossy?**
The summary is a **secondary source**. Whatever the summariser leaves out is gone from the new context, including decisions that seemed unimportant at the time.

**Question: When should you compact?**
At a phase boundary, after the plan is settled and before the next big step. Tell the summariser what must survive: schema decisions, constraints, and the next task.

**Question: Why not compact mid-task?**
The summary decides for itself what mattered, often while the work is half-finished. Mid-task compaction is how an agent confidently forgets a constraint you established an hour ago.

**Question: What is the difference between compact and clear?**
**Compact** tries to carry the essentials across; **clear** drops everything and starts cold. Clear is better when the accumulated context is mostly noise.

**Question: How do you make compaction safer?**
Write decisions into a plan or handoff artifact on disk first, then compact. The file survives even if the summary loses the detail.

### Handing Off

**Question: What is a handoff?**
Transferring context from one session to another through a carry mechanism, usually a **handoff artifact** written to the environment. The receiving session starts with zero context.

**Question: When is a handoff the right tool?**
When the work has to travel: to a new harness, a different directory, a colleague, or a parallel side task. If nothing is travelling, compact or clear is usually enough.

**Question: What makes a good handoff artifact?**
It is written for a reader with zero context: concrete file paths, decisions and why they were made, what is done, what is left, and the next step. It references specs and diffs instead of copying them.

**Question: Why must a handoff record the "why"?**
Otherwise the new session relitigates settled decisions. It sees what was decided but not the reasoning, so it reopens the question instead of continuing the work.

**Question: What should a handoff never contain?**
Secrets, tokens, passwords, or unverified claims presented as facts. The next agent trusts the document, so a belief written as a fact becomes a false premise.

**Question: How do you use a handoff artifact?**
Start the fresh session by pointing at the file: read it, then continue. Point at the path rather than pasting the summary into a shell command, which can mangle backticks and substitutions.

### Clear, Compact, Handoff, or Subagent

**Question: What does clearing preserve?**
Nothing from the session. It ends the conversation and starts with an empty context; only files in the environment survive.

**Question: What does compacting preserve?**
Your intent, compressed into a summary. It is the right default at a phase boundary when the work stays in the same place.

**Question: What does a handoff preserve?**
The work's ability to move. It writes a portable artifact that a different session, directory, harness, or person can read.

**Question: What does a subagent preserve?**
The parent's context. The subagent absorbs noisy work in its own window and returns only a report, with a return path to the parent.

**Question: How do you choose among them?**
Continuing is the default. For the boundary cases: clear when the task is done and the context is noisy; compact when the task continues and you need the intent; hand off when the work must travel; delegate to a subagent when the work is noisy but bounded.

**Question: What do all four have in common?**
They are ways of managing the context budget. The mistake is pushing through a bloated session because none of them feels necessary yet.

### Auto-Compaction

**Question: What is autocompaction?**
Compaction triggered automatically when the context approaches full, often around 80%. The harness asks the model to summarise the session and continues in a fresh window.

**Question: Why is autocompaction risky?**
It fires at a moment you did not choose, possibly mid-refactor, and the summary decides what to keep. The agent can continue confidently while missing a constraint you established earlier.

**Question: What is the classic symptom?**
The agent keeps working but starts contradicting an old decision, and you only notice when the work has already drifted. It looks like disobedience; it is lost context.

**Question: How do you prevent autocompaction?**
Watch the context indicator, compact manually at a natural boundary, and write important decisions to disk before the window fills. You can also adjust or disable the threshold in the harness.

**Question: What should you do after autocompaction fires?**
Reload the plan or handoff document, restate the constraints that matter, and verify the next step against the primary source. Do not assume the summary kept what you needed.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Starting context | System prompt, instructions, tools, and repo tree loaded before you speak |
| Context bloat | Loaded content that does not serve the current task |
| Status line | Harness display of model, tokens, and context usage |
| Codebase exploration | Reading structure, patterns, and tests before changing code |
| `/teach` | Skill that builds a persistent teaching workspace |
| Plan mode | Read-only mode that blocks edits and encourages planning |
| Grilling | Socratic interview until the design concept is shared |
| Prototyping | Building a rough artifact to settle an ungrillable question |
| Compaction | Summarising a session into a fresh context |
| Handoff | Transferring context to another session via an artifact |
| Handoff artifact | File with paths, decisions, status, and next steps |
| Clearing | Ending a session with no carry-over |
| Subagent | Child agent with isolated context and a report back |
| Autocompaction | Automatic compaction when the window nears full |
| Primary source | The code, transcript, or raw result itself |
| Secondary source | A summary or account of a primary source |

---
