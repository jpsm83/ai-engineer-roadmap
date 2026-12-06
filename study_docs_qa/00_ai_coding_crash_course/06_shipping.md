# AI Coding Crash Course — Shipping — Q&A

Fast-reference notes for Matt Pocock's *AI Coding Crash Course* (AI Hero).
**Large work → Specs and tickets → Execution → Rerouting → Goals → Standards → Parallel work.**

---

## Part 1 — Large work

**Question: Why can't a massive task be done in one session?**
The context fills, attention degrades, and the agent slips into the dumb zone before the work is done. Big work has to be split across sessions.

**Question: What is the workflow for large work?**
Grill the idea, write a **spec**, split it into **tickets**, execute one ticket per session, and review each result. The spec survives, and the sessions are disposable.

**Question: What is the biggest risk in a large build?**
Building the wrong thing completely. The spec and the grilling exist so the destination is settled before the agent spends a long time getting there.

**Question: What is a software factory?**
A setup where a trigger, such as a labeled issue or a failing check, starts a session instead of a person opening each one. Start with one trigger and one reviewable change.

---

## Part 2 — The issue tracker

**Question: Why does the agent need a tracker?**
The tracker is where the spec and the tickets live. A fresh session needs a durable place to read the work, its status, and what it is waiting on.

**Question: Which tracker works?**
A hosted tracker, or local Markdown files in a stable directory. The requirement is a place for tickets and blocking edges, not a particular vendor.

**Question: What is a blocking edge?**
A dependency between tickets: one cannot start until another is done. The tickets with no open blockers are the **frontier**, and that is what can run now.

---

## Part 3 — Specs

**Question: What is a spec?**
A **handoff artifact** for a multi-session piece of work: what is being built, the constraints, the decisions so far, and the tickets with their status.

**Question: What should a spec contain?**
The goal, the user-facing behavior, the constraints, the decisions and their reasons, the out-of-scope list, the agreed seams, and the ticket breakdown.

**Question: How does a spec get written?**
Start from a grilling conversation and record what was decided. If the spec states something you never agreed, that line is a defect.

**Question: Why record the reason as well as the decision?**
A fresh session that sees only the decision will relitigate it. The reasoning stops the next session from reopening a settled question.

**Question: What is a seam?**
A boundary where the change will be tested. Prefer an existing seam, pick the highest one that still tests the behavior, and aim for one seam per change.

**Question: Why does the out-of-scope list matter?**
The refusals are often the most useful lines. They stop the agent from quietly adding scope you already rejected.

---

## Part 4 — Tickets

**Question: What is a ticket?**
A **handoff artifact** for one session. It has a goal, acceptance criteria, context pointers, and blocking edges to other tickets.

**Question: How big should a ticket be?**
It must fit in one fresh context window and one session. If the session degrades before the ticket is done, the ticket is too big, and if setup dominates the session, it is too small.

**Question: What is a tracer bullet?**
A thin vertical slice through every layer the change touches, including the check that proves it. It can be demonstrated on its own as soon as it lands.

**Question: Why not slice tickets by layer?**
A horizontal slice ships nothing until every layer lands, and each ticket's acceptance criteria reach into work another ticket owns. That produces integration pain and rework.

**Question: How do you order tickets?**
Follow the dependency graph. Prefactoring comes first, then the tickets whose blockers are done, and the frontier is what can run in parallel.

**Question: What should every ticket be able to answer?**
What you can demonstrate when it is done. If the answer is a layer or a file rather than behavior, the ticket is probably a horizontal slice.

**Question: What is prefactoring?**
A small preparatory refactor that makes the feature tickets safer, ordered before those tickets. It makes the change easy, and then the easy change is the feature.

**Question: How do you catch a bad split?**
Read the breakdown before you publish it. Merge tickets that only make sense together, split any that cannot finish in a session, and drop a blocking edge that is not real.

---

## Part 5 — Execution

**Question: How do you execute a ticket?**
Start a fresh session, point it at the ticket, read the files it names, implement in small steps, run the checks, and review the diff with `/diff`. Then update the ticket's status.

**Question: Why a fresh session per ticket?**
Each ticket gets the sharp part of a context window. `/clear` starts a new conversation with an empty context and leaves project memory in place.

**Question: What should the agent do first?**
Read the ticket and its context pointers, then confirm the acceptance criteria and the tests that will prove them. It should not edit before it can say what done means.

**Question: How does a red-green loop fit?**
Write a failing test at the agreed seam, make it pass, then refactor. The loop gives the agent a deterministic signal and gives you evidence the behavior exists.

**Question: What is the review checkpoint?**
`/diff` reviews the changes in the working tree. Automated checks catch mechanical failures, and a person decides whether the change is the right one.

---

## Part 6 — After the work ships

**Question: Should a spec be kept forever?**
No. It is a snapshot of what you knew when the work started, and it goes stale as implementation teaches you more. Treat it as disposable once the work has shipped.

**Question: What should outlive the spec?**
Decisions that are still true belong in an architecture decision record, a glossary, or the project docs. The spec records one effort, and those files record knowledge that outlives it.

**Question: What happens to a finished ticket?**
Close or delete it. It was sized for one session, and keeping it adds maintenance after the work has landed.

**Question: Why does a stale spec matter?**
Agents trust the documents you give them. A stale spec is a confident false premise, and the next session will build on it until you mark it or remove it.

---

## Part 7 — Rerouting

**Question: What should you do when the goal changes mid-build?**
Update the spec to the new destination, grill the parts that are now unclear, and delete or rewrite the unfinished tickets. Keep completed work that still serves the new destination.

**Question: Why not only tell the current session?**
The current session still holds the old reasoning. A fresh session that reads the updated spec is less likely to keep building the abandoned goal.

**Question: What should happen to tickets that already landed?**
Keep them when they still serve the new destination. Mark the others superseded so a later session does not treat them as the current plan.

---

## Part 8 — Goals

**Question: What does `/goal` do?**
`/goal` keeps Claude working across turns until the condition is met. With no argument it shows the current goal, and `/goal clear` removes it. The course used it as a reminder of done.

**Question: What is outside a goal?**
A goal is a stop condition for the current session. The spec and the ticket graph still decide how the work is split.

**Question: How do you write a condition that works?**
State the check and the constraints, such as "the export includes these columns, no new dependency, and the tests pass". Pair it with an automated check the session can run.

---

## Part 9 — Standards

**Question: Why do standards matter more once an agent is writing?**
Agents produce volume, and volume amplifies inconsistency. Standards keep the codebase navigable and make the output easier to review.

**Question: How do you enforce standards mechanically?**
Use **automated checks**: types, tests, lint, formatting, and the build. They are deterministic, so the agent can correct itself from their output.

**Question: What belongs in the project instructions?**
The rules the agent cannot infer: naming conventions, architectural boundaries, generated files it must not edit, and the commands that verify the work.

**Question: What can a prompt not guarantee?**
A `PreToolUse` hook can block the call, which an instruction in `CLAUDE.md` cannot guarantee. CI on a protected branch is the backstop, because the change cannot land while the checks fail.

**Question: What is left for a person?**
Automated checks catch what can be asserted. A person decides whether the change fits the codebase and whether it should exist.

---

## Part 10 — Parallel work

**Question: How do you run several tickets at once?**
Give each ticket its own checkout so the sessions do not share a working tree. `/batch` splits a large change into independent units and, after you approve, runs each one in its own worktree. The course skill was `/implement-spec`.

**Question: How do you open a worktree yourself?**
Commit first. `git worktree add -b <branch> <path>` creates a second checkout, and you run `claude` in that directory with only that ticket.

**Question: What goes wrong when worktrees run in parallel?**
Two tickets can edit the same file, or they can invent two names for one concept. A test can also pass because a gitignored fixture is missing and the test skipped, so confirm the test ran.

**Question: How do you get better at steering over time?**
Prune the project instructions, turn repeated prompts into skills, and add pointers instead of pasted docs. Review the always-loaded context with `/context` after the project changes.

**Question: How do you try an unattended run?**
Start with a well-specified, low-risk ticket, a sandbox, a permission mode you accept for that blast radius, and automated checks. `/sandbox` toggles sandbox mode on supported platforms. Review the result before you merge it.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Spec | Multi-session statement of intent, decisions, and tickets |
| Ticket | One-session unit of work with acceptance criteria and blockers |
| Blocking edge | Dependency that must finish before a ticket can start |
| Frontier | Tickets whose blockers are done and that can run now |
| Tracer bullet | Thin slice through every layer, demonstrable on its own |
| Prefactoring | A preparatory refactor that makes the feature change safer |
| Seam | Boundary where the change is tested |
| `/clear` | New conversation with an empty context; project memory stays |
| `/diff` | Review the working-tree changes |
| `/goal` | Keep working across turns until a condition is met |
| `/batch` | Run independent units in separate worktrees after you approve |
| `/context` | Show what is filling the window |
| `/sandbox` | Toggle sandbox mode on supported platforms |
| Worktree | Separate checkout so two sessions do not share a working tree |
| `PreToolUse` | Hook that can block a tool call before it runs |
| Automated check | Deterministic verification such as types, tests, or lint |
| Software factory | Sessions started by a trigger instead of a person |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
