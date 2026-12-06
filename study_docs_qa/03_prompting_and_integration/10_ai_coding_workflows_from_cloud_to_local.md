# AI Coding Workflows: From Cloud to Local — Q&A

Fast-reference notes for Paul Everitt's *AI Coding Workflows: From Cloud to Local* (DeepLearning.AI).
**Workflow levers → a fixed spec → run metrics → focused subagents → cheaper implementers → a swappable harness and provider → local inference → a fully local orchestrator.**

---

## Part 1 — The choices

### What you control

**Question: What are you choosing in an AI coding workflow?**
Three levers: which **model** does each job, where that model runs, and how the **harness** splits the work. A hosted agent that picks the model for you also picks the cost, what leaves your machine, and who does routine edits.

**Question: What does local mean?**
**Local** means you run the model, on a desktop, another machine you control, or a private server. A **hybrid** workflow keeps the planner hosted and the implementer local. Hold the project still and change one layer at a time.

**Question: What stays fixed across every setup?**
A short **constitution**: the **mission** (what it is and for whom), the **tech stack** (language and constraints), and the **roadmap** (ordered phases). One-shot from those files, record the run, and delete the generated code back to that commit, which is lighter than planning, implementing, and verifying one feature at a time. Use one phase per session when the model is small, and split a phase that is too big for it.

**Question: How do you prepare the workspace?**
Create the project, a virtual environment, and a git repo, put the three spec files in the tree, have the agent install dependencies from the tech stack, and commit. Later commits keep the implementer definition and any roadmap split.

---

## Part 2 — Comparing runs

### Metrics

**Question: What do you record for a run?**
Separate the main agent from its subagents and record five numbers: a **turn** (one cycle of plan, tool, and result), **context processed** (tokens read), **tool calls** (file reads, tests, and other outside work), **cost** (metered usage), and **wall clock** (elapsed time, which moves with hardware, so treat it as a rough check).

**Question: How do you read turns against tool calls?**
Tool calls count outside work, and turns count how chatty the model was getting there, so a local model can take many more turns for about the same tool calls. One trace is a sample of where context and money sat: on the parent, on subagents, or off the meter on your hardware.

---

## Part 3 — A single cloud model

### The baseline

**Question: What is the cloud baseline?**
One coding agent, one strong hosted model, and one prompt that builds the roadmap, runs tests, and reviews, so routine edits are billed at that model's rate. In Claude Code, use a current alias such as `sonnet` or `opus`, and start in a new chat.

**Question: Can that baseline spawn a subagent you did not define?**
Yes. Claude Code delegates search and other work to built-in subagents, so count them in the subagent columns.

**Question: How do you validate, then reset?**
Read the agent's review, then run the tests yourself, start the app, and exercise the behavior the mission describes. A "critical" note is often minor. Delete the generated project files after a pass so the next setup sees the same spec.

---

## Part 4 — Smaller contexts

### Context rot and subagents

**Question: What is context rot, and why split before you change models?**
**Context rot** is quality dropping as one window fills: earlier instructions slip and mistakes rise. A frontier window can absorb a small app, and a smaller model can fail even when the text still fits. Split into focused phases on a model you trust, so a failure is about the split.

**Question: What does a subagent change?**
A **subagent** works in a fresh context on one delegated task and returns a summary. The parent writes that delegation and does not pass its transcript. In Claude Code the file is Markdown in `.claude/agents/` for this repo, or `~/.claude/agents/` for every repo, with `name` and `description` required and the body as the system prompt.

**Question: What does the first split cost?**
The parent does less, and the subagents often spend more context, turns, and tool calls than the single conversation did, so total cost can rise while everyone is still on the expensive model. The payoff comes when that isolated work moves to a cheaper or local model.

---

## Part 5 — A cheaper implementer

### Role split

**Question: How do a strong model and a cheap model divide the work?**
The **big brain** plans, writes the handoff, and reviews, and the **little brain** implements one small, specified task. In Claude Code, pin the cheap tier with `model: haiku`. Aliases are `sonnet`, `opus`, `haiku`, and `fable`, or a full id from the current model list; `inherit`, or omitting `model`, uses the parent.

**Question: Which setting wins when several name a model?**
The alias on that Agent tool call wins, then the subagent's `model` field, then `CLAUDE_CODE_SUBAGENT_MODEL`, then the parent. A prompt can request a cheaper alias once. The file is the durable place, and `maxTurns` stops a Claude subagent with a partial result so a weak implementer cannot loop.

**Question: When does the cheaper implementer cost more?**
When its mistakes create repair turns. A phase-sized task and a review by the strong model keep the cheap run cheap, including the initial architecture and any fix sent back through that review.

---

## Part 6 — A swappable harness

### OpenCode and a routing provider

**Question: Why change the harness?**
Claude Code assigns a Claude alias or a full Claude model id, including through a gateway that still serves Claude. **OpenCode** selects `provider/model`, so the agent, the host, and the weights come apart. It runs in the terminal, as a desktop or web app, or inside an editor over **ACP** (Agent Client Protocol).

**Question: Where does OpenCode configuration live?**
Project settings go in `opencode.jsonc` or `.opencode/opencode.jsonc`, and user-wide settings go in `~/.config/opencode/opencode.jsonc`. You can ask OpenCode to edit it. The older form is a bare JSON file.

**Question: What does a routing provider change?**
**OpenRouter** is one account and one key, `OPENROUTER_API_KEY`, in front of a catalog of hosted models, billed per token. Refer to a model as `openrouter/` plus its current id, limit the list to the models this workflow calls, and append `#` plus a variant id when that model advertises one. The same spec can land a similar result, a lower bill is mostly that model's rate, and you still review the diff and run the tests.

---

## Part 7 — A custom implementer

### The agent file

**Question: How do you pin a model to one OpenCode role?**
Add `.opencode/agents/<name>.md`, or `~/.config/opencode/agents/<name>.md` for every project. Set `mode: subagent` or the file defaults to a primary agent, and set `description` because the parent reads it when choosing whom to launch. Set `model` to `provider/model`, or leave it unset and the child inherits the parent session.

```markdown
---
description: Implements one specified task and reports the result
mode: subagent
model: openrouter/<model-id>
steps: 8
---

Do only the assigned task. Report the test result and stop.
```

**Question: What do `steps` and `permissions` do?**
`steps` is a positive cap, and the older name is `maxSteps`: on the last step OpenCode drops tools and asks for a text summary. `permissions` is an ordered list of `action`, `resource`, and `effect` (`allow`, `ask`, or `deny`), last match wins, and the `edit` action covers edit, write, and patch together, so a rule about how to change a file belongs in the prompt. Leave `tools`, `permission`, and `temperature` out of a new file; those V1 fields are deprecated.

**Question: What is a handoff packet?**
The packet is the parent's message for one phase: the task, the files to touch, the files to leave, the test command, and constraints that fit this model. The parent writes it. Smaller packets hold less context, push coordination onto the parent, and can lower the bill by moving bulk work to the cheaper model.

---

## Part 8 — Local models

### Serving a model you control

**Question: What runs a local model, and how do you make it fit?**
**LM Studio**, or the `lms` CLI, downloads, loads, and serves the model. `lms get` downloads, with `--gguf` or `--mlx` to pick llama.cpp (macOS, Windows, and Linux) or MLX (Apple Silicon), and `@` plus a quant name for a smaller, less accurate quantization. Run `lms load --estimate-only <model_key>`, then `lms load <model_key> --context-length <tokens>` with a window the subagent will fill, and lower that length when the estimate does not fit.

**Question: How does OpenCode see LM Studio?**
`lms server start` serves an OpenAI-compatible API at `http://127.0.0.1:1234/v1`, and OpenCode discovers models from `/api/v1/models`. Set `providers.lmstudio.settings.baseURL` when the server is on another host. The first request pays the load, a later one is faster while the model stays resident, and the server log is the check that the call landed there.

### A local implementer

**Question: How do you give a small local model a fair job?**
Keep the parent hosted, point the implementer at the loaded local id, and make each phase one packet you review before the next. The parent can step down to a smaller hosted model on the way to a local parent. Tell the implementer to touch only assigned files, re-read before a full-file write, skip a recursive listing of the virtual environment, run the given test command, and stop on failure.

**Question: Are those prompt lines requirements?**
They persuade, and a weak model will sometimes ignore a line, botch a surgical edit, or edit a file it was told to leave, so read the packet and the diff. The local implementer adds no metered token cost. The hosted parent still does, and it now holds most of the context: specs, packets, and phase reviews.

---

## Part 9 — A fully local orchestrator

### Both roles on your hardware

**Question: What does moving the parent local demand?**
The parent plans, writes the handoff, and reviews, so give it a larger model than the implementer. Load it the same way and select it as the session model. If `lms load --estimate-only` does not fit beside the implementer, use a smaller quant, keep the parent hosted, or run one model at a time.

**Question: How do you repair a phase, and what do the numbers mean?**
The parent sends a new packet with the failing test and the files involved, the implementer reports and stops, and you run the tests and use the app yourself. With both roles local, metered cost goes to zero. A jump in turns with little change in tool calls means a chattier model, and quality still depends on phase size, the packet, and your review.

**Question: How do you choose after the comparison?**
Stay on one hosted agent when the job is small and the bill is acceptable, move routine phases to a cheaper or local implementer when the spec is tight, and take the parent local when the prompts must stay on hardware that can hold the model. The layers outlive the products: spec, harness, provider, model, and split. Few harnesses are built for small models, so later gains are as likely to come from the agent as from a new checkpoint.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Harness | Coding agent that plans, calls tools, and edits |
| Model alias | Claude Code tier name, such as `haiku`, for a current model |
| Local | A model you run on hardware you control |
| Hybrid | Hosted parent with a local implementer |
| Constitution | Mission, tech stack, and roadmap held fixed |
| Mission | Who the project is for, and what is in scope |
| Tech stack | Languages, frameworks, and constraints |
| Roadmap | Ordered phases and tasks |
| Turn | One cycle of plan, tool, and result |
| Context processed | Tokens read during a run |
| Tool call | One external action, such as a file read or a test |
| Wall clock | Elapsed time, moved by hardware and load |
| Context rot | Quality loss as one window fills |
| Subagent | Child session that returns a summary |
| Big brain | Model that plans, hands off, and reviews |
| Little brain | Cheaper or local model for one small task |
| Routing provider | One key in front of many hosted models |
| ACP | Protocol an editor uses to host a coding agent |
| Handoff packet | Scoped task, files, and checks for one phase |
| Quantization | Smaller, less precise model weights |
| Context length | Token window set when a local model loads |
| `steps` | OpenCode cap on steps for one agent |
| `maxTurns` | Claude Code cap on turns for one subagent |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
