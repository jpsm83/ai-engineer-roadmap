# AI Coding Crash Course — Getting to Know Claude Code — Q&A

Fast-reference notes for Matt Pocock's *AI Coding Crash Course* (AI Hero).
**The session → Prompting → IDE review → Checkpoints → Shell and permissions.**

---

## Part 1 — The session

**Question: What is Claude Code?**
A terminal **harness** around a Claude model. It adds filesystem tools, a Bash tool, search, permissions, context management, and checkpoints, which together make it a coding agent.

**Question: Where does a session start?**
Run `claude` in the project directory. The harness loads project instructions and tool definitions before it sees your first message.

**Question: What is the mental model for the session?**
It is a conversation that accumulates tool results. Everything the agent reads or runs stays in the context until you clear or compact, so the session is a budget.

**Question: How do you keep a session focused?**
Do one task per session. Unrelated work leaves residue that colors later answers, and a second task spends the sharp part of the window on the first task's leftovers.

**Question: When should you clear?**
When the task is finished, when the agent is looping on a polluted context, or when you switch to unrelated work. `/clear` starts a new conversation with an empty context and leaves project memory in place.

**Question: When should you compact?**
At a phase boundary inside the same task, when you need the intent and a smaller window. `/compact` summarizes the conversation so far. You can pass focus instructions, such as `/compact focus on the API changes`.

**Question: How do you resume a past session?**
`/resume` reopens a conversation by name or id, or opens the picker. Resume on purpose, because the stored history includes the noise.

**Question: How do you inspect the session?**
`/context` shows what is filling the window. `/context all` expands the breakdown. `/status` shows version, model, account, and connectivity.

**Question: How do you see what a session costs?**
`/usage` shows session cost and plan usage. `/cost` is an alias.

**Question: How do you set effort?**
`/effort` sets reasoning depth for the session. `ultrathink` asks for deeper reasoning on that one turn and leaves the session effort unchanged. `think`, `think hard`, and `think harder` are ordinary prompt text.

**Question: How do you switch models?**
`/model` switches the model and the conversation continues.

**Question: How do you stop a turn that is going wrong?**
`Esc` interrupts the current response or tool call and keeps the work already done. You can type the next message while Claude works, and Claude Code queues it until the turn ends, except commands such as `/status` and `/usage`, which run immediately.

**Question: How do you leave?**
`/exit` leaves Claude Code. `/clear` starts a new conversation in the same process, and `/resume` can reopen the one you left.

---

## Part 2 — Prompting

**Question: What makes a good terminal prompt?**
State the goal, the relevant files, the constraints, and the acceptance criteria. A specific request with a concrete check beats a broad instruction such as "improve the app".

**Question: How do you point Claude at a file?**
Type `@` and a path to include that file and open path autocomplete.

**Question: How do you plan before editing?**
Plan mode explores and writes a plan without editing source until you approve it, unless the session is already in `bypassPermissions`. Enter it with `/plan`, or cycle modes with `Shift+Tab`. On Windows, `Alt+M` cycles modes when the runtime does not enable VT input mode.

**Question: How large should a request be?**
Small enough to review and verify in one sitting. If the task spans several concerns, split it into steps instead of asking for everything at once.

**Question: What should you do when the agent asks a clarifying question?**
Answer it directly and add the missing constraint. A clarifying question is cheaper than a wrong implementation.

**Question: How do you correct the agent?**
Point at the specific behavior and the evidence, such as the failing check and the shape that must stay. Vague displeasure gives the model nothing to act on.

**Question: Why does the agent sometimes ignore a constraint you gave earlier?**
**Attention degradation**. The constraint is still in context but has less influence as the window fills, so restate it next to the work, or clear and reload a smaller context.

---

## Part 3 — IDE review

**Question: How does Claude Code fit an IDE?**
It can run in the IDE terminal, and `/ide` manages IDE integrations. The harness is still Claude Code, and the IDE adds a place to read the diff.

**Question: Why review the diff rather than the agent's summary?**
`/diff` reviews the changes in the working tree. The diff is the **primary source**, and the summary is a **secondary source** written by the party being reviewed.

**Question: How do you steer from the editor?**
Open the relevant file, select the function, and reference it with `@`. That gives the agent a precise target.

---

## Part 4 — Checkpoints

**Question: What is a checkpoint?**
A checkpoint is a restore point for the files Claude's edit tools changed. Keep durable history in Git, because a checkpoint is a harness snapshot of those edits.

**Question: How do you rewind?**
`/rewind` opens the rewind menu, which can restore code, conversation, or both, or summarize part of the conversation. With an empty prompt, `Esc` twice opens the same menu. If the prompt already has text, the same keystroke clears that draft and Up recalls it.

**Question: When is rewinding the better move?**
When a wrong turn has polluted the context or produced a confused diff. The menu puts the selected prompt back in the input so you can edit and resend it, and you should send that prompt before you exit so the rewind sticks.

**Question: What can a rewind discard?**
Any edit the checkpoint was holding, including work you wanted to keep. Commit or stash changes you have not reviewed before you restore code.

---

## Part 5 — The shell

**Question: How does Claude Code run shell commands?**
Through the **Bash tool**. The model emits a tool call, the harness checks permissions, runs the command, and returns the output as a tool result.

**Question: How do you run a command yourself inside the session?**
Start the line with `!`. Claude Code runs the command and adds the command and its output to the conversation. Unless the session is in strict sandbox mode, that command runs outside the sandbox.

**Question: Which commands are worth running?**
Tests, type checks, lints, builds, and `git diff`. These are **automated checks**: deterministic signals the agent can correct from.

**Question: Why do test failures matter more than a claim that tests passed?**
The failure output lands in context with a file, a line, and an assertion. A passing run is evidence, and a sentence that says the tests passed is not.

**Question: What should you read before approving a destructive command?**
The command itself. Watch for deletes, force pushes, database resets, and paths outside the project, and approve only when the blast radius is clear.

**Question: Why does the agent sometimes say it ran a command when it did not?**
The model can describe an action without a tool call, or the harness can deny the call. Check the transcript for the tool call and its result.

**Question: How do you handle a huge command output?**
Ask for the relevant lines, or have the agent write the output to a file and search it. A huge log in context is expensive and dilutes attention.

---

## Part 6 — Permissions

**Question: What is a permission prompt?**
A pause before a tool call the current mode and rules do not already allow. `Esc` on that prompt declines the call, and Claude can try a different approach. `Shift+Tab` on that prompt can allow the action for the rest of the session when that option is offered.

**Question: What does each permission mode allow?**
Cycle modes with `Shift+Tab`. On Windows, `Alt+M` cycles modes when the runtime does not enable VT input mode.
- `default`, shown as Manual, prompts before edits and shell commands.
- `acceptEdits` allows file edits and common filesystem commands such as `mkdir` and `mv`.
- `plan` explores and writes a plan without editing source until you approve it, unless the session is already in `bypassPermissions`.
- `auto` lets a classifier review actions, and it is the usual start for an interactive terminal or VS Code session.
- `dontAsk` denies anything that would prompt, unless a mod you installed approves that call.
- `bypassPermissions` allows everything and belongs only in an isolated environment. Deny rules still apply there.

**Question: How do you choose a mode?**
Use `plan` while you are still deciding the approach, `default` for sensitive edits, `acceptEdits` once you are reviewing each edit, and `auto` when you want the classifier to take the prompts. Reserve `bypassPermissions` for a container or a VM.

**Question: How do you persist permission rules?**
`/permissions` manages allow, ask, and deny rules. Project rules belong in `.claude/settings.json`, and user rules in `~/.claude/settings.json`.

**Question: What should stay behind a prompt or a deny rule?**
Destructive filesystem commands, force pushes, production database access, and anything that reads secrets out of the project. When you are unsure, leave the prompt in place.

**Question: How does the sandbox fit?**
`/sandbox` toggles sandbox mode on supported platforms. It limits what Claude's shell commands can reach, while permission rules decide whether a call runs at all.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Claude Code | Terminal harness that turns Claude into a coding agent |
| `/clear` | New conversation with an empty context; project memory stays |
| `/compact` | Summarize the conversation so far, with optional focus |
| `/resume` | Reopen a conversation by name or id, or open the picker |
| `/context` | Show what is filling the window |
| `/status` | Version, model, account, and connectivity |
| `/usage` | Session cost and plan usage; `/cost` is an alias |
| `/effort` | Session reasoning depth; `ultrathink` is one turn |
| `/model` | Switches the model and keeps the conversation |
| `/plan` | Enter plan mode for the next task |
| `Shift+Tab` | Cycle permission modes; `Alt+M` is the Windows fallback |
| `Esc` | Interrupt the current response or tool call |
| `/rewind` | Restore code, conversation, or both, or summarize part of the session |
| Checkpoint | Restore point for files Claude's edit tools changed |
| `/diff` | Review the working-tree changes |
| `@` | Include a file path in the prompt |
| `!` | Run a shell command and add its output to the conversation |
| Bash tool | Tool that runs a shell command and returns the output |
| `/permissions` | Manage allow, ask, and deny rules |
| `default` | Manual mode: prompt before edits and shell commands |
| `acceptEdits` | Allow file edits and common filesystem commands |
| `plan` | Explore and write a plan without editing source until approved |
| `auto` | Classifier reviews actions instead of prompting each time |
| `dontAsk` | Deny anything that would have prompted |
| `bypassPermissions` | Allow everything; isolated environments only |
| `/sandbox` | Toggle sandbox mode on supported platforms |
| `/exit` | Leave Claude Code |
| Primary source | The diff, file, or raw tool result |
| Secondary source | The agent's account of a primary source |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
