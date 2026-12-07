# AI Code Review — Q&A

Fast-reference notes for Nnenna Ndukwe's *AI Code Review* (DeepLearning.AI).
**What a review must catch → review before the pull request → triage and reusable standards → diff-only vs context → context engine → specialized ensemble.**

---

## Part 1 — What a review must catch

### Review when a model wrote the change

**Question: What is a code review checking for?**
A **code review** checks that the change does what the task asked, follows how this repository already does that kind of work, and does not add a security defect. Style is outside that job.

**Question: How does an AI review differ from a human review?**
A human reviewer already knows the callers, the conventions, and the requirement, and that attention does not cover the volume of model-written changes. An AI reviewer can run on every change, and it knows none of that until the prompt contains it.

**Question: What decides whether an AI review is any good?**
The context in the prompt matters more than which model you call. A change can read cleanly and still miss a requirement or hide a security bug that only the surrounding code makes visible.

---

## Part 2 — Review before the pull request

### Timing, independence, and context

**Question: When should the AI review run?**
Run it on the branch before you open the pull request, and fix the real findings first. The human review then starts from a smaller diff and can stay on design and intent.

**Question: Who should review code a model just wrote?**
Use a different model from the one that wrote the change, in a fresh review call. The writing session is tuned to finish the task and will tend to defend the code it just produced.

**Question: What belongs in the review besides the diff?**
Pass the task and its acceptance criteria, the repository rules and engineering standards, and the related code the edit did not touch. The diff has the new lines. The requirement and the house pattern live elsewhere.

---

## Part 3 — Triage and reusable standards

### Risk, rules, and follow-up

**Question: How do you triage findings?**
Label each finding **high**, **medium**, or **low**, and read high first. Fix or explicitly accept the high findings before the pull request opens, and leave low-severity style for a later pass so it cannot hide a security issue or a missed requirement.

**Question: How does one review improve the next?**
Write each accepted finding as a **reusable standard**: a short rule, in the repository's own terms, that the next review loads with the task. That rule is the memory of the decision. A comment that stays on one pull request teaches the next review nothing.

**Question: What do you do with a finding you do not yet trust?**
Ask a follow-up that requires the file, the pattern, or the requirement behind it. On the Responses API, pass `previous_response_id` from the first review so the next turn keeps that context. The older call is `chat.completions.create`, and that call makes you resend the thread yourself.

---

## Part 4 — Why context matters

### The same reviewer, with and without the repository

**Question: What can a diff-only review decide?**
A **diff-only review** receives the title and the changed lines, and it judges only those lines. It can catch a defect that is visible in the edit. The caller, the house pattern, and a requirement that is not repeated in the diff are outside its view.

**Question: What does a context-aware review add?**
A **context-aware review** is the same model and the same finding format, plus two blocks: the task requirements, and retrieved examples of how similar code is already written. The instruction is to read the task, study those examples, and flag a missing requirement or a break with the pattern.

**Question: Which misses does that extra context surface?**
It surfaces a query built with string formatting where the repository already binds parameters, a secret written in source where the repository reads the environment, a weak random source where the repository uses a cryptographic one, an auth check the neighboring handlers already require, and a security requirement the task named that the diff never implemented.

**Question: How do you tell that the extra context helped?**
Score both reviews of the same changes against issues you already know are real. A **true positive** is a known issue the review stated, a **false positive** is a finding that matches none, and a **false negative** is a known issue it missed. Retrieved chunks beat pasting the whole tree: more of the known issues show up, and the prompt is smaller.

**Question: How do you match a finding to a known issue when the words differ?**
Match on shared keywords, and on one sentence containing the other, before you embed anything. When the words still diverge, embed both with the same embedding model and accept the pair on high cosine similarity. Count each known issue once.

---

## Part 5 — The context engine

### Chunk, embed, and retrieve

**Question: What does a context engine return for a review?**
A **context engine** returns the few pieces of code that bear on this change, so the prompt stays smaller than the whole tree. Pass the task text beside the diff as its own block.

**Question: How do you chunk Python for that index?**
Parse each file with `ast.parse` and keep every function, async function, and class, and each method inside a class, with its source, name, path, and line span. Mark a function whose name starts with `test_` as a test. A file that raises `SyntaxError` contributes nothing, and a function nested inside another function stays inside its parent chunk.

**Question: How do you embed the chunks?**
Embed a string that starts with the chunk type and name, then the source, through `embeddings.create`. Take the embedding model id from the provider's current model list, and use that same id for the query. One request accepts at most 2048 inputs, and each input must fit the model limit, 8192 tokens on the current OpenAI embedding models.

**Question: How do you store and query the vectors?**
Create the index with `chromadb.EphemeralClient()`, or `chromadb.PersistentClient(path=...)` when it should outlive the process. The older in-memory constructor is `chromadb.Client` with persistence off. `add` stores `ids`, your `embeddings`, the `documents`, and `metadatas` as given, and an id that already exists is ignored, so rebuild the collection or call `update` when the code changes.

**Question: How do you turn a diff into review context?**
Embed the title plus the diff, then `collection.query` with `query_embeddings` and a small `n_results`. `query_texts` uses the collection's own embedding function, which matches this index only when that function is the same model. A `where` filter can keep one chunk type, such as functions, and those hits go into the prompt as labeled existing patterns.

**Question: How do you ask for the review?**
Put standing review rules in `instructions` and this change in `input`, and read `output_text`. Set `temperature` to 0 when that model accepts it, so two reviews of the same diff stay comparable. The older call is `chat.completions.create`, which reads `choices[0].message.content`.

```python
from openai import OpenAI

client = OpenAI()
response = client.responses.create(
    model=model_id,  # id from the provider's current model list
    instructions="Report each problem as ISSUE and SEVERITY: high, medium, or low.",
    input=prompt,  # title, task, diff, retrieved patterns
)
print(response.output_text)
```

---

## Part 6 — Specialized reviewers

### Security, patterns, and the ensemble

**Question: Why use more than one reviewer prompt?**
A single prompt mixes security, consistency, and style, and the window fills with competing jobs. A **specialist** has one job and the same diff, task, and retrieved patterns. A security specialist and a pattern specialist, combined, catch more of the known issues than one general reviewer on the same changes.

**Question: What does the security specialist report?**
Only security defects, plus a security requirement the task named and a break with a security pattern in the retrieved code. The checklist is injection, cross-site scripting, missing authentication, hardcoded secrets, weak cryptography, path traversal, unsafe deserialization, permissive cross-origin settings, a secret compared with `==` instead of a constant-time compare, open redirects, sensitive details in logs or error text, and a client-controlled privilege field.

**Question: What does the pattern specialist report?**
Only a break with an established repository pattern or with the task: auth on that kind of handler, parameterized queries, error handling, validation, configuration from the environment, a lock or transaction on the critical update, a rate limit on the sensitive endpoint, and the logging shape the repository already uses. A personal preference is outside its job.

**Question: How does an ensemble combine the specialists?**
An **ensemble** runs both specialists, keeps a finding both describe, then keeps at most one extra high or medium finding from each specialist. It drops low severity and drops a later finding whose words overlap one already kept. Taking every one-sided finding raises recall and fills the review with guesses.

**Question: How do you parse the findings?**
Ask for `ISSUE:` and `SEVERITY:` on their own lines, with severity limited to high, medium, or low, and strip markdown before you split the lines. The current way to force that shape is a JSON schema on `text.format`. The older parameter is `response_format`.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Code review | Check the change against the task, the house patterns, and security |
| Diff-only review | Judge only the title and the changed lines |
| Context-aware review | The same review plus the task and retrieved patterns |
| Task context | Requirements and acceptance criteria for this change |
| Reusable standard | An accepted finding, written as a rule the next review loads |
| Context engine | Retrieval of the code chunks that bear on a change |
| Chunk | One function, method, class, or test, with path and line span |
| Embedding | A vector of a chunk, used to find neighbors of the diff |
| Specialist | A review prompt scoped to one job, such as security or patterns |
| Ensemble | Agreement across specialists, plus one extra high or medium finding from each |
| Severity | High, medium, or low, read in that order |
| True positive | A known issue the review stated |
| False positive | A finding that matches no known issue |
| False negative | A known issue the review missed |
| Precision | Share of findings that match a known issue |
| Recall | Share of known issues the review stated |
| F1 | Balance of precision and recall |

---

## Formulas

- **Precision:** `TP / (TP + FP)`
- **Recall:** `TP / (TP + FN)`
- **F1:** `2 * precision * recall / (precision + recall)`
- **Cosine similarity:** `dot(a, b) / (|a| * |b|)`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
