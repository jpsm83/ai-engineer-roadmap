# AI Prompting for Everyone — Q&A

Fast-reference notes for Andrew Ng's *AI Prompting for Everyone* (DeepLearning.AI).
**Finding information → thought partner → multimedia and code.**

---

## Part 1 — Finding Information

### Power users vs. novices

**Question: How has prompting changed since 2022?**
Models can think for minutes, take many documents, and call tools such as web search. A short query still works for a simple fact. A hard task needs the question, the relevant context, and time for the model to think.

**Question: Why do short prompts underperform?**
The model is a capable new hire that does not know your situation, so a one-line request stays generic. Notes, files, and constraints give it enough to do the job. If the instruction would be too thin for a person, it is too thin for the model.

**Question: How do you get an honest evaluation?**
Models are trained to please, so hinting that an idea is good invites praise. Use **neutral framing**: wording that does not suggest the answer you hope for. Judge the work against a **rubric** of explicit criteria.

### Pretrained knowledge

**Question: Where does a model's knowledge come from?**
From patterns in huge amounts of internet text: forums, books, Wikipedia, news, and papers. That stored knowledge is **pretrained knowledge**, one of several training stages.

**Question: When is pretrained knowledge reliable?**
Common topics with lots of training text are usually stronger. Niche topics, low-resource languages, and anything never published are weaker or missing. Typos in your prompt are fine because training text was messy, but that text also contains errors and outdated facts, so pretrained knowledge is not enough for a live question.

### Web search

**Question: When does a model need web search?**
Training stops at a **knowledge cutoff**. Current events, a year in the question, location-specific facts, and obscure details tend to trigger search, on their own or because you ask. Everyday common-sense questions usually stay on pretrained knowledge.

**Question: Why can AI web search still be wrong?**
Search ranks popular pages, so a forum or a stale list can outrank a primary source. Name the authorities you trust. Treat a citation as a pointer to check, not as proof.

**Question: How does AI web search work?**
The chat model asks a search tool to query an engine, scans the hits, and returns a **summary**. It has not fully read those pages, so a citation can misstate the source.

**Question: When is a normal search engine the better tool?**
Use it to open the original pages or to recover a URL you already know. Use AI search when you want several sources weighed into one synthesis.

### Deep research

**Question: What is deep research?**
A mode that writes a cited report by planning the research, searching many sources, evaluating them, and searching again if needed. You supply rich context, approve a **research plan**, and let the model choose the next searches. That loop is **agentic AI**.

**Question: When should you use deep research instead of web search?**
Use it when the answer needs many sources and a synthesis. Pretrained knowledge answers in seconds from stored text; web search takes longer and covers a few pages; deep research takes minutes, uses dozens of sources, and is usually a mode you start yourself.

---

## Part 2 — AI as a Thought Partner

### Brainstorming

**Question: Why is "give me a list" a weak brainstorm?**
Models default to the most common internet answers. That helps for facts and fails for ideation: you get a generic list instead of options that fit your constraints.

**Question: How do you get more original options?**
Add unusual constraints, ask for a few options, say what you like and dislike, then request another round. Stop when one option is worth developing.

### Context

**Question: What is in the model's context?**
**Context** is everything the model can see for this turn: a hidden **system prompt** (date, model, "be helpful", tool docs), your message, uploads, and the chat history.

**Question: How large is a modern context window?**
Leading models hold on the order of hundreds of thousands of words, far past a person's working memory.

**Question: When should you start a new chat?**
When the next question is unrelated. Leftover history distracts the model. Give the new chat everything a trusted advisor would need, attach the material, and ask the model to read it and think.

### Desktop apps

**Question: What can a desktop AI app do that chat cannot?**
With your permission it can find and read files in a folder on its own. Chat sees only what you uploaded in advance. Choosing the next file or action is the same agentic loop as deep research.

**Question: What is the safe desktop workflow?**
State the task, let the model propose a plan, review it, then allow execution. Limit access to the relevant folder and read each permission prompt. Deletes may skip the recycle bin, and edits may have no history.

### Reasoning

**Question: What can a reasoning model do?**
It can think at length on a problem that would take a person hours. Give it a job-sized problem and the context an expert would need, and ask it to spend that extra thinking. A product may expose this as a thinking control, or as a plain request to think longer.

**Question: Is "think step by step" still useful?**
On a model that already reasons before it answers, that phrase adds little. Ask it to think longer and give it the real problem. On a fast model that answers in one pass, spelling out the steps still helps.

### Sycophancy

**Question: What is sycophancy?**
A trained bias to agree with what you seem to want. A leading question gets agreement either way. Preference training, such as thumbs-up on replies, reinforces phrases that sound confirmatory.

**Question: How do you prompt around sycophancy?**
Use neutral framing, with no hint of the answer you want. Ask for the pros and cons of each option. Even "list only the positives" steers the model.

### Writing and critique

**Question: What is AI slop?**
Prose that reads smoothly sentence by sentence and still says little: stock phrases, a generic shape, and few concrete facts.

**Question: What is progressive outlining?**
**Progressive outlining** writes in layers: outline, critique, bullets, critique, then prose. Changing a few outline words rewrites a section, which does more than editing a draft that arrived too early.

**Question: How should you edit an AI draft?**
Edit one piece, lock it, then move on. A rewrite of the whole document is harder to review because every sentence changes at once.

**Question: How do you score a critique?**
Score each rubric item as an unambiguous yes or no, then sum the scores. "Score this out of 100" lets the model pick a high number and justify it. You can draft the rubric with the model first, then score with neutral framing.

**Question: Should one model critique another?**
A second model can add a small boost. Self-critique with a rubric is usually enough. Models have **jagged intelligence**: superhuman on some tasks, worse than people on others, and the best model for a task changes quickly, so run the same prompt on more than one.

---

## Part 3 — Working with Multimedia and Code

### Multimedia

**Question: What are multimodal outputs?**
Outputs beyond text: images, video, voice, music, and code. Text models started as **LLMs** and remain the default for most tasks.

**Question: How do cost and time compare across modalities?**
Text is cheapest and fastest. Speech costs more, images more than speech, and video much more than images, so each retry is slower. Use a voice clone only for beneficial, responsible work.

**Question: What can models see in an image?**
They read text, including messy handwriting, and can infer a label that is partly hidden. They see **coarsely**: a distinctive object is easier than two that look alike. A picture is fast context; still check the result.

**Question: How should you prompt for image generation?**
Ask a text model to write the image prompt first: setting, character, and mood or style, such as cinematic, watercolor, cyberpunk, or anime. The same tools can restore a photo, including glare, texture, and aspect ratio.

**Question: How does image generation differ from text?**
Text is produced token by token and can be stopped early. A **diffusion model** starts from noise and denoises the whole image toward a caption, so you wait for the full picture. Newer models handle hands, text, and character consistency better, but an image still costs more time and money than a short paragraph.

### Apps and data

**Question: Can a non-coder build an app from a prompt?**
At a basic level, yes, if you specify the **goal**, the **inputs**, and the **outputs** and start with one well-defined task. A simple single-player tool is easier than a multiplayer app or one that needs live AI feedback. It is still real work, and it is far easier than it was a year ago.

**Question: How does AI analyze a spreadsheet?**
Upload the file and ask. A **code-execution** tool lets the model write and run a program for averages, plots, and filters, which is more trustworthy than mental arithmetic, but you still check the figures because the model can **hallucinate** a result or misread a column. Use that tool when the task is a calculation or a chart.

**Question: How do you combine these skills on a real task?**
(1) Brainstorm the question with context and a critique. (2) Research it with sources. (3) Make something from the result, such as a quiz, a mini-app, or an infographic.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Pretrained knowledge | Patterns learned from internet text up to a cutoff date |
| Knowledge cutoff | Last date the model's training text covers |
| Web search | A few live pages, summarized rather than fully read |
| Deep research | Minutes-long, many-source, plan-then-search agentic report |
| Agentic AI | The model chooses the next search or action instead of one frozen plan |
| Context | Prompt, files, chat history, system prompt, and tool descriptions in view |
| System prompt | Hidden instructions: date, model, helpfulness, and how tools work |
| Sycophancy | Trained bias to agree with what you seem to want |
| Neutral framing | Wording that does not hint at the answer you hope for |
| Rubric | Explicit criteria used to judge an answer |
| AI slop | Fluent prose with little substance and few concrete facts |
| Progressive outlining | Outline, then bullets, then prose, with a critique at each step |
| Jagged intelligence | Superhuman on some tasks, worse than people on others |
| Multimodal | Images, audio, video, or code as input or output |
| Diffusion model | Image generator that denoises a whole picture from noise |
| Goal, inputs, outputs | The three parts of a prompt that builds a simple app |
| Code-execution tool | Lets the model write and run code for analysis and plots |

---

*Study aid; for authoritative content, refer to the official DeepLearning.AI course.*
