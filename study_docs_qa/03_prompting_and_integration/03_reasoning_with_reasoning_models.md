# Reasoning with o1 — Q&A

Fast-reference notes for Colin Jarvis's *Reasoning with o1* (DeepLearning.AI).
**What reasoning models do → prompting → planning → coding → images → meta-prompting.**

---

## Part 1 — Introduction to reasoning model

### Reasoning models

**Question: What is a reasoning model?**
A model that spends inference time on a hidden **chain of thought** before it answers. It is strong at planning, coding, analysis, and other multi-step work. Take the id from the provider's current model list, and use a faster model for the cheap steps.

**Question: What is test-time compute?**
Extra work at **inference**, not training. A reasoning model spends that budget on hidden **reasoning tokens** that try strategies, catch errors, and break the problem down. More thinking time usually raises accuracy on tasks that benefit from a slow pass, and the loop gives extra chances to catch hallucinations.

**Question: What are reasoning tokens?**
Hidden tokens used as a scratchpad: you do not see them, but they count toward the context limit and are billed as output tokens, and exhausting that budget can end the call with no visible answer. Current models can carry earlier-turn reasoning into the next call; older models dropped it after the turn.

**Question: How is a reasoning model trained to reason?**
Large-scale **reinforcement learning** teaches it to produce a chain of thought before answering. That internal chain of thought is longer and higher quality than what you get by writing "think step by step" yourself. Typical behaviors: break the problem into steps, try several strategies, and correct mistakes.

**Question: What is consensus voting?**
A second way to spend inference compute: sample many answers and take the **majority**. When a good check exists, agreeing samples beat a single draw.

**Question: Where does a reasoning model outperform a non-reasoning model?**
On reasoning-heavy work: planning, coding, math, science, and multi-step exams.

### Generator-verifier gap

**Question: What is the generator-verifier gap?**
For some problems, **checking** a candidate is much easier than producing one — puzzles, math, and code. If you have a reliable verifier, extra test-time compute pays off: generate, check, keep the valid result.

**Question: When does extra thinking time not help?**
When verification is no easier than generation, e.g., looking up a fact or recognizing an image. Thinking longer will not recover a missing capital city.

**Question: When should you use a reasoning model instead of a smaller, faster model?**
Use a reasoning model when the task has a generator-verifier gap or needs a test-and-learn loop, such as planning, coding, or domain reasoning. Use a faster model for cheap, low-latency steps, and set `reasoning.effort` to the lowest level that model accepts. The Chat Completions name for that setting is `reasoning_effort`.

---

## Part 2 — Prompting reasoning model

### Four principles

**Question: What are the four prompting principles for a reasoning model?**
(1) **Simple and direct**, (2) **no explicit chain of thought**, (3) **structure**, (4) **show rather than tell**. A reasoning model needs less prompt scaffolding than a one-pass chat model; over-instructing fights its built-in reasoning.

**Question: Why keep reasoning-model prompts simple and direct?**
Straightforward instructions work best. State the task; do not wrap it in a recipe of sub-steps. Extra guidance often makes the reply more verbose without making it more correct.

**Question: Should you ask a reasoning model to think step by step?**
No. An explicit chain of thought ("think step by step", "don't skip any steps", a numbered plan) interferes with the model's own reasoning and can yield bloated output, worse answers, or refusals. A short task statement is usually enough; extra steps are the exception for a few nuanced jobs.

**Question: How should you structure a complex reasoning-model prompt?**
Split roles and data with delimiters such as Markdown, quotes, or tags like `<instructions>` and `<user_query>`. Put standing instructions in a developer message; the older name is system message. Structure improves compliance and makes failures easier to locate.

**Question: What does show rather than tell mean?**
Give **one or two** worked examples instead of a long rule list. **Few-shot** context teaches domain, tone, and citation style more reliably than describing every expected behavior.

---

## Part 3 — Planning with reasoning model

### Orchestrator pattern

**Question: Why is a reasoning model a good planner?**
Given a hard goal, a tool catalog, and constraints, it writes a detailed policy: which tools to call, in what order, and which branches to take. That planning step is where the extra intelligence is worth the cost.

**Question: How do you combine a reasoning model with a cheaper model?**
**Orchestrator pattern:** (1) a reasoning model writes the plan once, (2) a faster model executes that plan with tools in a loop. Using the reasoning model for every tool call is slow and expensive; planning once and executing cheaply balances accuracy and cost.

**Question: What do you put in the planner prompt?**
Role, goal, the executor it will hand off to, each available function (name, arguments, when to use it), and bounds (e.g., notify the user before finishing, ship what you can now, back-order the rest). Ask for the next steps of the plan, not a chatty essay.

**Question: How should the executor be prompted?**
A faster, one-pass model still needs explicit steps: follow the plan, identify the current step, then call the matching tool. Call the Responses API with `tools`, set `parallel_tool_calls=False` when order matters, and pass reasoning items back with tool outputs when the caller is a reasoning model. The older call is Chat Completions.

**Question: Should a reasoning model call the tools itself?**
It can, but that is usually overkill. Reserve the reasoning model for the plan, and let a faster model make the tool calls.

---

## Part 4 — Coding with reasoning model

### Generate, edit, and compare

**Question: How does a reasoning model compare with a non-reasoning model on coding?**
Use a reasoning model when the spec needs structure, validation, and edge cases. A faster model is enough for a one-line snippet.

**Question: How do you prompt a reasoning model to write new code?**
State the behavior, constraints, and export names; ask for **code only** if you need a drop-in file. A capable reasoning model will invent structure and validation instead of a thin scaffold.

**Question: How do you use a reasoning model to edit code?**
Paste the snippet and say what is wrong at a high level (nested loops, missing error handling, unreadability). Ask it to return only the cleaned version. It tends to flatten loops, add guards, and rename for clarity.

**Question: Can a reasoning model judge two implementations?**
Yes. Ask which option is better and why. That **LLM-as-judge** pass is useful after you generate candidates from different models.

---

## Part 5 — Reasoning with images

### Hierarchy of reasoning

**Question: How do you send an image to a reasoning model?**
Send a user message with text plus an `input_image`, whose `image_url` is a normal URL or a base64 data URL. When you need a parseable extract, set `text.format` to a `json_schema`. The older Chat Completions fields are `image_url` and `response_format`.

**Question: Why is a reasoning model stronger at image reasoning?**
Vision plus test-and-learn: it can try a reading, check it against the picture, and drop hallucinated boxes or edges. A one-pass model more often misreads a dense diagram, such as an org chart or an entity-relationship diagram.

**Question: What is a hierarchy of reasoning for images?**
Pay latency and cost once up front: have a reasoning model turn the image into a rich structured index, such as JSON with ids, names, and relationships. Later questions use that text, not the pixels, so they are cheaper and more consistent.

**Question: Why extract structure before asking questions?**
Tuning the extraction prompt against the image is the expensive, error-prone step. Once the index is right, counting reports or tracing a manager is ordinary text reasoning — and you can even run that on a smaller model.

---

## Part 6 — Meta-prompting

### Routine generation

**Question: What is meta-prompting?**
Using a reasoning model to **write and revise prompts** for a cheaper model. You hill-climb an evaluation set instead of guessing whether the next change is wording, retrieval, or a finetune.

**Question: How do you turn a human policy into an LLM routine?**
Give a reasoning model the policy and a closed tool list. Ask for a program-like procedure: numbered actions, conditions, function names, a question when data is missing, and a final resolution call. Use only the supplied functions.

**Question: What should you check after generating a routine?**
A **data-quality** pass: the model must not invent tools. If it did, implement those functions or regenerate before you eval.

### Eval loop

**Question: How do you evaluate a customer-support routine?**
Run each case with a policy-following agent on a faster model (`tools`, `parallel_tool_calls=False`) and a simulated customer that answers from the case. Score the terminal tool name and arguments against the expected call. Accuracy is the fraction of matching rows.

**Question: How does the meta-prompting loop improve the routine?**
(1) Send a reasoning model the original policy, the tool list, the current routine, and the eval failures. (2) Ask it to fix those failures without violating the source policy. (3) Re-run the eval. Repeat, and keep the change only when accuracy rises.

**Question: How do you get a parseable revised policy from a reasoning model?**
Set `text.format` to a `json_schema` that requires the field you will read, such as the revised policy. `json_schema` is preferred over JSON mode. The older Chat Completions parameter is `response_format`.

**Question: What edits tend to raise eval score?**
Few-shot examples of two often-confused tools, named attributes the agent mislabels, tighter step wording, or a format change (Markdown vs. `<step>` / `<if>` XML). Keep every change compliant with the original policy and the allowed tools.

**Question: How do you stay inside the context window across iterations?**
Drop transcripts from older rounds first, keep the instruction block and the newest failures, and start a fresh request each round so stale reasoning does not crowd the window.

---

## Part 7 — Conclusion

### Takeaways

**Question: What is the working method for reasoning models?**
Prompt a reasoning model simply, spend it where thinking pays (plans, hard code, visual indexes, prompt rewrites), and delegate execution to faster models. Measure with evals, and let the reasoning model revise the prompt when those evals fail.

**Question: When is a reasoning model the wrong default?**
High-volume, low-reasoning steps, tight latency budgets, and lookups with no verifier. Those belong on a faster model, with `reasoning.effort` at the lowest level that model accepts.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Reasoning model | A model that thinks with hidden tokens before it answers |
| Non-reasoning model | A faster model that answers without a long hidden reasoning pass |
| Test-time compute | Extra inference work that improves reasoning accuracy |
| Reasoning tokens | Hidden output tokens that count toward context and cost |
| Chain of thought | Stepwise internal reasoning the model does without being asked |
| Consensus voting | Sample many answers and keep the majority |
| Generator-verifier gap | Checking a solution is easier than producing one |
| `reasoning.effort` | How long a reasoning model thinks; the lowest accepted level is for cheap steps |
| Developer message | Standing instructions; the older name is system message |
| Simple and direct | Short, literal task; no extra recipe |
| No explicit chain of thought | Do not add "think step by step"; it can hurt a reasoning model |
| Structure | Delimiters that separate roles and data |
| Show rather than tell | One or two examples instead of a long rule list |
| Orchestrator | A reasoning model plans; a faster model executes with tools |
| Hierarchy of reasoning | Index the image once; answer later from that structure |
| Meta-prompting | A reasoning model rewrites a cheaper model's prompt using eval failures |
| Routine | A policy rewritten as numbered, tool-calling steps |
| LLM-as-judge | Ask a model which of two outputs is better and why |
| `text.format` | Responses API setting for a `json_schema` extract |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
