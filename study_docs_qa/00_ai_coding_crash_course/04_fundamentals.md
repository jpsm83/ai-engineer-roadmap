# AI Coding Crash Course — Fundamentals — Q&A

Fast-reference notes for Matt Pocock's *AI Coding Crash Course* (AI Hero).
**Starting context → Exploration → Building a feature → Plan mode and grilling → Compaction and handoff → Auto-compaction.**

---

## Part 1 — Starting context

**Question: What is loaded before your first message?**
The **system prompt**, project instructions such as `CLAUDE.md` or `AGENTS.md`, and tool definitions. You pay for that prefix on every request.

**Question: Why is that prefix often already large?**
Every tool adds a schema, each MCP server adds more, and a long instruction file is loaded in full. If the first turn is already crowded, the problem is configuration, not the task.

**Question: How do you see what is filling the window?**
`/context` shows what is filling the window. `/context all` expands the breakdown.

**Question: What belongs in the always-loaded layer?**
Only instructions that apply to every session: build and test commands, hard constraints, and conventions the code cannot make obvious. Everything else belongs in a skill or behind a pointer.

---

## Part 2 — Context bloat

**Question: What counts as context bloat?**
Unused MCP servers, verbose instruction files, irrelevant skills, large tool schemas, pasted documentation, and stale tool results. Anything loaded that does not serve the current task is bloat.

**Question: How do you remove bloat?**
Disable unused MCP servers, shorten the always-loaded instructions to the lines that apply everywhere, and move detail into skills or **context pointers**. `/mcp` lists MCP servers and their tools.

**Question: Why is a large tool set harmful?**
Every tool definition occupies context, and many similar tools make the model worse at choosing. A narrow, well-described set is easier to use than a broad, fuzzy one.

**Question: Does removing context lose the information?**
Only if nothing can reach it anymore. A pointer keeps it reachable, and a skill keeps it loadable, which is **progressive disclosure**: detail stays out of the always-on layer until the task needs it.

**Question: What is the first check when the agent seems forgetful?**
The size and relevance of the context. If the window is full of stale tool output, clear or compact instead of adding more instructions.

---

## Part 3 — Exploration

**Question: Why explore the codebase before changing it?**
The agent needs the existing patterns, types, routes, and tests. Without that reading it reinvents helpers, duplicates logic, and ignores conventions the project already enforces.

**Question: How should you direct exploration?**
Start with the structure: the manifest, the routes, the schema, and the test layout. Then point at the files closest to the change and ask how they connect.

**Question: Why use a subagent for exploration?**
A broad search produces tool results that matter only until the answer is found. The Agent tool launches a subagent with its own context window. The older name is Task.

**Question: What should an exploration report contain?**
The relevant files, the pattern to follow, the tests that cover the area, and any constraint that would change the edit. Ask for paths, not a long narrative.

**Question: How do you verify the agent's understanding?**
Ask it to describe the data flow in its own words, then check that description against the code. A plausible summary is not evidence, and the files are.

---

## Part 4 — A project skill

**Question: How does a project skill show the agent how this repo works?**
A project skill is `.claude/skills/<name>/SKILL.md` in the repository. The description says when to load it, and the body holds the layout, commands, and constraints for this repo. You run it as `/<name>`, and the body loads only then.

**Question: When is a project skill the right place for that knowledge?**
When the next session needs how this repository works, and that procedure is too long for `CLAUDE.md`. A one-off explanation inside a working session does not need its own skill.

**Question: Why not trust the model's memory of the topic?**
**Parametric knowledge** is untrusted for a subject you are learning. Record the sources on disk, and read the primary source yourself.

**Question: How does that knowledge survive a new session?**
The skill, the sources, and the notes are files. A fresh session continues from those files instead of from whatever is left of the previous conversation.

---

## Part 5 — Building a feature

**Question: What is the feature-building loop?**
Explore the relevant code, agree the approach, implement in small steps, run the checks, and review the diff. Repeat until the feature is done and verified.

**Question: Why build in small steps?**
Each step is easier to review and easier to revert. A large change hides mistakes, fills the context with tool results, and makes it hard to tell which decision caused a failure.

**Question: What should the agent do before editing?**
Read the files it will change and the tests that cover them. It should state the plan and the acceptance criteria, then make the smallest change that satisfies them.

**Question: How do you verify a feature?**
Run the automated checks, exercise the behavior, and read the diff with `/diff`. Passing tests mean the asserted properties hold, and they do not mean the feature is the right one.

**Question: What is the usual feature-building failure?**
Letting the agent build the whole feature in one turn. The context fills, the review becomes impossible, and the first real inspection happens after the change is already large.

---

## Part 6 — Plan mode and grilling

**Question: What is plan mode?**
Plan mode explores and writes a plan without editing source until you approve it, unless the session is already in `bypassPermissions`. Enter it with `/plan`, or cycle modes with `Shift+Tab`. On Windows, `Alt+M` cycles modes when the runtime does not enable VT input mode.

**Question: Why can plan mode still disappoint?**
It can hurry to a plan and treat that plan as settled. The plan looks complete, and the decisions you never made are filled with defaults.

**Question: What should you do before you trust a plan?**
**Grill** the idea. Make the agent ask one decision at a time, often with a recommended answer, until the requirements and trade-offs are explicit, and write nothing down as a handoff until that understanding is shared.

**Question: Why grill before building?**
Agents fill gaps silently. Asked to build from a vague prompt, the model picks defaults and writes them in, so you discover the guesses at review.

**Question: What is the grill-execute-clear loop?**
Grill until the requirements are shared, execute the work in a focused session, then clear before the next piece. `/clear` starts a new conversation with an empty context and leaves project memory in place.

**Question: How do you know grilling is finished?**
The agent stops asking because the open decisions are gone, and you can defend each decision to someone who was not there. Confirm that shared understanding before work starts.

**Question: What if a question cannot be answered in conversation?**
**Prototype** it. Build a rough version, react to the artifact, and return with an answer. Some questions need something to look at.

**Question: What is the main risk in grilling?**
Passivity. If you agree to every recommendation, you end up with a plan the agent wrote and you nodded at. Push back, change scope, and say when you do not know.

---

## Part 7 — Compaction and handoff

**Question: What is compaction?**
`/compact` summarizes the conversation so far. You can pass focus instructions, such as `/compact focus on the API changes`. The summary is a **secondary source**, so whatever it leaves out is gone from the context.

**Question: When should you compact?**
At a phase boundary, after the plan is settled and before the next large step. Tell the summary what must survive: the decisions, the constraints, and the next task.

**Question: Why not compact in the middle of a task?**
The summary decides what mattered while the work is half-finished. That is how a constraint you set earlier disappears and the agent continues as if it had never existed.

**Question: What is the difference between compact and clear?**
`/compact` summarizes the conversation so far. You can pass focus instructions, such as `/compact focus on the API changes`. `/clear` starts a new conversation with an empty context and leaves project memory in place.

**Question: How do you make compaction safer?**
Write the decisions to a file first, then compact. The file survives even if the summary drops a detail.

**Question: What is a handoff?**
A transfer to another session through a **handoff artifact** written to the filesystem. The receiving session starts with an empty context and reads that file.

**Question: When is a handoff the right tool?**
When the work has to move: to a new directory, a colleague, or a parallel task. If nothing is moving, compact or clear is enough.

**Question: What makes a good handoff artifact?**
It is written for a reader with zero context: file paths, decisions and why they were made, what is done, what is left, and the next step. It points at specs and diffs instead of pasting them.

**Question: Why must a handoff record the reason?**
Otherwise the new session relitigates settled decisions. It sees the decision and not the reasoning, so it reopens the question.

**Question: What should a handoff leave out?**
Secrets, tokens, and passwords, and any unverified claim written as a fact. The next agent trusts the document, so a belief written as a fact becomes a false premise.

**Question: How do you use a handoff artifact?**
Start the fresh session by pointing at the path and asking it to read the file, then continue. Point at the path rather than pasting the file into the prompt.

---

## Part 8 — Choosing a carry method

**Question: What does each carry method preserve?**
`/clear` keeps nothing from the conversation, only files on disk. `/compact` keeps a summary of the intent in the same task. A handoff writes a portable file, and a subagent keeps the parent's context by returning only a report.

**Question: How do you choose?**
Clear when the task is done and the context is noise, compact when the task continues and you need the intent, hand off when the work must move, and delegate to a subagent when the work is noisy and bounded.

**Question: What do all four share?**
They manage the context budget. Pushing through a bloated session because none of them feels urgent yet is how the work slips into the dumb zone.

---

## Part 9 — Auto-compaction

**Question: What is auto-compaction?**
Compaction Claude Code runs on its own as the context approaches the auto-compact window. The summary is chosen at a moment you did not pick, which may be the middle of a change.

**Question: Why is that risky?**
The agent can continue while missing a constraint from earlier in the session. It looks like disobedience, and it is lost context.

**Question: How do you stay ahead of it?**
Watch `/context`, compact yourself at a phase boundary, and write important decisions to disk before the window fills. `/autocompact` sets how full the window gets before automatic compaction.

**Question: What should you do after it fires?**
Reload the plan or the handoff file, restate the constraints that matter, and check the next step against the primary source. Do not assume the summary kept what you needed.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Starting context | System prompt, instructions, and tools loaded before you speak |
| Context bloat | Loaded content that does not serve the current task |
| `/context` | Show what is filling the window; `/context all` expands it |
| Progressive disclosure | Load detail only when the current task needs it |
| Context pointer | A named reference the agent follows when relevant |
| `/mcp` | List MCP servers and their tools |
| `/diff` | Review the working-tree changes |
| Plan mode | Explore and write a plan without editing source until approved |
| `/plan` | Enter plan mode |
| Grilling | One decision at a time until the design is shared |
| Prototyping | A rough artifact used to settle a question talk cannot |
| `/compact` | Summarize the conversation so far, with optional focus |
| `/clear` | New conversation with an empty context; project memory stays |
| Handoff artifact | File with paths, decisions, status, and the next step |
| Subagent | Child agent with its own context and a report back |
| `/autocompact` | Set how full the window gets before automatic compaction |
| Primary source | The code, transcript, or raw result itself |
| Secondary source | A summary or account of a primary source |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
