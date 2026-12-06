# AI Coding Crash Course — Steering — Q&A

Fast-reference notes for Matt Pocock's *AI Coding Crash Course* (AI Hero).
**Steering map → Pointers → Skills → Navigation and pruning → Auto memory.**

---

## Part 1 — The steering map

**Question: What is steering?**
Shaping what the agent does, and how, without rewriting the prompt every turn. Steering includes instructions, context, tools, permissions, checks, and the files the agent can read.

**Question: What is the steering map?**
The layers you choose among: always-on instructions in `CLAUDE.md` or `AGENTS.md`, on-demand instructions in **skills**, **context pointers**, cross-session facts in memory, and hard limits in permissions.

**Question: Why not put everything in one instruction file?**
Everything in the always-on layer is sent on every request and dilutes attention. A long file makes the agent worse at following any single line.

**Question: What is the first question to ask about an instruction?**
Whether it is true for every task in the repo. If it is, it belongs in the project instructions. If it is true only for some tasks, put it in a skill or behind a pointer.

**Question: What belongs in the project instructions?**
Build and test commands, non-obvious conventions, hard constraints such as "never edit the generated client", and pointers to deeper docs. Keep the file short and declarative.

**Question: How does Claude Code load `AGENTS.md`?**
Claude Code reads `AGENTS.md` when that directory has no `CLAUDE.md` or `CLAUDE.local.md`. If a `CLAUDE.md` is present, that file is what loads. The course told you to symlink one file to the other.

**Question: Where do permission rules sit on the map?**
They are the hard boundary. Instructions shape what the agent tries to do, `/permissions` manages allow, ask, and deny rules, and `/sandbox` toggles sandbox mode on supported platforms.

---

## Part 2 — Pointers

**Question: What is a context pointer?**
A line that names another file and says when to read it. It costs one line in the window and pulls in the full content only when the task calls for it.

**Question: What makes a pointer useful?**
A stable path and enough description to know when following it is worth it. A bare path with no hint gets skipped by the session that needed it.

**Question: How do you write one?**
Name the trigger and the path together, in the language of the task: "before a release or a rollback, read `docs/deploy.md`". The path should be a real file in the repo.

**Question: Why is a pointer better than pasting the document?**
A pasted document is paid for on every request, whether or not it is relevant. A pointer costs almost nothing until the agent follows it.

**Question: Where do pointers live?**
In the project instructions, in skill descriptions, in filenames the agent can list, and in links between docs. A **home repo** can hold the shared files and point at the other repositories.

**Question: What is the risk of a pointer?**
It can name a stale file. The target can drift, so keep it current, and prefer the primary source when behavior matters.

---

## Part 3 — Skills

**Question: What is an agent skill?**
A folder of instructions the agent loads when the task matches. A project skill is `.claude/skills/<name>/SKILL.md`, and a personal skill is `~/.claude/skills/<name>/SKILL.md`.

**Question: How do you run a skill?**
You invoke a skill as `/<name>`, and the body loads only when that skill is used. A Markdown file in `.claude/commands/` is the older form and still works. Text after the name is available as `$ARGUMENTS`.

**Question: How does the harness decide to load a skill?**
Only the name and description sit in context by default. When the task matches the description, the agent reads the rest, which is **progressive disclosure**.

**Question: How is a skill different from a tool?**
A tool is something the agent calls. A skill is instructions it reads, and those instructions can say which tools to use and in what order.

**Question: How is a skill different from project instructions?**
Project instructions are loaded every session. A skill is loaded on demand, so use the instructions for rules that apply everywhere and a skill for a task-specific procedure.

**Question: What does a skill need at minimum?**
A name, a description that says when to use it, and the instructions. Scripts and templates are optional and help when the steps are the same every time.

**Question: What makes a description work?**
It names the trigger in the user's language, such as "use when releasing, deploying, or rolling back". The agent chooses from the description, so a vague one loads at the wrong time or not at all.

**Question: How should the instructions be written?**
As a short, ordered procedure with concrete commands, paths, and checks. One skill should do one job.

**Question: How do you know a skill works?**
Invoke it on a real task and check that it loads when that task shows up and that the steps are the ones you wrote. A skill that never loads is a document, not a capability.

**Question: When should a repeated prompt become a skill?**
When you keep pasting the same steps, constraints, and checks. Capture them once, then invoke the skill instead of the prompt.

**Question: Where should a project-specific skill live?**
In the repository, at `.claude/skills/<name>/SKILL.md`, committed with the code. Use it for procedures that are true here: how this service is released, how a migration is written, how these tests are run.

**Question: Where should a personal skill live?**
In `~/.claude/skills/<name>/SKILL.md`. Use it for a workflow you want in every repository, such as your own review checklist.

**Question: What is a home repo?**
A repository that holds the shared skills and the cross-repo instructions, with pointers to the other repos. You start there when you want one setup instead of a copy in every project.

---

## Part 4 — Navigation and pruning

**Question: What is a navigation pointer?**
A pointer that says where something lives, such as which file owns billing and which file renders an invoice. It turns a broad search into a direct read.

**Question: Where should navigation pointers live?**
In the project instructions for the few areas every task touches, and in a skill or a doc for an area-specific map. Keep the always-on list short.

**Question: How do you keep them accurate?**
Update them when files move, and point at a directory or a stable entry point rather than a line number. A stale pointer sends the agent to the wrong place with confidence.

**Question: What is pruning?**
Removing stale, redundant, or rarely relevant content from the always-loaded layer. The underlying doc can stay on disk, and the always-on copy is what goes.

**Question: What should you prune first?**
Instructions the code already makes obvious, rules that apply to only one task, duplicated guidance, and facts that have changed. Move the task-specific lines into skills.

**Question: What should you keep?**
Hard constraints, unusual build or test commands, and safety rules the agent cannot infer. Prune noise, not the line that prevents an expensive mistake.

**Question: How do you prune a file in practice?**
Mark each line as always true, task-specific, or derivable from the code. Move the task-specific lines into skills, delete the derivable ones, and check the result with `/context`.

**Question: How do you know the prune worked?**
`/context` shows what is filling the window. `/context all` expands the breakdown. The same tasks still pass their checks, and the starting context is smaller.

**Question: What should happen to the removed lines?**
Move them to a skill, a referenced doc, or a pointer when the knowledge is still useful. Delete them only when they are stale or obvious.

**Question: How do you prune a line you are afraid to lose?**
Move it behind a pointer first, confirm the agent still follows it when the task hits that pointer, and only then delete the inline copy.

**Question: Why does pruning come back?**
Instructions accumulate again each time you correct the agent. Repeat the pass after a project change or a correction you have typed more than once.

---

## Part 5 — Auto memory

**Question: What is auto memory?**
`/memory` edits instruction files and toggles auto memory. Auto memory is on by default in a local session, and a session loads at most the first 200 lines or 25 KB of `MEMORY.md`, whichever comes first.

**Question: What is auto memory for?**
Stable facts you would otherwise repeat: a preferred package manager, a project convention, or a correction you keep making. It is continuity layered on a stateless model.

**Question: What is the risk?**
It accumulates. An old fact is loaded with the same confidence as a new one, and a stale preference can steer every session until you prune it.

**Question: How is auto memory different from project instructions?**
Memory is personal and written over time. `CLAUDE.md` is a deliberate project file the team shares, so a rule every contributor needs belongs there.

**Question: How is auto memory different from a skill?**
Memory is always-loaded context about you and the project. A skill is a procedure loaded on demand, so a multi-step workflow belongs in the skill.

**Question: How should you treat memory?**
Read it, correct it, and delete stale entries. If a fact matters to everyone, promote it to `CLAUDE.md` or a project doc.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Steering | Shaping behavior through instructions, context, tools, and permissions |
| Steering map | Always-on instructions, skills, pointers, memory, and permissions |
| `CLAUDE.md` | Project instructions loaded at the start of every session |
| `AGENTS.md` | Project instructions loaded when no `CLAUDE.md` is present |
| `CLAUDE.local.md` | Personal project notes that should stay out of git |
| Progressive disclosure | Loading the skill body only when that skill is used |
| Context pointer | A named reference the agent follows when relevant |
| Navigation pointer | A pointer that locates code or documentation |
| Skill | On-demand instructions in a `SKILL.md` folder |
| `SKILL.md` | The instruction file inside a skill folder |
| Personal skill | `~/.claude/skills/<name>/SKILL.md`, available across projects |
| Project skill | `.claude/skills/<name>/SKILL.md`, versioned with the repo |
| `.claude/commands/` | Older single-file command form; still runs as `/<name>` |
| `$ARGUMENTS` | Text passed after the skill name |
| Pruning | Removing stale or irrelevant lines from always-loaded context |
| `/context` | Show what is filling the window |
| `/memory` | Edit instruction files and toggle auto memory |
| Auto memory | Notes reloaded at start; first 200 lines or 25 KB of `MEMORY.md`, whichever is first |
| `/permissions` | Manage allow, ask, and deny rules |
| `/sandbox` | Toggle sandbox mode on supported platforms |
| Home repo | Shared repo of skills and pointers to other repos |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
