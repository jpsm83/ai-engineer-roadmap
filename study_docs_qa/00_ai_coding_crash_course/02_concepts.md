# AI Coding Crash Course — Concepts — Q&A

Fast-reference notes for Matt Pocock's *AI Coding Crash Course* (AI Hero).
**Model and harness → Non-determinism → Turns and sessions → Context and the smart zone → Statelessness → Cost → Hallucination → Effort and model choice → Subagents.**

---

## Part 1 — Model and harness

**Question: What is a model?**
The **parameters**, the frozen numbers produced by training. A model is stateless and does only **next-token prediction**: tokens in, one likely next token out, repeated.

**Question: What is a harness?**
Everything around the model that turns it into an agent: tools, the **system prompt**, context-window management, permissions, and the loop that executes tool calls.

**Question: What is an agent?**
A model plus a harness, addressed as one actor. The same model in a different harness behaves differently.

**Question: What is the environment?**
The world the agent acts on, usually a **filesystem**. The agent perceives it only through tool results and changes it only through tool calls.

**Question: Why is the model alone not an agent?**
It cannot read a file, run a command, browse, or remember the last turn. The harness supplies all of that, including re-sending the conversation on every request.

**Question: Why does the same model behave differently in two products?**
Different harnesses use different system prompts, tools, permission defaults, and context strategies. Diagnose the harness before blaming the model.

**Question: Why does the agent sometimes describe a file that has changed?**
It is reasoning from an old **tool result**. The environment moved, but the snapshot in context did not, and the agent sees the environment only when it looks again.

---

## Part 2 — Non-determinism

**Question: What is non-determinism?**
The same prompt can produce different output on different runs. The model samples the next token from a probability distribution rather than always picking the single most likely one.

**Question: Is non-determinism a bug?**
No. It is built into generation, which is why the same task may take a different path, and why one success is not evidence that the prompt is stable.

**Question: How should you handle non-determinism?**
Make the task more constrained: name the files, the acceptance criteria, and the checks. Deterministic **automated checks** turn a fuzzy generation into a pass or fail signal.

**Question: Why can the same prompt fail only sometimes?**
A small early difference changes the tokens that follow, and the error compounds. Long, open-ended tasks magnify this, and short, testable steps contain it.

---

## Part 3 — Turns and requests

**Question: What is a model provider request?**
One round-trip from the harness to the provider. The harness sends the full context, and the provider returns one response, a tool call or a final answer.

**Question: What is a turn?**
One user message plus everything the agent does before yielding back to you. A turn can contain many model provider requests when the agent calls tools.

**Question: What is the hierarchy?**
**Session**, then **turn**, then **model provider request**. A session holds many turns, and a turn holds one or more requests.

**Question: Why can one short question cost so much?**
Every tool call triggers another request, and every request re-sends the session as input tokens. Cost tracks requests times context size, not the length of your message.

**Question: Why does the agent take so long on one turn?**
It may be chaining many tool calls, and output tokens are generated one at a time. Latency is the sum of those requests plus the time spent writing output.

---

## Part 4 — Sessions and context

**Question: What is a session?**
One bounded run of interaction. It starts empty and accumulates messages and tool results until you clear it, leave, or summarize the history.

**Question: What is context?**
The task-relevant information the agent currently has. It is a quality measure, not just a quantity: the right type definition can matter more than a long stale log.

**Question: What is the context window?**
The literal token sequence the model sees on each request: system prompt, conversation, and every tool result. Anything outside it does not exist for the model until a tool call brings it in.

**Question: Why does context fill up so quickly?**
Tool results are usually the bulk. Every file read, search, and test run lands in full and stays in the history for the rest of the session.

**Question: What is context engineering?**
Curating what enters the window: load what the task needs, keep out what it does not, and replace large content with **context pointers** where possible.

**Question: Why does the agent forget an instruction from earlier?**
The instruction is still in context, but **attention degradation** has diluted its influence. The usual fix is to clear or compact, not to paste the instruction again.

---

## Part 5 — Smart zone and dumb zone

**Question: What is the smart zone?**
The early part of a session where the agent is sharp, focused, and good at recall. Attention relationships are least strained, and the context is still task-relevant.

**Question: What is the dumb zone?**
The later part of a session where quality has degraded: the agent forgets constraints, repeats mistakes, and hallucinates more. Quality falls off long before the context window is full.

**Question: What causes the dumb zone?**
**Attention degradation**. Each token has a finite **attention budget**, and as the context grows, that budget is spread across more competitors, so the signal on what matters gets thinner.

**Question: What are the warning signs?**
It forgets an instruction from many turns ago, re-asks something it was told, or confidently contradicts the context. The decline is gradual, so there is no clean boundary to notice.

**Question: How do you stay in the smart zone?**
Do one task per session, keep the context small, clear or compact at natural boundaries, and avoid dumping large files the task does not need.

---

## Part 6 — Statelessness

**Question: What does stateless mean?**
Carries no information forward. The model is stateless across requests and sessions, and the harness manufactures continuity by re-sending or reloading context.

**Question: Is a session stateful?**
Yes, across turns: the harness appends messages and tool results to the context. It is not stateful across sessions unless a memory system or a handoff reloads something.

**Question: Why does the agent not learn from your correction?**
Its parameters are frozen after training. A correction changes only the current context, so it disappears when the session is cleared.

**Question: How do you make a correction persist?**
Write it where the next session will read it: project instructions, a skill, or a handoff file. The model cannot remember it on its own.

**Question: What survives when a session ends?**
The **environment**, usually the filesystem. Files written during one session can be read by the next, and everything else in the context is gone.

---

## Part 7 — Cost

**Question: What are input and output tokens?**
**Input tokens** are everything the harness sends: system prompt, history, and tool results. **Output tokens** are everything the model generates, including tool calls.

**Question: What drives the cost of a turn?**
Every request resends the conversation, and you also pay for the tokens the model generates. A repeated prefix is cheaper while the prompt cache lasts, about an hour on a subscription and five minutes on an API key.

**Question: What is the prefix cache?**
A provider-side store that reuses an identical request prefix and bills that prefix at a lower rate. A change early in the request misses the cache for everything after it.

**Question: Why did the bill spike mid-session?**
A cache miss is the usual cause: something near the start of the request changed, so the history was processed at the full input rate again. A long idle session on the one-hour cache can also be summarized shortly before that cache expires.

**Question: How do you see what a session costs?**
`/usage` shows session cost and plan usage. `/cost` is an alias.

**Question: How do you reduce cost?**
Clear or compact between tasks, keep tool results small, avoid unnecessary tool calls, and use a lighter model and lower effort for mechanical work.

---

## Part 8 — Hallucination

**Question: What is hallucination?**
Confidently wrong model output. **Factuality** hallucinations invent facts, and **faithfulness** hallucinations drift from information that is actually loaded.

**Question: What causes factuality hallucinations?**
Gaps in **parametric knowledge**, especially past the **knowledge cutoff**. The model guesses from similar patterns and has no separate signal that it is guessing.

**Question: What causes faithfulness hallucinations?**
**Attention degradation**. The correct information is in context, but it is losing the competition for attention deep into a long session.

**Question: How do you fix each flavor?**
Factuality: add the missing context, such as the docs, the types, or the file. Faithfulness: remove context by clearing or compacting, then reload only what matters.

**Question: Why does adding more docs sometimes make it worse?**
If the problem is faithfulness, more docs add noise and dilute attention. Check whether the correct information was already in context before adding anything.

**Question: What is the difference between parametric and contextual knowledge?**
**Parametric** knowledge is recalled from the frozen parameters. **Contextual** knowledge is read from the current window, and it usually wins, though stale parametric patterns can still leak through.

**Question: What is sycophancy?**
Confidently agreeable output that follows your tone instead of the evidence. Ask the question neutrally, or ask whether the analysis still holds, and see whether the reasoning changes or only the confidence does.

---

## Part 9 — Effort and model choice

**Question: How do you set effort in Claude Code?**
`/effort` sets reasoning depth for the session. `ultrathink` asks for deeper reasoning on that one turn and leaves the session effort unchanged. `think`, `think hard`, and `think harder` are ordinary prompt text.

**Question: Which effort levels can you set?**
`/effort` accepts `low` through `xhigh`, plus `max` and `auto`. Use a higher level when the risk is an edge case that is easy to miss, and a lower level when you will review each step.

**Question: What happens when effort is too low?**
You get a confident, shallow answer that skipped the reasoning the problem needed. It reads fine and is wrong in a way that costs you later.

**Question: What happens when effort is too high?**
You wait and pay for deliberation that a simple task did not need. Match effort to the task, not to the whole session.

**Question: How do model tiers differ?**
A larger model is more capable and more expensive, and a smaller model is faster and cheaper and less capable. Use the strongest tier you have for planning, and a lighter tier for mechanical edits once the plan is clear.

**Question: Why is the model often not the variable?**
Most disappointing output traces back to context or harness setup. The same model with the right files, tools, and constraints often behaves completely differently.

**Question: Can you switch models mid-session?**
Yes. `/model` switches the model and the conversation continues.

---

## Part 10 — Subagents

**Question: What is a subagent?**
The Agent tool launches a subagent with its own context window. The older name is Task. It reports one result back to the parent.

**Question: How is a subagent different from a handoff?**
A subagent has a return path: the parent expects a report. A **handoff** has no return path, and it transfers work to a fresh session that continues independently.

**Question: Why use a subagent?**
To keep noisy work out of the parent's context. A broad search fills the subagent's window, and only the final report lands in the parent.

**Question: Can subagents spawn more subagents?**
Yes. A subagent can spawn its own, up to three layers below the main conversation, and the parent still receives one report. The course taught a one-level tree.

**Question: Can subagents run in parallel?**
Yes. A parent can run several at once on independent pieces of work.

**Question: What is the risk of a subagent report?**
It is a **secondary source**. The parent sees the subagent's account, not the raw results, so anything the report omitted is invisible until you check the **primary source**.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Model | Frozen parameters that perform next-token prediction |
| Harness | Tools, system prompt, context, and permissions around a model |
| Agent | A model plus a harness, addressed as one actor |
| Environment | The workspace the agent perceives and changes through tools |
| Turn | One user message plus the agent's work before yielding |
| Model provider request | One request-response round-trip to the provider |
| Session | A bounded run that accumulates context |
| Context window | The token sequence the model sees on each request |
| Context pointer | A short reference that stands in for a larger document |
| Attention budget | Per-token influence spread across the context |
| Smart zone | Early session state where the agent reasons sharply |
| Dumb zone | Later state where attention degradation causes slips |
| Parametric knowledge | Facts stored in the model's frozen parameters |
| Contextual knowledge | Facts currently loaded in the window |
| Hallucination | Confidently wrong output, factuality or faithfulness |
| Prefix cache | Reuse of an identical request prefix at a lower rate |
| `/usage` | Session cost and plan usage; `/cost` is an alias |
| `/effort` | Session reasoning depth; `ultrathink` is one turn |
| `/model` | Switches the model and keeps the conversation |
| Subagent | Child agent with its own context and a report back |
| Handoff | Transfer of work to a fresh session with no return path |
| Primary source | The code, transcript, or raw result itself |
| Secondary source | A summary or account of a primary source |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
