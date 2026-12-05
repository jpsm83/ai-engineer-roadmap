### How to Tackle Massive Tasks

**Question: Why can't a massive task be done in one session?**
The context fills, attention degrades, and the agent drifts into the dumb zone long before the work is done. Big work has to be split across sessions.

**Question: What is the high-level workflow for large work?**
Grill the idea, write a **spec**, split it into **tickets**, execute one ticket per session, and review each result. The spec survives; the sessions are disposable.

**Question: What is the biggest risk in a large build?**
Building the wrong thing perfectly. The spec and grilling exist to make sure the destination is right before the agent spends hours getting there.

**Question: What does "software factory" mean?**
A system where sessions are started by triggers such as an issue being labelled or a CI failure, rather than by a human opening each session. Start small: one trigger, one reviewable PR.

### Set Up Your Issue Tracker

**Question: Why does the agent need an issue tracker?**
The tracker is where the spec and tickets live. It gives every fresh session a durable place to read the work, its status, and its dependencies.

**Question: What tracker options work?**
A real tracker such as GitHub or Linear, or local Markdown files under a scratch directory. The important part is a stable place for tickets and blocking edges, not the vendor.

**Question: What is a blocking edge?**
A dependency between tickets: ticket B cannot start until ticket A is done. The set of tickets with no open blockers is the **frontier**, and that is what can run now.

### Specs

**Question: What is a spec?**
A **handoff artifact** describing a multi-session piece of work: what is being built, the constraints, the decisions made so far, and the tickets with their status.

**Question: What should a spec contain?**
The goal, the user-facing behaviour, the constraints, the decisions and their reasons, the out-of-scope list, the agreed seams, and the ticket breakdown.

**Question: How does a spec get written?**
Start from a grilling conversation and record what was decided. The spec should not invent decisions; if it states something you never agreed, that is a defect.

**Question: Why record the "why" as well as the "what"?**
A fresh session that sees only the decision will relitigate it. The reasoning prevents the next session from reopening questions that were already settled.

**Question: What is a seam?**
A boundary where the feature will be tested. Prefer existing seams, pick the highest seam that works, and aim for one seam per change.

**Question: Why is the out-of-scope list important?**
The things you deliberately refused are often the most useful lines in the spec. They stop the agent from quietly adding scope you already rejected.

### Split Features Across Context Windows With Tickets

**Question: What is a ticket?**
A **handoff artifact** scoping one session of work. It has a goal, acceptance criteria, context pointers, and blocking edges to other tickets.

**Question: What is the size rule for a ticket?**
It must fit in one fresh context window and one session. If sessions routinely degrade before the ticket is done, the ticket is too big; if setup dominates, it is too small.

**Question: What is a tracer bullet?**
A narrow but complete vertical slice through every layer of the change: schema, API, UI, and tests. It can be demoed on its own as soon as it lands.

**Question: Why should tickets not be sliced by layer?**
A horizontal slice ships nothing until every layer lands, and each ticket's acceptance criteria reach into work another ticket owns. That produces integration pain and rework.

**Question: How do you order the tickets?**
Follow the dependency graph, not a linear list. Prefactoring comes first, then the tickets whose blockers are done. The frontier determines what can run in parallel.

**Question: What should every ticket answer?**
"What can I demo when this is done?" If the answer is a layer or a file rather than behaviour, the ticket is probably a horizontal slice.

**Question: What is prefactoring?**
Making the change easy before making the easy change: a small preparatory refactor that reduces the risk of the feature tickets. It should be ordered first.

**Question: How do you prevent over-decomposition?**
Quiz the breakdown before publishing: merge tickets that only make sense together, split ones that cannot finish in a session, and check that every blocking edge is real.

### Executing Your Tickets

**Question: How do you execute a ticket?**
Start a fresh session, point it at the ticket, read the referenced files, implement in small steps, run the checks, and review the diff. Then update the ticket's status.

**Question: Why a fresh session per ticket?**
Each ticket gets the sharpest part of a context window. The previous ticket's exploration and wrong turns do not become residue that colours the next one.

**Question: What should the agent do first?**
Read the ticket and its context pointers, then confirm the acceptance criteria and the tests that will prove them. It should not start editing before it understands the target.

**Question: How does TDD fit ticket execution?**
Write a failing test at the agreed seam, make it pass, then refactor. The red-green loop gives the agent deterministic feedback and gives you evidence that the behaviour exists.

**Question: What is the review checkpoint?**
Read the diff before merging, not just the agent's summary. Automated checks catch mechanical failures; human review decides whether the change is the right change.

### Should You Keep Your Specs?

**Question: Should a spec be kept forever?**
No. It is a snapshot of what you knew when the work started, and it goes stale as implementation teaches you more. Treat it as disposable after the work ships.

**Question: What should survive after a spec is discarded?**
Durable decisions belong in ADRs (architecture decision record), a glossary, or project documentation. The spec records one effort; those files record knowledge that outlives it.

**Question: Why do tickets get deleted or closed?**
They are disposable slices sized for one session. Once the work lands, the ticket has served its purpose; keeping it adds maintenance without adding value.

**Question: Why does stale spec hygiene matter for agents?**
Agents trust the documents you give them. A stale spec is a confident false premise, and the next session will build on it unless you mark or remove it.

### Rerouting: When the Destination Changes

**Question: What should you do when the goal changes mid-build?**
Update the spec to the new destination, re-grill the parts that are now unclear, and delete or rewrite the unfinished tickets. Keep the completed work where it is still valid.

**Question: Why not just tell the current session to change direction?**
The current session carries the old reasoning and the old context. A fresh session reading the updated spec is less likely to keep building toward the abandoned goal.

**Question: What should happen to completed tickets?**
Keep them if they still serve the new destination; otherwise mark them as superseded. Do not silently reuse work that was designed for a different requirement.

### The Goal Command

**Question: What is the `/goal` command?**
A lightweight way to state the desired end state for the agent. It is useful as a persistent reminder of what "done" means, especially after a long session or a compaction.

**Question: What does `/goal` not do?**
It does not plan the work, split it into sessions, or guarantee that the agent stays on track. A goal statement is not a spec and not a ticket graph.

**Question: When is a goal statement useful?**
For short, well-scoped work where the destination is clear, and as a repeated check at the start of each turn. It keeps the agent from drifting into adjacent improvements.

**Question: How do you make a goal statement effective?**
Include the success criteria and the constraints, not just the outcome: "add CSV export with these columns, no new dependencies, tests pass". Pair it with automated checks.

### Enforcing Your Coding Standards

**Question: Why are coding standards important with agents?**
Agents produce volume, and volume amplifies inconsistency. Standards keep the codebase navigable and make the agent's output easier to review and extend.

**Question: How do you enforce standards mechanically?**
Use **automated checks**: types, tests, lint, formatting, and build. They are deterministic, so the agent can self-correct from their output without a human.

**Question: What belongs in `AGENTS.md` for standards?**
The rules the agent cannot infer: naming conventions, architectural boundaries, generated files not to edit, and the commands that verify the work.

**Question: What is the role of review?**
Automated checks catch what can be asserted; human review catches whether the change fits the codebase and whether it should exist. Reserve human attention for judgement.

**Question: What is the strongest enforcement layer?**
CI plus a protected branch. If the checks run before merge, the agent cannot land work that violates the mechanical standards, regardless of what it claims.

### The /implement-spec Skill

**Question: What is `/implement-spec`?**
A skill that takes a spec and its tickets and lands the whole thing in one run. It hands each ticket to an implementer subagent with its own git worktree, then merges the results into an integration branch.

**Question: How does it decide what to run first?**
It reads the tickets as a task graph, not a list. Blocking edges define a **frontier** of tickets whose blockers have landed, and every ticket on the frontier runs at once.

**Question: Why use subagents and worktrees?**
Each ticket gets an isolated context and an isolated branch, so parallel work does not pollute the parent's context or collide in the working tree. The parent keeps the graph and the integration branch.

**Question: What does each implementer do?**
Confirm it is based on the integration branch, build the ticket with TDD, merge the integration branch tip into its own branch, and report done. That keeps the final merge fast-forward.

**Question: When should you use `/implement-spec`?**
When you have a spec split into tickets with real blocking edges and a harness that runs subagents in the background with worktrees. For one ticket at a time, use the simpler implementation flow.

**Question: What are the risks of parallel implementers?**
Two tickets can touch the same file or pick different names for the same concept. Add a blocking edge or fix the shared names in the exploration notes before running them in parallel.

**Question: What is the common false signal in worktrees?**
A test can silently skip because a gitignored fixture, local database, or credential is missing from the worktree. Verify the test actually ran, not just that the suite was green.

### Choosing a workflow

**Question: How do you get better at steering?**
Prune `AGENTS.md`, turn repeated prompts into skills, and add pointers instead of pasted docs. Review the always-loaded context regularly.

**Question: How do you safely try AFK (away from keyboard) work?**
Start with a well-specified, low-risk ticket, a sandbox, a permissive permission mode, and automated checks. Review the PR in the morning before merging.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Massive task | Work too large for one context window and one session |
| Spec | Durable multi-session statement of intent and decisions |
| Ticket | One-session unit of work with acceptance criteria and blockers |
| Blocking edge | Dependency that must finish before a ticket can start |
| Frontier | Tickets whose blockers are done and can run now |
| Tracer bullet | Vertical slice through every layer, demoable on its own |
| Prefactoring | Making the change easy before making the easy change |
| Seam | Boundary where the feature is tested |
| Rerouting | Updating the spec and tickets when the destination changes |
| `/goal` | Short statement of the desired end state, not a plan |
| Automated check | Deterministic verification such as types, tests, or lint |
| `/implement-spec` | Runs a ticket graph with parallel implementer subagents |
| Integration branch | Branch where parallel ticket branches are merged |
| Worktree | Isolated checkout for a subagent's ticket |
| Software factory | Sessions started by triggers instead of a human |

---
