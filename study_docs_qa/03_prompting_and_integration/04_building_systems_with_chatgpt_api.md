# Building Systems with the ChatGPT API — Q&A

Fast-reference notes for Isa Fulford and Andrew Ng's *Building Systems with the ChatGPT API* (DeepLearning.AI).
**Tokens and the chat format → classification → moderation → chain of thought → chained prompts → output checks → end-to-end pipeline → evaluation.**

---

## Part 1 — Prompt-based systems

### Pipelines

**Question: How does building with prompts differ from supervised learning?**
A **prompt-based** system writes instructions and calls a model that is already trained, so you can change behavior in a short iteration. Supervised learning collects labels, trains, and redeploys.

**Question: What is the pipeline?**
A **pipeline** is your code plus several chat completions that classify input, retrieve facts, generate a reply, and check safety and quality. Each step can use a prior completion or a lookup, then pass a structured result downstream.

---

## Part 2 — Language models, the chat format, and tokens

### How language models work

**Question: How is a language model trained?**
By supervised learning that predicts the **next token** from the tokens so far. At inference it samples that distribution to continue the sequence.

**Question: What is a base LLM vs. an instruction-tuned LLM?**
A **base LLM** continues likely text. An **instruction-tuned LLM** is further trained on instruction–response pairs and **RLHF** (reinforcement learning from human feedback) so it follows tasks. Use the instruction-tuned kind in applications.

### Tokens

**Question: What is a token?**
A **token** is a piece of text the tokenizer treats as one unit. A common word may be one token and a rare word may be several, so the model does not see the characters inside a token. For English, one token is roughly four characters, or about three-quarters of a word.

**Question: Why do tokens matter for cost and limits?**
You are billed per token, and the input plus the output must fit the model's **context window**. The response `usage` object reports `prompt_tokens`, `completion_tokens`, and `total_tokens`. `completion_tokens` includes reasoning tokens, which are absent from `message.content`, and a `tiktoken` count of the plain text misses chat formatting.

**Question: Why do letter-level tasks fail on a whole word?**
The model sees tokens, not characters, so reversing a word can scramble the pieces of a token.

### Chat format

**Question: How do you call the Chat Completions API?**
Set `OPENAI_API_KEY` in the environment and call `client.chat.completions.create` on an `OpenAI()` client, with a `model` id from the current model list and `messages` of `role` plus `content`; read `choices[0].message.content`, and treat a set `refusal` as a non-answer. Chat Completions remains supported; OpenAI recommends the Responses API for new projects. The removed call was `openai.ChatCompletion.create`.

**Question: What do the chat roles do?**
**`developer`** is the standing instruction on o1 models and newer (persona, rules, length), where it replaces the older `system` role. **`user`** is the human turn. **`assistant`** is a prior model turn you send back.

**Question: Which generation parameters matter for these pipelines?**
**`temperature`** defaults to 1 and runs from 0 to 2; lower is more focused, you change it or `top_p` but not both, and you omit it on a reasoning model unless that model's page allows it. **`max_completion_tokens`** caps visible output and reasoning tokens together, so a one-token cap can stop before any label, and `finish_reason` of `length` means the cap was hit. The older name is `max_tokens`, which is deprecated and is not compatible with o-series models.

---

## Part 3 — Evaluate inputs: classification

### Routing

**Question: Why classify the user input first?**
Different intents need different later steps. A first completion returns a label so only that path's prompts, lookups, or people run.

**Question: How do you classify with a chat completion?**
Put the allowed labels in the `developer` message and in a named `json_schema` enum with `strict` true, and wrap the query in a **delimiter** so it is data. Load `message.content` only when `refusal` is empty.

---

## Part 4 — Evaluate inputs: moderation

### Moderation and prompt injection

**Question: What does the Moderation API do?**
`client.moderations.create(input=text)` classifies text against the content policy; `model` defaults to `omni-moderation-latest`. For one string, read `results[0].flagged`, the boolean `categories`, and the `category_scores` from 0 to 1. The removed call was `openai.Moderation.create`.

**Question: When would you ignore the default `flagged` bit?**
Start with `flagged`, then apply your own bar on `category_scores` when the app must be stricter or looser than that flag. Scores are signals for your policy.

**Question: What is prompt injection?**
**Prompt injection** is user text that tries to override the instructions. The model may then follow a task it was not built for.

**Question: How do you reduce prompt injection?**
(1) Strip your delimiter out of the user string. (2) Wrap the user text in that delimiter. (3) Repeat the standing rule beside the wrapped input. (4) Run a separate check, before the main call, whose schema says only whether the input is an injection.

---

## Part 5 — Chain of thought

### Step-by-step reasoning

**Question: What is chain of thought reasoning?**
**Chain of thought** asks the model to work through numbered steps before the user-facing answer. Those steps surface a bad assumption, such as a comparison you did not ask for or an item you do not offer.

**Question: How do you structure a chain-of-thought prompt?**
List the steps, require a fixed layout, and separate each step with a delimiter you can split on. Ground later steps in facts you placed in the prompt. The same steps can be fields in a `json_schema` so the final field is the one you show.

**Question: What is an inner monologue?**
The **inner monologue** is the reasoning the user should not see. If you asked for delimiter-separated steps in the visible text, show `content.split(delimiter)[-1]`, and a generic apology when that split fails. Reasoning tokens are already absent from `content`.

---

## Part 6 — Chaining prompts

### Multi-step pipelines

**Question: What is chaining prompts?**
**Chaining** is several chat completions with code between them. One call extracts structure, your code runs the lookup or other tool, and the next call answers from that retrieved context. State lives in your program.

**Question: Why chain instead of one long prompt?**
Each call stays on one job, you send only the context that step needs, and you can branch, search, or query your data between steps. A short extract plus a lookup sends fewer tokens than pasting an entire collection into every call. One chain-of-thought prompt cannot run that lookup.

**Question: How do you use the model as a reasoning engine over your own data?**
Ask the first completion for a structured list of keys that appear in the query, look those keys up in your data, and pass only the returned records into the next `user` message as delimited data. Require a schema on both calls, and treat a parse failure or a `refusal` as empty so you do not invent records.

---

## Part 7 — Check outputs

### Safety and quality gates

**Question: How do you check an output for harm?**
Send the reply to the Moderation API before you show it. If `flagged` is true, withhold the completion and return a refusal or a handoff. A reply that discusses harmful content can still be flagged, including a refusal that restates it.

**Question: How do you check that an answer is sufficient and factual?**
A second completion sees the question, the retrieved records, and the draft, and its schema is a yes-or-no enum: yes only when the draft answers the question from those records. Treat no, a `refusal`, or `finish_reason` of `length` as a failed check.

---

## Part 8 — End-to-end pipeline

### Combining the stages

**Question: What is the end-to-end processing order?**
(1) Moderate the user input. (2) Extract the relevant keys. (3) Look them up in your data. (4) Generate a reply grounded in those records. (5) Moderate the reply. (6) Check that the reply answers the question from those records. (7) Return it, or hand off.

**Question: What should happen when a check fails?**
A flagged input stops the pipeline. A flagged output is withheld. A failed quality check apologizes and hands off to a person, rather than silently returning a weaker completion.

**Question: How do you keep a multi-turn assistant consistent?**
The API is stateless. Append each user turn and each approved assistant reply to the context list, and resend that list with the `developer` message.

---

## Part 9 — Evaluation when one answer is right

### Structured scores

**Question: How do you evaluate an application over time?**
(1) Tune on a handful of examples. (2) Add tricky failures as you find them. (3) Define a metric on those examples. (4) If accuracy matters, collect a randomly sampled **development set**. (5) Keep a hold-out **test set** you do not tune on.

**Question: When is there a single right answer?**
When the output is structured and comparable: a category, a list of ids, or a label. Score exact match, or set equality, against an **ideal answer**.

**Question: How do you score a structured extraction against an ideal?**
Parse both sides to sets. Empty matches empty, equal sets match, and a subset or a superset is not an exact match. Average per example, then report the fraction correct.

**Question: What belongs in the extraction instructions?**
The schema lists the allowed keys only. Map mentioned items onto that list, and return an empty list when nothing matches. Leave out attributes the source does not state.

**Question: What is regression testing for prompts?**
**Regression testing** reruns the earlier examples after a change that fixed a hard case. A tweak that helps one input must still pass the ones that already worked.

---

## Part 10 — Evaluation when many answers are right

### Open-ended scores

**Question: How do you evaluate open-ended answers?**
Prose has many acceptable wordings, so string equality is the wrong score. Use a **rubric**, a comparison to an expert answer, or a similarity metric such as **BLEU** (Bilingual Evaluation Understudy), which scores n-gram overlap.

**Question: What is rubric evaluation?**
An evaluator completion sees the question, the context you gave the model, and the submission. It scores whether the submission stays inside that context, adds no extra facts, avoids disagreement with the context, and answers the questions the user asked. Ignore style.

**Question: How do you compare a submission to an expert answer?**
Ask an evaluator for one letter. **(A)** is a consistent subset of the expert, **(B)** a consistent superset, **(C)** the same details, **(D)** a factual disagreement, and **(E)** differences that do not matter factually.

---

## Part 11 — Conclusion

### Takeaways

**Question: What is the working method for these systems?**
Split the job into evaluate-input, process, and check-output stages. Keep facts and control flow in code, moderate both directions, hand off when a gate fails, and iterate against a growing eval set.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Prompt-based system | Pipeline of chat completions and code, changed by editing prompts |
| Base LLM | Next-token model that continues text |
| Instruction-tuned LLM | Task-following model after instruction tuning and RLHF |
| Token | Tokenizer unit; English is roughly four characters per token |
| Context window | Maximum input plus output tokens for a model |
| Usage | `prompt_tokens`, `completion_tokens`, and `total_tokens` on the response |
| tiktoken | Local estimate of plain text; misses chat formatting |
| Chat Completions | `client.chat.completions.create` with a `messages` list |
| Developer message | Standing instructions; replaces `system` on o1 and newer |
| Temperature | Sampling randomness, default 1; omit where the model rejects it |
| max_completion_tokens | Cap on visible output plus reasoning tokens |
| Structured output | `json_schema` format a completed answer must match |
| Classification | First label so later steps can route |
| Delimiter | Marker that treats user text as data |
| Moderation API | Policy check; read `flagged`, `categories`, and `category_scores` |
| Prompt injection | User text that tries to override the instructions |
| Chain of thought | Numbered steps before the user-facing answer |
| Inner monologue | Hidden steps; show only the final visible span |
| Chaining | Several completions with a lookup or other code between them |
| Output check | Moderate the reply, then grade grounding and sufficiency |
| Escalation | Hand off to a person when a safety or quality gate fails |
| Development set | Examples you tune prompts on |
| Test set | Hold-out examples you do not tune on |
| Exact-match eval | Structured output scored by equality with an ideal |
| Rubric eval | A completion grades open-ended text against listed checks |
| Expert comparison | A–E factual relation to a human-written answer |
| BLEU | n-gram overlap between two texts |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
