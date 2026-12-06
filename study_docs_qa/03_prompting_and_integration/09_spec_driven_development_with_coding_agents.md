# Spec-Driven Development with Coding Agents — Q&A

Fast-reference notes for Paul Everitt's *Spec-Driven Development with Coding Agents* (DeepLearning.AI).
**Vibe coding vs specs → Project constitution → Plan, implement, and verify → Replanning → Legacy codebases → Skills and agent standards.**

---

## Part 1 — Why spec-driven development

### Specs and agents

**Question: What is spec-driven development?**
**Spec-driven development** writes the what and the why in markdown for a **coding agent** to implement, and the spec stays in the repo as the contract and the project's memory. The agent reads the repo and uses tools; a chatbot can only discuss code.

**Question: How does vibe coding differ from spec-driven development?**
Vibe coding prompts, inspects, and corrects inside a chat that ends with the session, which is enough for a small change. On a larger project those decisions never become an artifact, so the code is disposable and the debt mounts.

**Question: What do specs change about a long agent session?**
A few sentences about stack, behavior, or constraints steer hundreds of lines. Specs limit **context decay**: agents are stateless, a full window crowds out earlier decisions, and the file reloads in the next session or a different agent. They raise **intent fidelity** because you write the problem, success criteria, constraints, and user flows before the agent elaborates a plan.

**Question: When is a short prompt enough?**
A short prompt is enough when the task is small and you have no context the agent lacks. Write a spec when the work will run for a long stretch, or when you hold a product or architecture opinion the agent would otherwise invent.

---

## Part 2 — The workflow

### From constitution to the next feature

**Question: What is the spec-driven loop?**
Write a **project constitution**, take each roadmap feature through plan, implement, and verify on its own branch, and replan between features. The same loop covers a **greenfield** repository, drafted in conversation, and a **brownfield** one, recovered from code and docs that already exist.

**Question: How much detail belongs in a spec, and what do you do with it?**
Record what the agent lacks: mission, audience, goals, constraints, and how you will know the work succeeded. Leave names and other local structure to the agent. You stay the **human in the loop** by answering questions, rejecting a conflicting proposal, reviewing the spec before code, and sending every correction through the agent.

---

## Part 3 — The constitution

### Mission, stack, and roadmap

**Question: What is a project constitution?**
A **constitution** is the standing agreement that guides every feature and explains the project outside the session. It has three parts: the **mission** (why it exists, the audience, and the scope), the **tech stack** (languages, frameworks, and constraints the team will use), and the **roadmap** (a living sequence of phases, each later given its own feature spec).

**Question: How does a constitution differ from AGENTS.md?**
`AGENTS.md` is plain Markdown agents read for how to work in a repository: setup, tests, style, and conventions, with no required fields, and the closest file to the edit wins. A constitution records the product agreement — why, for whom, and in what order.

**Question: How do you write and keep the constitution?**
Give the agent the product description and any stakeholder notes already in the repo, draft the three parts with it, and answer its questions on tradeoffs and granularity. If a fact such as the audience is missing, have the agent revise every document it touches. Commit in git, with command approval left on, so the next session loads the constitution fresh.

---

## Part 4 — The feature loop

### Plan, implement, verify

**Question: What does a feature spec contain?**
Three documents for one phase: a **plan** (approach, order of work, and task groups), **requirements** (constraints worth pinning, such as a framework, a language setting, or a migration style), and a **validation scorecard** the agent and you both check. Requirements leave local choices, such as variable names, to the agent.

**Question: How do you run one feature?**
(1) In a fresh session on a new branch, interview from the constitution and keep the phase scope unless the roadmap is changing. (2) Review the three documents, have the agent close gaps, and commit the spec before implementation. (3) In another fresh session, implement every task group at once when the diff stays reviewable, or one group at a time where a mistake compounds, such as security or migrations.

**Question: How do you validate a feature?**
Read the diff for behavior and structure, run the app, and merge only once you can explain the change. If the plan was thin, or you moved files yourself, have the agent update the spec and the code together. **Cognitive debt** is losing track of code written faster than you can follow, so keep the branch small and the scorecard re-runnable.

**Question: When can a constitution edit share the feature branch?**
A small roadmap update, such as checking off the finished phase, can land on the feature branch. A larger constitution change belongs on its own branch, so you can see which agreement produced which code. Spec versioning is still evolving, so keep that history in git beside the code.

---

## Part 5 — Replanning

### Between features

**Question: What is replanning?**
**Replanning** updates the constitution, the roadmap, and the workflow between features, for a missing standing decision such as the test framework or for a new product fact. Have the agent apply that change to existing specs and code. Implement it in the pause when one review can hold it, and add a roadmap phase when it is large.

**Question: How do you improve the workflow during replanning?**
Package a repeated check into an **agent skill**, a directory of instructions loaded for that job. A validation skill can wrap tests, lint, format, and a docs update, and a changelog skill can write the stakeholder note on each merge. Keep it in this repository, or in your personal skills directory when every project should use it.

---

## Part 6 — The next feature

### Fatigue and a clean start

**Question: What is AI fatigue, and how do you start the next feature?**
**AI fatigue** is review exhaustion from the volume of agent-written changes. Before the next phase, confirm that nothing is unfinished, the last branch is merged, the next roadmap item is still right, and the session is fresh.

**Question: How do you finish a feature once the first implementation is in?**
Treat a missing rule you notice in review, such as where types live, as a discovery, and have the agent apply it across the code and the feature documents. Read the tests under a debugger to check the agent's claims, and send a second pass to subagents so the main session keeps its context. Then run packaged bookkeeping, such as the changelog skill, commit, merge, and confirm the next roadmap phase.

---

## Part 7 — An MVP

### A large step as a test of the specs

**Question: When should you implement the rest of the roadmap in one pass?**
Do it only when the constitution and finished specs are strong enough to review, and commit the plan first. If the result diverges, have the agent validate the specs, share that evaluation, replan until the cause is gone, then merge or archive the branch.

---

## Part 8 — Legacy codebases

### Specs from what already exists

**Question: How do you introduce this workflow to an existing codebase?**
Have the agent recover the mission, stack, and roadmap from the README, todos, issues, commits, and code, and answer where those sources disagree. Add the goal you were brought in to achieve, commit, then use the same feature loop. Expect a long first replan, because adoption surfaces missing decisions.

---

## Part 9 — Your own workflow

### Skills, tools, and side research

**Question: What is an agent skill, and when does the agent load it?**
A skill directory holds `SKILL.md` plus optional `scripts/`, `references/`, and `assets/`, with a lowercase hyphenated `name` that matches the directory and a `description` of what it does and when to use it. **Progressive disclosure** loads the name and description at startup, the body when the skill is selected, and extra files only when needed. Name the skill when you know it should run, because description matching weakens as context grows, and a skill may call another skill.

```markdown
---
name: feature-spec
description: Write the feature plan, requirements, and validation scorecard. Use when starting a roadmap feature.
---

Read the constitution, interview for open decisions, write the three documents, and stop before implementation.
```

**Question: When should you use MCP, a CLI skill, or a plugin?**
**MCP** (Model Context Protocol) exposes an external tool server to any agent that speaks it. A skill that calls a CLI often does that job with less setup and less context, and Context7's setup still offers an MCP server or a skill that calls the `ctx7` CLI for current library docs. A **plugin** is one vendor's bundle of extensions that can execute code, so install and update only a bundle you trust; the skill and the spec are what move between agents.

**Question: How do Spec Kit and OpenSpec relate to this loop?**
Both package this loop with their own document shapes, and you bend either one with your own skills. Spec Kit's short path runs as chat skills: a constitution once, then specify, plan, tasks, implement, and converge, spelled `/speckit-specify` and matching hyphenated names in Copilot, with each other agent using its own spelling. OpenSpec's default path is `/opsx:explore` (optional), `/opsx:propose`, `/opsx:apply`, then `/opsx:archive`, which folds the change back into the main specs.

**Question: How do you capture research that is not ready for the roadmap?**
Research it in its own conversation, and have the agent write the decision and open questions to a stable path so the feature branch stays on the committed plan. Later, schedule that note on the roadmap, and make the capture a skill once it repeats.

---

## Part 10 — Agent replaceability

### Standards that outlive one agent

**Question: Which standards let you change agents without rewriting the workflow?**
Four standards carry the workflow: MCP for external tools, `AGENTS.md` for repository rules, agent skills for repeatable jobs, and **ACP** (Agent Client Protocol) for connecting an agent to an editor. The constitution and the feature specs name none of those tools.

**Question: How do you move a skill to another agent?**
Copy the skill directory onto a path that agent scans. Claude Code reads `.claude/skills/` in the repo and `~/.claude/skills/` for every repo. Codex reads repo skills from `.agents/skills/`, and many other agents also scan `.agents/skills/` and `~/.agents/skills/`, which Claude Code's docs do not list.

**Question: What is the Agent Client Protocol, and how do you choose an agent?**
ACP is the open JSON-RPC standard a client uses to host any compatible agent, the way LSP hosts a language server. The agent reports plans, tool calls, and mode changes, and switches modes with `session/set_mode` when it advertises that. Install from the ACP registry or register a local agent, and choose on your own criteria, because leaderboards move too fast to keep.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Spec-driven development | Markdown what-and-why that an agent then implements |
| Vibe coding | Prompt, inspect, and correct in a chat that ends with the session |
| Intent fidelity | Code matching the goal, criteria, and constraints written first |
| Context decay | Mistakes as a full window crowds out earlier decisions |
| Constitution | Standing agreement of mission, tech stack, and roadmap |
| Mission | Why the project exists, for whom, and what is in scope |
| Tech stack | Shared languages, frameworks, and engineering constraints |
| Roadmap | Living phases, each with a feature spec |
| Feature spec | Plan, requirements, and a validation scorecard for one phase |
| Validation scorecard | Checks that show the feature matches the spec |
| Human in the loop | Review, then send corrections through the agent |
| Cognitive debt | Load of understanding code written faster than you can track |
| AI fatigue | Review exhaustion from the volume of agent-written changes |
| Replanning | Update the constitution, roadmap, and workflow between features |
| Greenfield | A new repository, constitution drafted in conversation |
| Brownfield | An existing repository, constitution recovered from code and docs |
| Agent skill | A `SKILL.md` directory of instructions, plus optional scripts and references |
| Progressive disclosure | Name and description load first; the body loads when the skill is used |
| AGENTS.md | Plain-Markdown instructions many agents read for a repo |
| MCP | Protocol for exposing an external tool server to an agent |
| ACP | Protocol for connecting a coding agent to an editor client |
| Plugin | One vendor's installable bundle of agent extensions |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
