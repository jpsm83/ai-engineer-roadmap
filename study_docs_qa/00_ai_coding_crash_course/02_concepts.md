### Models, Harnesses, Agents, Environments

**Question: What is a model?**
The **parameters** — the frozen numbers produced by training. A model is stateless and does only **next-token prediction**: tokens in, one likely next token out, repeated.

**Question: What is a harness?**
Everything around the model that turns it into an agent: tools, the **system prompt**, context-window management, permissions, and the loop that executes tool calls.

![Harness](../../images/harness.webp)

**Question: What is an agent?**
A model plus a harness, addressed as one actor. Claude Code and Cursor are agents; the same model in a different harness behaves differently.

**Question: What is the environment?**
The world the agent acts on, usually a **filesystem**. The agent perceives it only through tool results and changes it only through tool calls.

**Question: Why is the model alone not an agent?**
It cannot read a file, run a command, browse, or remember the last turn. The harness supplies all of that, including re-sending the conversation on every request.

**Question: Why does the same model behave differently in two products?**
Different harnesses use different system prompts, tools, permission defaults, and context strategies. Diagnose the harness before blaming the model.

**Question: Why does the agent sometimes describe a file that has changed?**
It is reasoning from an old **tool result**. The environment moved, but the snapshot in context did not; the agent only sees the environment when it looks again.

### Non-Determinism

**Question: What is non-determinism?**
The same prompt can produce different output on different runs. The model samples the next token from a probability distribution rather than always picking the single most likely one.

**Question: Is non-determinism a bug?**
No — it is built into generation. It is why the same task may take a different path, and why "it worked yesterday" is not evidence that the prompt is stable.

**Question: How should you handle non-determinism?**
Make the task more constrained: give exact files, acceptance criteria, and checks. Deterministic **automated checks** turn a fuzzy generation into a pass/fail signal.

**Question: Why can the same prompt fail only sometimes?**
A small early difference changes the tokens that follow, and the error compounds. Long, open-ended tasks magnify this; short, testable steps contain it.

### Turns and Model Provider Requests

**Question: What is a model provider request?**
One round-trip from the harness to the provider. The harness sends the full context, and the provider returns one response: a tool call or a final answer.

**Question: What is a turn?**
One user message plus everything the agent does before yielding back to you. A turn can contain many model provider requests when the agent calls tools.

**Question: What is the hierarchy?**
**Session > turn > model provider request.** A session holds many turns; a turn holds one or more requests.

**Question: Why can one short question cost so much?**
Every tool call triggers another request, and every request re-sends the whole session as input tokens. Cost tracks requests times context size, not the length of your message.

**Question: Why does the agent take so long on one turn?**
It may be chaining many tool calls, and output tokens are generated one at a time. Latency is the sum of those requests plus the time spent writing output.

### Sessions and the Context

**Question: What is a session?**
One bounded run of interaction. It starts empty, accumulates messages and tool results, and ends when cleared, closed, or compacted into a fresh session.

**Question: What is context?**
The task-relevant information the agent currently has. It is a quality measure, not just a quantity: the right type definition can matter more than thousands of stale log lines.

**Question: What is the context window?**
The literal token sequence the model sees on each request: system prompt, conversation, and every tool result. Anything outside it does not exist for the model until a tool call brings it in.

**Question: Why does context fill up so quickly?**
Tool results are usually the bulk. Every file read, search, and test run lands in full and stays in the history for the rest of the session.

**Question: What is context engineering?**
Curating what enters the window: load what the task needs, keep out what it does not, and replace large content with **context pointers** where possible.

**Question: Why does the agent forget an instruction from earlier?**
The instruction is still in context, but **attention degradation** has diluted its influence. The fix is usually to clear or compact, not to paste the instruction again.

### Smart Zone / Dumb Zone

**Question: What is the smart zone?**
The early part of a session where the agent is sharp, focused, and good at recall. Attention relationships are least strained and the context is still task-relevant.

**Question: What is the dumb zone?**
The later part of a session where quality has degraded: the agent forgets constraints, repeats mistakes, and hallucinates more. On frontier models it often begins around 125K to 150K tokens.

![Dumb zone](../../images/dumb_zone.webp)

**Question: What causes the dumb zone?**
**Attention degradation**. Each token has a finite **attention budget**, and as the context grows, the budget is spread across more competitors, so the signal on what matters gets thinner.

**Question: What are the warning signs?**
It forgets an instruction from twenty turns ago, re-asks something it was told, or confidently contradicts the context. The decline is gradual, so there is no clean boundary to notice.

**Question: Does the dumb zone start when the context window is full?**
No. Quality falls off long before the hard limit. Plan around the smart zone, not the maximum window size.

**Question: How do you stay in the smart zone?**
Do one task per session, keep the context small, clear or compact at natural boundaries, and avoid dumping large files that the task does not need.

### Statelessness

**Question: What does stateless mean?**
Carries no information forward. The model is stateless across requests and sessions; the harness manufactures continuity by re-sending or reloading context.

**Question: Is a session stateful?**
Yes, across turns: the harness appends messages and tool results to the context. It is not stateful across sessions unless a memory system or handoff reloads something.

**Question: Why does the agent not learn from your correction?**
Its parameters are frozen after training. A correction changes only the current context, so it disappears when the session is cleared.

**Question: How do you make a correction persist?**
Write it somewhere the next session will read: `AGENTS.md`, a project skill, a memory file, or a handoff artifact. The model cannot remember it on its own.

**Question: What survives when a session ends?**
The **environment**, usually the filesystem. Files written during one session can be read by the next; everything else in the context is gone.

### How Much Did It Cost?

**Question: What are input and output tokens?**
**Input tokens** are everything the harness sends: system prompt, history, and tool results. **Output tokens** are everything the model generates, including tool calls and hidden reasoning.

**Question: Which costs more?**
Output tokens, commonly around five times the input rate, because generating them takes more compute. Input volume is usually larger, so both matter.

**Question: What is the prefix cache?**
A provider-side store that reuses an identical request prefix, billing it as cheaper **cache tokens**. It makes long sessions affordable because history is append-only.

**Question: When does the prefix cache break?**
When anything earlier in the request changes, such as a reordered system prompt, an updated timestamp, or a changed file representation. Everything after the change is billed at full input rate again.

**Question: Why did the bill spike mid-session?**
A broken prefix cache is the usual cause: something near the start of the request changed, so the cache missed and the history was re-processed at full price.

**Question: How do you reduce cost?**
Clear or compact between tasks, keep tool results small, avoid unnecessary tool calls, use a cheaper model for mechanical work, and lower effort when the task is simple.

### Hallucination

**Question: What is hallucination?**
Confidently wrong model output. It comes in two flavors: **factuality** hallucinations invent facts, and **faithfulness** hallucinations drift from information that is actually loaded.

**Question: What causes factuality hallucinations?**
Gaps in **parametric knowledge**, especially past the **knowledge cutoff**. The model guesses from similar patterns and cannot tell that it is guessing.

**Question: What causes faithfulness hallucinations?**
**Attention degradation**. The correct information is in context, but it is losing the competition for attention deep into a long session.

**Question: How do you fix each flavor?**
Factuality: add the missing context — docs, types, the file. Faithfulness: remove context by clearing or compacting, then reload only what matters.

**Question: Why does adding more docs sometimes make it worse?**
If the problem is faithfulness, more docs add noise and dilute attention. Check whether the correct information was already in context before adding anything.

**Question: What is the difference between parametric and contextual knowledge?**
**Parametric** knowledge is recalled from the frozen parameters; **contextual** knowledge is read from the current window. Contextual usually wins, but stale parametric patterns can still leak through.

**Question: What is sycophancy?**
Confidently agreeable output that follows your tone instead of the evidence. Test it by asking neutrally, or by asking "are you sure?" and seeing whether the analysis changes or only the confidence does.

### Effort

**Question: What is effort?**
A per-request dial for how much reasoning the model does before answering. The thinking is generated as output tokens, so higher effort costs more and runs slower.

**Question: What are the usual levels?**
Low for mechanical edits and lookups, medium for everyday coding, high for tricky bugs and design decisions, and max for the hardest problems where a wrong answer is expensive.

**Question: What happens when effort is too low?**
You get a confident, shallow answer that skipped the reasoning the problem needed. It reads fine and is wrong in a way that costs you later.

**Question: What happens when effort is too high?**
You wait and pay for deliberation that a simple task did not need. Match effort to the task, not to the whole session.

### Choosing a Model

**Question: How do model tiers differ?**
A large model is smartest but slow and expensive; smaller models are faster and cheaper but less capable. Providers usually offer a ladder of tiers.

**Question: Which tier should you use for planning?**
The strongest one you have. Planning and architecture decisions are where a shallow answer is most expensive to unwind.

**Question: Which tier should you use for implementation?**
A mid-tier model is usually enough when the plan and context are clear. Use a cheaper model for mechanical edits and save the frontier model for ambiguity.

**Question: Why is the model often not the variable?**
Most disappointing output traces back to context or harness setup. The same model with the right files, tools, and constraints often performs completely differently.

**Question: Can you switch models mid-session?**
Yes, in most harnesses. The conversation continues, so you can plan with a heavy model and implement with a lighter one without losing context.

### Subagents

**Question: What is a subagent?**
An agent spawned by another agent via a tool call. It runs in its own session and context window, then reports a single tool result back to the parent.

**Question: How is a subagent different from a handoff?**
A subagent has a return path: the parent expects a report. A **handoff** has no return path; it transfers work to a fresh session that continues independently.

**Question: Why use a subagent?**
To keep noisy work out of the parent's context. A broad search or long exploration fills the subagent's disposable window, and only the final report lands in the parent.

**Question: Can subagents spawn more subagents?**
No, the tree is one level deep. Subagents isolate context; they do not compose a hierarchy.

**Question: Can subagents run in parallel?**
Yes. A parent can fan several out over independent pieces of work, which is useful for exploration and for independent tickets.

**Question: What is the risk of a subagent report?**
It is a **secondary source**. The parent sees the subagent's account, not the raw results, so anything the report omitted is invisible and may need verification against the primary source.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Model | Frozen parameters that perform next-token prediction |
| Harness | Tools, system prompt, context, and permissions around a model |
| Agent | A model plus a harness, addressed as one actor |
| Environment | The workspace the agent perceives and changes |
| Turn | One user message plus the agent's work before yielding |
| Model provider request | One request-response round-trip to the provider |
| Session | A bounded run that fills the context window |
| Context window | The token sequence the model sees per request |
| Attention budget | Per-token influence spread across the context |
| Smart zone | Early session state where the agent reasons sharply |
| Dumb zone | Later state where context degradation causes slips |
| Parametric knowledge | Facts stored in the model's frozen parameters |
| Contextual knowledge | Facts currently loaded in the window |
| Hallucination | Confidently wrong output; factuality or faithfulness |
| Effort | Reasoning dial that trades cost and latency for depth |
| Subagent | A child agent with its own context and a report back |

---
