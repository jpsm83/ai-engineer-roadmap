# ChatGPT Prompt Engineering for Developers — Q&A

Fast-reference notes for Isa Fulford and Andrew Ng's *ChatGPT Prompt Engineering for Developers* (DeepLearning.AI).
**Instruction-tuned models → clear instructions → time to think → iterative development → summarizing → inferring → transforming → expanding → chat.**

---

## Part 1 — Instruction-tuned models

### Prompt engineering

**Question: What is prompt engineering?**
Writing instructions that steer a large language model toward a useful output. Developers use it to summarize, classify, rewrite, generate, or chat by calling a model, without training a new one.

**Question: What is a base LLM?**
A **base LLM** is trained only to predict the next token. It continues text in a likely way, so a question may be completed with more questions instead of an answer.

**Question: What is an instruction-tuned LLM?**
An **instruction-tuned LLM** is a base model further trained on instruction–response pairs, then refined with **RLHF** (reinforcement learning from human feedback) so it follows the task. Use this kind of model for applications.

**Question: What two principles make prompts work?**
(1) Write **clear, specific instructions**. (2) Give the model **time to think**: ordered steps, or its own solution before a judgment.

---

## Part 2 — Guidelines

### Clear and specific instructions

**Question: Does a prompt have to be short to be clear?**
Clear instructions can be long. Context, constraints, and examples usually improve the result.

**Question: What is a delimiter?**
A **delimiter** is a marker that separates your instructions from the text to process, such as triple backticks, quotes, or XML tags. Tell the model that only the delimited span is data.

**Question: What is prompt injection, and how do delimiters help?**
**Prompt injection** is user text that tries to override the task. Wrap that text in delimiters and tell the model to treat the span as data, which makes a hijack harder to follow.

**Question: How do you get output a program can parse?**
On a chat completion, set `response_format` to type `json_schema` with a `name`, the fields your code expects, and `strict` true. That is **structured output**: a completed answer must match the schema. The older JSON mode (`json_object`) only guarantees valid JSON, and the prompt must tell the model to produce JSON.

**Question: How do you handle input that may not fit the task?**
State the success path and a fixed fallback. If the text contains the material you asked for, rewrite it in the requested shape; otherwise return one agreed phrase so the model does not invent the missing material.

**Question: What is few-shot prompting?**
**Few-shot prompting** places one or more input/output examples before the real request so the model copies the shown format, tone, or decision rule. **Zero-shot** means instructions only, with no examples.

### Time to think

**Question: How do you give the model time to think?**
Ask it to finish ordered steps before the final answer, and name the output sections so each step lands in a fixed place.

**Question: Why should the model solve a problem before judging another answer?**
A direct request to say whether an answer is correct often agrees with a plausible wrong solution. Have the model produce its own solution first, then compare.

### Hallucinations

**Question: What is a hallucination?**
A **hallucination** is a fluent statement that is not true. The model will fill gaps about obscure or mixed-up entities.

**Question: How do you reduce hallucinations?**
Ground the answer in text you provide: extract relevant quotes first, then answer from those quotes. Put the source in the prompt when the fact must be current or exact.

---

## Part 3 — Iterative prompt development

### Process

**Question: How do you develop a prompt?**
Use the same loop as a model experiment: write a prompt, run it, read the failures, then change one thing. There is no perfect prompt, only a **process** that converges.

**Question: What should you change when the output is wrong?**
Change one lever and retest: the task wording, missing context, a length or format limit, the audience, explicit steps, or an example. If a field must appear, name it; the model will not reliably infer a field you left implicit.

**Question: When do you test on many examples?**
After the prompt works on a few cases. A batch shows whether a tweak that helps one input breaks the others.

---

## Part 4 — Summarizing

### Length, focus, and extract

**Question: What is summarizing with an LLM?**
**Summarizing** compresses a longer text while keeping the meaning you asked for. It is how you scan many documents without reading each one.

**Question: How do you keep a summary short?**
Put a unit cap in the prompt, such as a word or sentence budget, then check the result and adjust the cap. A request to keep it short, with no unit, is often overrun.

**Question: How do you summarize for one purpose?**
Name the reader and the aspect to keep, such as shipping, price, risk, or plot. A summary that treats every theme equally still forces the reader to hunt.

**Question: When should you extract instead of summarize?**
**Extract** when you need selected facts. A summary retells the whole text, so off-topic points leak into the result.

**Question: How do you summarize many documents?**
Run the same prompt once per input and collect the outputs. One call per document keeps each summary inside its own context.

---

## Part 5 — Inferring

### Labels and fields

**Question: What is inferring?**
**Inferring** reads a text and returns labels or hidden attributes, such as sentiment, emotions, topics, or entities. You describe the task in the prompt instead of training a classifier.

**Question: How do you classify sentiment or an emotion?**
Ask for a label from a closed set, and put that set in a schema enum when code will read it. A yes-or-no for one feeling, or a short list with a count cap, stays consistent; an open paragraph does not.

**Question: How do you pull several fields in one call?**
List every field in the schema, including the value to use when something is missing. One completion can replace several separate classifiers.

**Question: How do you find topics in a text?**
Ask for a fixed number of short topic phrases, or score a list you supply and return one label per item. A watched label can trigger the next step in your program.

---

## Part 6 — Transforming

### Language, tone, and format

**Question: What is transforming?**
**Transforming** takes text in one form and returns it in another: language, register, file format, or corrected prose. Name both the input form and the output form.

**Question: What translation can you ask for?**
Identify a language, translate into one or several targets, or request a formal or informal variant. Name the source and the target; quality still varies by language.

**Question: How do you change tone?**
Name the current tone and the target tone. A request to make the text nicer does not specify the register.

**Question: How do you convert formats?**
Describe both sides and the keys, headers, or titles the result must contain. A schema is the reliable way to get a machine-readable form.

**Question: How do you proofread with an LLM?**
Tell the model to proofread and correct, and what to return when the text is already fine. The same call can also restyle tone or markup if you name that output.

---

## Part 7 — Expanding

### Generation and temperature

**Question: What is expanding?**
**Expanding** grows a short input into a longer piece. It is the inverse of summarizing.

**Question: How do you generate a useful long reply?**
Give the facts to use, the action, the tone, and any required close, and tell the model to reuse specific details from the source. Disclose when a message is generated, and send it only where the recipient expects it.

**Question: What is temperature?**
**`temperature`** sets sampling randomness on a chat completion, from 0 to 2, default 1: lower is more focused, higher is more random, and you change it or `top_p`, not both. A low value does not make runs identical. Omit `temperature` on a reasoning model unless that model's page says the request accepts it; some accept it only when reasoning effort is `none`.

---

## Part 8 — Chatbot

### Chat format

**Question: How do you call the Chat Completions API?**
Set `OPENAI_API_KEY` in the environment, construct `OpenAI()`, and call `client.chat.completions.create` with a `model` id from the current model list and a `messages` list; read `response.choices[0].message.content`. Chat Completions remains supported; OpenAI recommends the Responses API for new projects. The removed call was `openai.ChatCompletion.create`.

**Question: What does each role do?**
**`developer`** holds standing instructions on o1 models and newer, where it replaces the older `system` role. **`user`** is the human turn. **`assistant`** is a previous model turn you send back.

**Question: Does the model remember the conversation?**
Each API call is stateless. Resend the **context**: the instruction message plus earlier user and assistant turns. A turn you omit is gone.

**Question: How do you specialize a chatbot?**
Put the job, style, steps, and constraints in the `developer` message. The model then follows that standing brief on every turn you include it.

**Question: How do you keep a multi-turn bot consistent?**
Append each new user line and the assistant reply, and send the full list on the next call. The instruction message stays at the front of that list.

**Question: How do you get a structured result from a chat?**
Send another completion whose schema lists the fields to store or execute. Check `message.refusal` before you parse; a refusal need not match the schema.

---

## Part 9 — Conclusion

### Takeaways

**Question: What is the working method?**
Clear instructions, time to think, then iterate until the prompt is good enough. Prompt engineering is that loop.

**Question: What can you build with these techniques?**
Summaries, inferences, transformations, expansions, and chatbots, by calling an instruction-tuned model instead of training one. Use generation where a person expects it and can tell it came from a model.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Prompt engineering | Steering a model with instructions instead of training a new one |
| Base LLM | Next-token model that continues text |
| Instruction-tuned LLM | Base model trained to follow instructions, then RLHF |
| RLHF | Preference training toward helpful, honest, harmless replies |
| Delimiter | Marker that separates instructions from data |
| Prompt injection | User text that tries to override the task |
| Structured output | `json_schema` format a completed answer must match |
| JSON mode | Older `json_object` format; valid JSON, not a guaranteed schema |
| Few-shot prompting | Examples in the prompt that show the desired behavior |
| Zero-shot | Instructions only, with no examples |
| Time to think | Ordered steps, or a private solution, before the final answer |
| Hallucination | Fluent statement that is not true |
| Iterative development | Write, run, diagnose, change one thing, repeat |
| Summarizing | Compress a text while keeping the requested meaning |
| Extract | Pull only the requested facts |
| Inferring | Labels or fields from text, described in the prompt |
| Transforming | Change language, tone, format, or correctness |
| Expanding | Grow a short input into a longer text |
| Temperature | Sampling randomness, 0 to 2, default 1; omit where the model rejects it |
| Developer message | Standing instructions; replaces `system` on o1 and newer |
| User / assistant | Human turn and prior model turn |
| Context | History you must resend; each call is stateless |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
