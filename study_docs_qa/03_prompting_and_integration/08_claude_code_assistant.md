# Claude Code: A Highly Agentic Coding Assistant — Q&A

Fast-reference notes for Elie Schoppik's *Claude Code: A Highly Agentic Coding Assistant* (DeepLearning.AI).
**Agentic coding → Project memory and context → Feature prompts and plan mode → Tests and subagents → Parallel sessions → GitHub and hooks → Notebooks and dashboards → Design mockups.**

---

## Part 1 — Agentic coding

### What Claude Code does

**Question: What is Claude Code?**
An **agentic coding assistant** that plans, edits, runs, and revises code in your project across many steps. It navigates the codebase with tools, reloads project instructions every session, and can run in more than one session at once.

**Question: Where do you start a session?**
Run `claude` in the project directory, including an IDE terminal. `/ide` manages IDE integrations.

**Question: How do you install Claude Code?**
Use the native installer, then run `claude --version` in a new terminal. (1) macOS, Linux, and WSL: `curl -fsSL https://claude.ai/install.sh | bash`. (2) Windows PowerShell: `irm https://claude.ai/install.ps1 | iex`. (3) Windows CMD: `curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd`. On native Windows, Git for Windows supplies the Bash tool; otherwise Claude Code uses PowerShell.

**Question: Can you install Claude Code with npm?**
Yes. Node.js 22 or later, then `npm install -g @anthropic-ai/claude-code@latest`, without `sudo`. The lesson notes still show Node.js 18.

**Question: How do you see what a session costs?**
`/usage` shows session cost and plan usage. `/cost` is an alias.

**Question: How do you leave?**
`/exit` leaves Claude Code.

---

## Part 2 — Project memory and context

### Instruction files

**Question: What is CLAUDE.md?**
A Markdown file of build commands, architecture, style, and other rules loaded at the start of every session. Keep it to facts that are true on every turn.

**Question: How do you create CLAUDE.md?**
`/init` writes a starter `CLAUDE.md` from the repo. If `CLAUDE.md` already exists, `/init` suggests improvements and does not overwrite it.

**Question: Where can instruction files live?**
Shared project instructions go in `./CLAUDE.md` or `./.claude/CLAUDE.md`. Personal defaults for every project go in `~/.claude/CLAUDE.md`. Notes only you need in this repo go in `./CLAUDE.local.md`, which should stay out of git.

**Question: How does Claude Code load AGENTS.md?**
Claude Code reads `AGENTS.md` when that directory has no `CLAUDE.md` or `CLAUDE.local.md`. If a `CLAUDE.md` is present, that file is what loads.

**Question: How do you edit memory during a session?**
`/memory` edits instruction files and toggles auto memory. Auto memory is on by default in a local session, and a session loads at most the first 200 lines or 25 KB of `MEMORY.md`, whichever comes first.

**Question: When should a fact go in CLAUDE.md?**
When Claude repeats a mistake, when a review catches a project rule, or when you keep retyping the same constraint. A multi-step procedure belongs in a skill, because the skill body loads only when that skill is used.

### Context control

**Question: How do you learn an unfamiliar codebase?**
Ask for an overview, then the data models, then the path one request takes from the interface to the response. Switch from exploration to implementation in a fresh conversation. `/clear` starts a new conversation with an empty context and leaves project memory in place.

**Question: How do you point Claude at a file?**
Type `@` and a path to include that file and open path autocomplete.

**Question: How do you stop a turn that is going wrong?**
`Esc` interrupts the current response or tool call and keeps the work already done.

**Question: How do you rewind?**
`/rewind` opens the rewind menu, which can restore code, conversation, or both, or summarize part of the conversation. With an empty prompt, `Esc` twice opens the same menu. If the prompt already has text, the same keystroke clears that draft and Up recalls it.

**Question: What is the difference between /clear and /compact?**
`/compact` summarizes the conversation so far. You can pass focus instructions, such as `/compact focus on the API changes`. `/clear` starts a new conversation with an empty context and leaves project memory in place.

**Question: How do you run a shell command inside the session?**
Start the line with `!`. Claude Code runs the command and adds the command and its output to the conversation. Unless the session is in strict sandbox mode, that command runs outside the sandbox.

---

## Part 3 — Feature prompts and plan mode

### A specific request

**Question: What makes a feature request specific?**
Name the files with `@`, describe the current behavior, and describe the result, including where it should appear and what must stay the same. A follow-up can point at a visual problem with a pasted screenshot.

**Question: How do you paste a screenshot?**
Paste a screenshot with `Ctrl+V` (`Cmd+V` in iTerm2, `Alt+V` on Windows and WSL).

**Question: How do you make Claude plan before it edits?**
Plan mode explores and writes a plan without editing source until you approve it, unless the session is already in `bypassPermissions`. Enter it with `/plan`, or cycle modes with `Shift+Tab`. On Windows, `Alt+M` cycles modes when the runtime does not enable VT input mode.

### MCP servers

**Question: What does an MCP server add?**
Tools Claude Code does not have by itself, such as a browser or a design file. `/mcp` lists MCP servers and their tools.

**Question: How do you add an MCP server?**
Register a server from the shell, not inside the session. For an HTTP server, run `claude mcp add --transport http <name> <url>`. For a local process, run `claude mcp add --transport stdio <name> -- <command>`, then start a new session and check with `/mcp`.

**Question: How do you allow one MCP tool without a prompt every time?**
`/permissions` manages allow, ask, and deny rules. Allow the tool by the full name `/mcp` shows, which has the form `mcp__<server>__<tool>`.

---

## Part 4 — Tests and subagents

### Tests before the fix

**Question: How should you debug a failure?**
In plan mode, ask for tests of the failing behavior, run them, and propose a fix from the failures. Name the symptom and the functions under test, and ask for checks of observable results: calls made, tools run, and values returned.

### Reasoning and subagents

**Question: How do you ask for deeper reasoning on one turn?**
`/effort` sets reasoning depth for the session. `ultrathink` asks for deeper reasoning on that one turn and leaves the session effort unchanged. `think`, `think hard`, and `think harder` are ordinary prompt text.

**Question: What is a subagent?**
The Agent tool launches a subagent with its own context window. The older name is Task. Ask for several when you want parallel exploration before any code is written.

**Question: How do you get a refactor plan before any edits?**
State the current behavior, the desired behavior, a step limit, and the stop conditions, and ask for plans only. After you accept a plan, request tests of the external behavior.

---

## Part 5 — Parallel sessions

### Saved prompts

**Question: Where do you save a repeated prompt?**
A project skill is `.claude/skills/<name>/SKILL.md`, and a personal skill is `~/.claude/skills/<name>/SKILL.md`.

**Question: How do you run that prompt?**
You invoke a skill as `/<name>`, and the body loads only when that skill is used. A Markdown file in `.claude/commands/` is the older form and still works. Text after the name is available as `$ARGUMENTS`.

### Git worktrees

**Question: What is a git worktree?**
A second checkout of the same repository in another directory. Each worktree has its own files and branch and shares the repository's git history, so two sessions can edit independent features at the same time.

**Question: How do you run several Claude sessions on one repo?**
Commit first. `git worktree add -b <branch> <path>` creates a second checkout, and you run `claude` in that directory with only that ticket. Commit inside the worktree, then merge it back.

---

## Part 6 — GitHub and hooks

### GitHub

**Question: What does the Claude GitHub integration do?**
`/install-github-app` installs the Claude GitHub App for a github.com repository and can add the Actions workflows. After that, `@claude` in a pull request or issue comment can analyze code, implement a change, or open a pull request. A GitLab or Bitbucket remote makes the command print a notice and exit.

### Hooks

**Question: What is a hook?**
A shell command Claude Code runs at a lifecycle point, such as `PreToolUse`, `PostToolUse`, `SubagentStop`, or `Stop`. A `PreToolUse` hook can block the call, which an instruction in `CLAUDE.md` cannot guarantee. `/hooks` views the configuration.

---

## Part 7 — Notebooks and dashboards

### Refactor, then present

**Question: How do you ask Claude to refactor an analysis notebook?**
Point at the notebook and the data with `@`. Ask Claude to keep the existing analysis and charts, and state the section order, the documentation, which logic becomes reusable functions, and that the analysis must not invent thresholds.

**Question: How do you turn that notebook into a dashboard?**
Use a second prompt that names the app framework, the chart library, and the layout: a global filter, summary cards, a chart grid, and the rules for units and trend colors.

---

## Part 8 — Design mockups

### Figma

**Question: How do you connect Claude Code to Figma?**
Figma's recommended path is the remote server: run `claude plugin install figma@claude-plugins-official`, restart, and sign in from `/plugin` on the Installed tab. If plugins are blocked, run `claude mcp add --transport http figma https://mcp.figma.com/mcp`, start a new session, and authenticate from `/mcp`. The lesson notes add a local stdio server instead.

**Question: How does the desktop Figma server work?**
It listens at `http://127.0.0.1:3845/mcp` and needs the desktop app plus a Dev or Full seat on a Professional, Education, Organization, Government, or Enterprise plan. With nothing selected, press `Shift+D`, enable the server in the right sidebar, and run `claude mcp add --transport http figma-desktop http://127.0.0.1:3845/mcp`. The lesson notes use a Preferences item and a different server name.

**Question: How do you ask Claude to implement a mockup?**
Paste a link to the frame, and ask Claude to read it through the Figma server and build the page. Then ask it to check the running page against the frame.

**Question: How do you fill the charts with live data?**
A follow-up prompt names the data source and any credential it needs before the charts can load live series.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Claude Code | Agent that plans, edits, runs, and revises project code |
| `CLAUDE.md` | Instructions loaded at the start of every session |
| `AGENTS.md` | Project instructions loaded when no `CLAUDE.md` is present |
| `/init` | Write or improve `CLAUDE.md` from the repo |
| `/memory` | Edit instruction files and toggle auto memory |
| Auto memory | Notes reloaded at start; first 200 lines or 25 KB of `MEMORY.md`, whichever is first |
| `@` | Include a file path in the prompt |
| `/clear` | New conversation with an empty context; project memory stays |
| `/compact` | Summarize the conversation so far, with optional focus |
| `/rewind` | Restore code, conversation, or both, or summarize part of the session |
| `Esc` | Interrupt the current response or tool call |
| Plan mode | Explore and write a plan without editing source until approved |
| `/plan` | Enter plan mode |
| `Shift+Tab` | Cycle permission modes; `Alt+M` is the Windows fallback |
| `/effort` | Session reasoning depth; `ultrathink` is one turn |
| `ultrathink` | Deeper reasoning for one turn, without changing session effort |
| Agent tool | Launches a subagent; the older name is Task |
| MCP | External tool server |
| `/mcp` | List MCP servers and their tools |
| `/permissions` | Manage allow, ask, and deny rules |
| Skill | `SKILL.md` workflow, run as `/<name>`, body loaded when used |
| `.claude/commands/` | Older single-file command form; still runs as `/<name>` |
| Git worktree | Extra checkout so sessions edit one repo in parallel |
| `/install-github-app` | Install the Claude GitHub App for a github.com repository |
| Hook | Shell command at a lifecycle point, such as `PreToolUse` |
| `/hooks` | View hook configuration |
| `/usage` | Session cost and plan usage; `/cost` is an alias |
| `/exit` | Leave Claude Code |
| `!` | Run a shell command and add its output to the conversation |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
