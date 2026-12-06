# Study Docs — Rules & Template

Rules for documents in `study_docs_qa/`. These files are the learning source. A reader who never watched the video should learn the concept correctly, including the commands and practices that are current now.

The video chooses which concepts to teach and in what order. It does not freeze syntax, APIs, model defaults, or best practice. When the video and a current official source disagree, the file states the current fact.

Be straightforward. A sentence stays only when it changes what the learner should know or do.

---

## 1. Files and placement

- Write each new `.md` file at the exact path the user names.
- The user owns the folder tree. Do not create folders under `study_docs_qa/`. If a named folder does not exist, stop and ask.
- If the user names `study_docs_qa/` with no subfolder, write the file in that directory (e.g., `study_docs_qa/core_ai_concepts.md`).
- One Markdown file per course, or one file per section when a course is split across parts.
- Filename: lowercase `snake_case` derived from the course or section title, ending in `.md`. Add a numeric prefix (`01_`, `02_`, …) only when the user asks for one.
- Do not rename or move an existing file unless the user asks.
- Existing layout (do not extend it on your own):
  - `study_docs_qa/` — `RULES.md`, course files, and reference notes
  - `00_ai_coding_crash_course/` — one file per course section
  - `01_orientation/` — one file per course
  - `02_llm_literacy/` — one file per course
  - `03_prompting_and_integration/` — one file per course
  - `interviews/` — one file per interview or question set
- Plain Markdown only: no front matter, no HTML, no generated TOCs.
- UTF-8, LF line endings, final newline.

## 2. Document kinds

Do not convert one kind into another unless the user asks.

**Course Q&A.** Notes from a course or a course section (DeepLearning.AI, YouTube, or similar). Use the skeleton in §3. This is the default when the user asks for study notes from a video.

**Reference notes.** A topic note that is not one course (a docs-based LangChain note, an embeddings note, a tracing note). Use the same truth, relevance, and currency rules. The user sets the skeleton. Do not force the course Q&A skeleton onto it.

**Interview notes.** One file per interview or question set. Keep that interview's questions and its company or role frame. Answers are current and direct. Do not generalize them into a course, and do not strip the frame.

## 3. Document skeleton

Every course document follows this exact order:

1. **H1 title:** `# <Course Title> — Q&A`, or `# <Course Title> — <Section> — Q&A` for a file that covers one course section.
2. **Intro:** one or two lines.
   `Fast-reference notes for <Instructor>'s *<Course Title>* (<Publisher>).`
3. **Syllabus flow:** one bold line with the concepts the course teaches, separated by `→`, ending with a period.
   `**Topic 1 → Topic 2 → Topic 3.**`
4. `---`
5. **Body sections** following the course outline, rewritten as concepts.
6. `## Quick Reference` table.
7. Optional `## Formulas` (math/code-heavy courses).
8. `---` then the italic closing note.

Closing note:

`*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*`

The syllabus line names concepts, not lectures (`**Clear instructions → reasoning time → grounding.**`, not `**Lab 2 → the weather demo.**`).

## 4. Headings

- Exactly one `#` (H1).
- `##` for course parts or weeks: `## Part 1 — Topic` or `## Week 1 — Topic`.
- `###` for subtopics only. Never use `####` or deeper.
- Follow the course's own order and grouping. Do not invent sections for topics the course is not teaching.
- Sentence case, preserving proper nouns: `### Machine Learning`, not `### Machine learning`.
- Headings name the concept, not the lecture demo: `### Iterative process`, not `### Refining a product description`.
- Headings get no closing punctuation.
- Separate `---` after the intro, between major `##` parts/weeks, and before the Quick Reference and closing note.

## 5. Purpose of a Q&A

These documents teach the idea. They are not a recap of what happened on screen.

- A reader should learn the idea without the video, and should be able to apply it with current syntax.
- Questions are the ones a learner would look up later (`What is temperature?`, `When should you extract instead of summarize?`).
- Answers resolve that question clearly and **unambiguously**: definition or action first, then the caveat that changes use.
- Cover every major concept from the course. Drop the staging: lab walkthroughs, notebook cells, repo script names, running demos, character names, sample cities, sample SKUs, instructor anecdotes, and "in this lesson we…".
- Keep commands, APIs, formulas, parameters, and workflows. Those are the knowledge. Write them in the current form.

### Agnostic means this

Write the mechanism the lesson is trying to teach.

- A general concept (attention, temperature, chunking, hallucination, evaluation) is not tied to one vendor, one notebook, or one sample product. A short generic illustration may stay when it makes the mechanism clear.
- A course about a specific tool keeps that tool's name. The content is the tool's current interface for the job the course teaches. Drop the course's sample project.
- Do not center an answer on a file that exists only in the course repo (`03_chains.py`, `01_openai_function_call.py`). Describe the call the learner writes in their own code.

## 6. Q&A format

Every content block is a question/answer pair:

```markdown
**Question: Short, direct question?**
Direct answer in one to three sentences.
```

- The whole question line is bold, including `Question:`.
- The answer is plain text and starts on the next line, with no blank line between question and answer.
- Leave one blank line between pairs.
- One question per pair. Merge questions that would produce overlapping answers.
- Write a full question a learner would search for. Not `AI vs. ML?` — write `How does AI differ from machine learning?`.
- Do not ask about the lecture itself (`What running example does the lesson use?`, `What does the final project practice?`).
- Start with the answer itself. Never restate the question or write "The answer is…".
- Keep answers to 1–3 sentences. Exceed this only for a multi-step procedure or a required enumeration.
- No filler ("In summary", "It is important to note", "As we have seen").

### What an answer must do

- **Answer the question that was asked.** If the question is "What is X?", the answer defines X. If the question is "How do you Y?", the answer is the current method.
- Lead with the definition or the action.
- Be unambiguous: one meaning. State an exception only when it changes what the learner should do.
- Prefer the current recommended call over a story. "Wrap user text in delimiters so the model treats it as data." Do not recap a notebook cell.

### Inside answers

- **Bold** a key term the first time it is defined.
- Use inline code for identifiers, parameters, and formulas: `d_model`, `nn.Linear`, `softmax(QKᵀ / √d_k) · V`.
- Prefer prose. Use bullets only for ordered steps, enumerations, or lists of three or more items.
- Use short numbered steps for workflows: `(1) …, (2) …, (3) …`.
- Avoid nested lists.
- A fenced code block is a minimal runnable skeleton of the current API, with a language tag. It is not a transcription of the course repo.
- Course Q&A stays prose. Do not add a diagram unless the user asked for one.

## 7. Content rules

### Scope

- The course outline is the list of concepts to cover. Paraphrase. Do not copy transcript text.
- Teach each concept in general terms. Cut any detail that exists only because of the video's example.
- Use the course's terminology for the concept. Use the current official name for the API.

### Currency

- Before writing a command, API, parameter, install step, library default, model-behavior claim, or recommended practice, confirm it on the current official docs for that tool.
- Replace a fact from the video when it is outdated: a renamed symbol, a removed class, a retired flag, an old install step, a menu that moved, a limit or price that no longer holds, a pattern the vendor no longer recommends.
- State the current fact in plain language. One short clause may name the older form so a reader following the video can find the new one (`The older name is function calling.`).
- Do not invent a version, command, parameter, price, model id, or caveat. If you cannot point to a source, leave it out.
- Snapshot numbers rot (a context-window size, a layer count, a price, a leaderboard score). Keep one only when the learner needs that number and you have just confirmed it. Otherwise state the stable relationship and drop the snapshot.
- Do not pin a demo model id. When an example must name a model, say to take the id from the provider's current model list. State a model-specific constraint (for example a fixed temperature) only when it is a current documented rule for that class of model, not a quirk of one course script.
- Web research stays out of the document. Course Q&A has no external links except the closing note.

### What you may add

Add a detail the video omitted when both are true:

1. It materially helps the learner understand or correctly apply the concept this section teaches.
2. A current official source states it.

Typical additions: the API that replaced a deprecated one, a required argument, a safety default, a failure mode the old advice now causes, a one-line definition a later answer depends on.

Do not add a neighboring topic that would be its own section in another course. Do not add history, product news, or motivation that does not change what the learner should do.

### What to drop

- Lab walkthroughs, sample datasets, product-demo names, character names, and instructor stories.
- Hard-coded outputs of a sample function (a fake weather payload, a toy SKU).
- Paths and filenames that exist only in the course repo.
- Restatements of the previous answer.
- Hedging that hides the point.

### Other kinds

Reference notes follow the same currency, addition, and deletion rules. They may keep a single official-docs link in the intro when the note is organized around that doc. They may keep a diagram that already teaches a structure prose cannot.

Interview notes follow the same currency and deletion rules. Keep the question and the company or role frame. Correct a stale technical claim. Do not rewrite the question into a generic course prompt.

## 8. Conventions

- Em dash with spaces in titles and headings: ` — `.
- Write `vs.` with a period.
- Use `e.g.,` and `i.e.,` with a comma.
- Oxford comma in lists.
- No emojis.
- No trailing whitespace. No double blank lines.
- The Quick Reference table is exactly two columns:

```markdown
| Term | Meaning |
| --- | --- |
| Term | One-line definition |
```

- One term per row. Meanings stay on one line, name the concept, and do not mention a lab.
- Italicize course titles and the closing note.

## 9. Length targets

- Short course (1–2 hours): **1,500–2,200 words per file**.
- Multi-week course or one section of a split course: **up to ~2,500 words per file**.
- If over target, merge overlapping Q&As and cut sentences that do not teach. Never drop a concept the course teaches or a current fact the learner needs to apply it.
- Reference notes and interview notes have no word cap. The same deletion rule applies: if a sentence does not help the learner understand or do the thing, cut it.

## 10. Quality checklist

- [ ] File is at the path the user named. No new folder was created. No file was renamed.
- [ ] The document kind is unchanged unless the user asked.
- [ ] Filename is lowercase `snake_case`.md. Numeric prefix only if the user asked.
- [ ] Course Q&A: one H1 in the form `# Course Title — Q&A`, or `# Course Title — Section — Q&A`.
- [ ] Course Q&A: intro, bold concept syllabus line, Quick Reference, and closing note are present.
- [ ] Structure follows the course outline. Headings name concepts, not demos.
- [ ] Every course item uses the `**Question: …**` / answer format.
- [ ] Questions are lookup questions. Answers are 1–3 sentences, start with the answer, and resolve the question.
- [ ] A reader who has not seen the video can learn the concept and apply it with current syntax.
- [ ] No lecture recap: no lab walkthroughs, script names, sample payloads, character names, or instructor anecdotes.
- [ ] General concepts are not tied to one vendor demo. Tool courses keep the tool and drop the sample project.
- [ ] Key terms bolded on first definition. Code and formulas in inline code.
- [ ] Code blocks, if any, are minimal skeletons of the current API.
- [ ] Quick Reference is two columns. Meanings are generic.
- [ ] Formulas section included when the course is math/code-heavy.
- [ ] Every command, API, parameter, default, and recommended practice was checked against current official docs. Nothing unproved was added.
- [ ] Where the video is stale, the file states the current fact. The older name appears only as a short bridge.
- [ ] Added detail is limited to what this concept needs now. No neighboring topics.
- [ ] Snapshot numbers are confirmed or removed.
- [ ] No demo model ids. No course-repo filenames.
- [ ] Word count within target for a course Q&A.
- [ ] No emojis, filler, links (except a course closing note, or one intro link on a reference note), or double blank lines.

---

## 11. Template

Copy this skeleton for a new course document. For a split course, use one file per section and add the section to the H1: `# COURSE TITLE — SECTION — Q&A`.

```markdown
# COURSE TITLE — Q&A

Fast-reference notes for INSTRUCTOR's *COURSE TITLE* (PUBLISHER).
**TOPIC 1 → TOPIC 2 → TOPIC 3.**

---

## Part 1 — TOPIC 1

### SUBTOPIC

**Question: What is the concept?**
Direct definition, then the how-to or caveat.

**Question: How do you apply it?**
The current method, with `inline code` and a **key term**. A short generic illustration is fine. Do not retell a lab.

---

## Part 2 — TOPIC 2

### SUBTOPIC

**Question: When should you use this?**
Direct answer.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Term | One-line definition |
| Term | One-line definition |

---

## Formulas

- **Name:** `formula`
- **Name:** `formula`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
```
