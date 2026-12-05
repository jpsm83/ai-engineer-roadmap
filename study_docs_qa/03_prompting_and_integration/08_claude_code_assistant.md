# Claude Code: A Highly Agentic Coding Assistant — Q&A

Fast-reference notes for Elie Schoppik's *Claude Code: A Highly Agentic Coding Assistant* (DeepLearning.AI).
**What Claude Code is → Project memory and context → Adding features → Testing, debugging, and refactoring → Parallel sessions → GitHub integration and hooks → Notebooks and dashboards → Design mockups.**

---

## Part 1 — What Claude Code is

### Agentic coding assistant

**Question: What is Claude Code?**
An **agentic coding assistant** that plans, edits, runs, and revises code in your project for longer than a single completion. It navigates the codebase with tools, reloads project instructions every session, and can run in more than one session at once.

**Question: Where do you start a session?**
Run `claude` in the project directory, including VS Code's integrated terminal. The course notes say that launch installs the VS Code extension and needs `code` on your PATH.

**Question: How do you install Claude Code?**
Use the native installer, then check `claude --version` in a new terminal. (1) macOS, Linux, and WSL: `curl -fsSL https://claude.ai/install.sh | bash`. (2) Windows PowerShell: `irm https://claude.ai/install.ps1 | iex`. (3) Windows CMD: `curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd`. On native Windows, Git for Windows supplies Bash for the shell tool. PowerShell is the fallback.

**Question: Can you install Claude Code with npm?**
Yes. Node.js 22 or later, then `npm install -g @anthropic-ai/claude-code@latest`, without `sudo`. The lesson notes still show Node.js 18 and `npm install -g @anthropic-ai/claude-code`.

**Question: How do you see what a session costs?**
Run `/usage`. `/cost` is an alias for the same session cost and plan usage.

---

## Part 2 — Project memory and context

### CLAUDE.md

**Question: What is CLAUDE.md?**
A Markdown file of build commands, architecture, style, and other rules loaded at the start of every session. Keep it to facts that are true on every turn.

**Question: How do you create CLAUDE.md?**
Run `/init`. Claude scans the repo and writes a starter file from commands and conventions it can see. If `CLAUDE.md` already exists, `/init` suggests improvements and leaves that file in place.

**Question: Where can instruction files live?**
Shared project instructions go in `./CLAUDE.md` or `./.claude/CLAUDE.md`. Personal defaults for every project go in `~/.claude/CLAUDE.md`. Notes only you need in this repo go in `./CLAUDE.local.md`, which should stay out of git.

**Question: How do you add a memory during a session?**
Run `/memory` to edit the instruction files and to toggle **auto memory**. Auto memory is on by default in a local session you start yourself: Claude stores notes about your corrections, and a session loads at most the first 200 lines or 25 KB of `MEMORY.md`. Current docs do not list the `#` quick-memory line shown in the lesson notes.

**Question: When should a fact go in CLAUDE.md?**
When Claude repeats a mistake, when a review catches a project rule, or when you keep retyping the same constraint. A multi-step procedure belongs in a skill, because the skill body loads only when that skill is used.

### Context control

**Question: How do you learn an unfamiliar codebase?**
Ask for an overview, then the data models, then the path one request takes from the interface to the response. Name a known file with `@`, and run `/clear` before you switch from exploration to implementation.

**Question: How do you point Claude at a file?**
Type `@` and the path. That includes the file in the request and opens path autocomplete.

**Question: How do you stop a turn that is going wrong?**
Press `Esc`. That interrupts the current response or tool call and keeps the work already done, so you can correct the next step.

**Question: How do you rewind a session?**
With an empty prompt, press `Esc` twice to open the rewind menu, which can restore code and the conversation to an earlier point. If the prompt already has text, the same keystroke clears that draft and saves it so Up can recall it.

**Question: What is the difference between /clear and /compact?**
`/clear` starts a new conversation and leaves project memory in place. `/compact` summarizes the current conversation so you continue the same task in a smaller window, and it accepts a focus such as `/compact focus on the API changes`.

**Question: How do you run a shell command inside the session?**
Start the line with `!`, for example `!pwd`. Claude Code runs it and adds the output to the session. Type `exit` to leave Claude Code.

---

## Part 3 — Adding features

### Prompts and plan mode

**Question: What makes a feature request specific?**
Name the files with `@`, describe the current behavior, and describe the result, including where it should appear and what must stay the same. A follow-up can point at a visual problem with a pasted screenshot.

**Question: How do you paste a screenshot into the prompt?**
Paste a capture with `Ctrl+V`. The lesson notes use `Cmd+Shift+Ctrl+4` on Mac and `Win+Shift+S` on Windows, and say paste may fail on Windows.

**Question: How do you make Claude plan before it edits?**
Use **plan mode**, where Claude explores and writes a plan and leaves source files unchanged. Enter it with `/plan`, or cycle modes with `Shift+Tab` (manual, accept-edits, plan, and others). On Windows, `Alt+M` cycles modes when `Shift+Tab` is not recognized.

### MCP servers

**Question: What does an MCP server add?**
Tools Claude Code does not have by itself. In this course, Playwright opens the running app and takes screenshots, and Figma reads a design mockup into the session.

**Question: How do you add the Playwright server?**
Leave Claude Code, run `claude mcp add playwright npx @playwright/mcp@latest`, start a new session, and confirm the server with `/mcp`.

**Question: How do you allow one MCP tool without a prompt every time?**
Run `/permissions` and add an allow rule for the tool's full name, such as `mcp__playwright__browser_take_screenshot`. Find that name under `/mcp`, then the server, then its tool list.

---

## Part 4 — Testing, debugging, and refactoring

### Tests before the fix

**Question: How should you debug a failure with Claude Code?**
In plan mode, ask for tests of the failing behavior, save them in a tests directory, run them, and propose a fix from the failures. Name the symptom and the functions under test, and ask for checks of observable results: calls made, tools run, and values returned.

### Deeper reasoning and subagents

**Question: How do you ask for deeper reasoning on one turn?**
Include the keyword `ultrathink` to request deeper reasoning on that turn while leaving the session effort level unchanged. `think`, `think hard`, and `think harder` are ordinary prompt text. `/effort` sets depth for the whole session.

**Question: What is a subagent?**
A separate agent the **Task** tool launches for one multi-step job, with its own context window. Ask for several general-purpose subagents when you want parallel brainstorming before any code is written.

**Question: How do you get a refactor plan before any edits?**
State the current behavior, the desired behavior, a step limit, and the stop conditions, and ask parallel subagents for plans only. After you accept a plan, request tests of the external behavior and a system-prompt update if the model's instructions must change.

---

## Part 5 — Parallel sessions

### Saved commands

**Question: How do you save a repeated prompt as a command?**
Put a Markdown file in `.claude/commands/`, restart, and run `/` plus the file name. `.claude/commands/implement-feature.md` is `/implement-feature`, and `$ARGUMENTS` is the text after the command. A workflow that needs extra files belongs in `.claude/skills/<name>/SKILL.md` and is still invoked as `/<name>`.

### Git worktrees

**Question: What is a git worktree?**
A second checkout of the same repository in another directory. Each worktree has its own files and branch and shares the repository's git history, so two sessions can edit independent features at the same time.

**Question: How do you run several Claude sessions on one repo?**
Commit first, make a folder such as `.trees`, and add one worktree per feature with `git worktree add .trees/<feature>`. Run `claude` in each worktree and give that session only its feature. Commit inside each worktree, close those sessions, and merge the worktrees into the main branch, resolving conflicts as they appear.

---

## Part 6 — GitHub integration and hooks

### GitHub

**Question: What does the Claude GitHub integration do?**
After setup, `@claude` in a pull request or an issue can analyze code, implement a change, open a pull request, or review one. In a github.com repository you administer, run `/install-github-app` inside `claude` to install the GitHub App and, if you accept it, the Actions workflows. A GitLab or Bitbucket remote makes the command print a notice and exit.

### Hooks

**Question: What is a hook?**
A shell command Claude Code runs at a set point in the session. This course uses `PreToolUse` before a tool runs, `PostToolUse` after a tool succeeds, `SubagentStop` when a subagent finishes, and `Stop` when Claude finishes responding. A `PreToolUse` hook can block the call, which an instruction in `CLAUDE.md` cannot guarantee.

---

## Part 7 — Notebooks and dashboards

### Refactor, then present

**Question: How do you ask Claude to refactor an analysis notebook?**
Point at the notebook and the data directory with `@`. Ask Claude to keep the existing analysis and charts, then specify the section order, the documentation, reusable functions in separate modules, a configurable date filter, and a requirements file. State that the analysis must not invent business thresholds.

**Question: How do you turn that notebook into a dashboard?**
Use a second prompt that names the app framework, the chart library, and the layout: a global filter, summary cards, a chart grid, and rules for units and trend colors. This course uses Streamlit for the app and Plotly for the charts.

---

## Part 8 — Design mockups

### Figma and a visual check

**Question: How do you connect Claude Code to Figma?**
Figma's recommended path is the remote server. Run `claude plugin install figma@claude-plugins-official`, restart, and sign in from `/plugin`. If plugins are blocked, run `claude mcp add --transport http figma https://mcp.figma.com/mcp`, start a new session, and authenticate from `/mcp`.

**Question: How does the desktop Figma server in the lesson work?**
It still listens at `http://127.0.0.1:3845/mcp` and needs the desktop app plus a Dev or Full seat on a Professional, Education, Organization, Government, or Enterprise plan. With nothing selected, press `Shift+D`, enable the server in the right sidebar, and run `claude mcp add --transport http figma-desktop http://127.0.0.1:3845/mcp`. The lesson notes use the name `figma-dev-mode-mcp-server` and a Preferences menu item.

**Question: How do you ask Claude to implement a mockup?**
In the app directory, run `npx create-next-app@latest .`, then paste a link to the frame (right-click, Copy link to selection; the lesson notes use `Ctrl+L` or `Cmd+L`). Ask Claude to read that link through the Figma server, build the page with Recharts, and check it with Playwright.

**Question: How do you fill the charts with live data?**
A follow-up prompt names the data source. This course uses the FRED API, which needs an API key before the charts can load live series.

**Question: What other Figma server do the lesson notes show?**
Framelink over stdio: `claude mcp add "Framelink Figma MCP" -- npx -y figma-developer-mcp --figma-api-key=YOUR-KEY --stdio`. The notes also show the same arguments passed through `claude mcp add-json`.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Claude Code | Agent that plans, edits, runs, and revises project code |
| `CLAUDE.md` | Instructions loaded at the start of every session |
| `/init` | Create or improve `CLAUDE.md` from the repo |
| `/memory` | Edit instruction files and toggle auto memory |
| Auto memory | Claude's own notes, first 200 lines or 25 KB |
| `@` | Include a file path in the prompt |
| `/clear` | New conversation; project memory stays |
| `/compact` | Summarize the conversation and continue |
| Plan mode | Propose a plan without editing source |
| `Shift+Tab` | Cycle permission modes, including plan |
| `ultrathink` | Deeper reasoning for that one turn |
| `/effort` | Reasoning depth for the whole session |
| Task | Launches a subagent with its own context |
| MCP | External tool server, such as Playwright or Figma |
| `/mcp` | List MCP servers and their tools |
| `/permissions` | Allow or deny a tool by its full name |
| Custom command | Prompt file in `.claude/commands/`, run as `/name` |
| Skill | `SKILL.md` workflow, run as `/name`, loaded when used |
| Git worktree | Extra checkout so sessions edit one repo in parallel |
| `/install-github-app` | Install the Claude GitHub App and Actions workflows |
| Hook | Shell command at a lifecycle point, such as `PreToolUse` |
| `/usage` | Session cost and plan usage; `/cost` is an alias |

---

*Study aid; for authoritative content, refer to the official DeepLearning.AI course.*
