# AI Code Review — Course Examples

This folder holds the coding examples for *AI Code Review* (DeepLearning.AI,
Nnenna Ndukwe; also listed as the Qodo short course on the roadmap). The
scripts keep the course's three labs, one file per lesson. Together they
compare a diff-only review with a context-aware review, build a small
retrieval index over a toy repository, and compare one general reviewer
with a security-plus-pattern ensemble.

- `01_why_context_matters.py` — the same `review()` call on
  `pr_001_auth_bypass`, once with no context and once with the task text
  and the hand-written context stored on that PR. The prints for that
  single example are commented out. The file then scores both approaches
  on all 15 sample PRs, prints precision, recall, and F1, opens a bar
  chart, and prints which known issues only the context-aware pass caught.
- `02_building_context_engine.py` — chunks the 25-file toy repository with
  the standard-library AST, embeds the chunks, and stores them in an
  in-memory Chroma collection. It retrieves context for
  `pr_002_sql_injection`, then scores three reviews of every sample PR:
  no context, the full chunk dump, and the top 15 retrieved chunks.
- `03_building_specialized_code_reviews_agents.py` — rebuilds that index,
  then scores a general reviewer against an ensemble. The ensemble runs a
  security agent and a pattern agent on the same retrieved context and
  merges their findings. It prints the metric delta and a per-PR table.
- `src/data/sample_prs.py` — 15 synthetic pull requests (`pr_001` through
  `pr_015`). Each record has a title, a diff, task text, a hand-written
  context string, and `expected_issues`. `load_pr` and `load_all_prs`
  copy a record and set `id`.
- `src/data/toy_repository.py` — `get_toy_repository()` returns a dict of
  25 Python source strings (`app/api/`, `app/auth.py`, `app/models.py`,
  `app/utils/`, `app/legacy/old_api.py`, and the rest). Those strings are
  the corpus. Nothing in this folder starts a web server.
- `src/context_engine/` — `chunk_repository`, `embed_chunks`
  (`text-embedding-3-large`), and `ContextRetriever` (in-memory Chroma).
- `src/review_agents/reviewer.py` — `review()` and `DEFAULT_REVIEW_PROMPT`.
  This is the reviewer the three lessons call. It uses `gpt-4o-mini`.
- `src/review_agents/specialized.py` — `review_security`, `review_pattern`,
  and `review_ensemble`, also on `gpt-4o-mini`. Lesson 03 calls the ensemble.
- `src/review_agents/diff_only_reviewer.py` and
  `src/review_agents/context_aware_reviewer.py` — an older pair of
  reviewers. Both call `gpt-4o`. None of the three lesson scripts import
  them.
- `src/utils/` — issue matching, the lesson-01 evaluation, rich tables,
  the findings summary, and the Plotly charts for lessons 01 and 02.
- `src/helpers/` — the lesson-03 evaluation and its bar chart. The same
  modules also define efficiency and precision-recall helpers that
  `03_building_specialized_code_reviews_agents.py` does not call.

Fast-reference Q&A for the same course:
[study_docs_qa/03_prompting_and_integration/11_ai_code_review.md](../study_docs_qa/03_prompting_and_integration/11_ai_code_review.md).

For a beginner-friendly study reference about `.venv/`, `__pycache__/`, and
the `__init__` method, see
[PYTHON_REFERENCE.md](../PYTHON_REFERENCE.md) at the repository root. It applies
to every Python folder in this repository.

## Project layout

```
09_ai_code_review/
├── .venv/                                 # local virtual environment (gitignored)
├── __pycache__/                           # compiled bytecode, if Python created it (gitignored)
├── README.md
├── requirements.txt                       # pinned direct dependencies for this folder
├── 01_why_context_matters.py
├── 02_building_context_engine.py
├── 03_building_specialized_code_reviews_agents.py
└── src/
    ├── context_engine/                    # chunker, embedder, Chroma retriever
    ├── data/                              # 15 sample PRs and the 25-file toy repo
    ├── helpers/                           # lesson 03 metrics and charts
    ├── review_agents/                     # general reviewer, ensemble, unused gpt-4o pair
    └── utils/                             # matching, evaluation, rich tables, charts
```

Each folder that has its own Python code can have its own `.venv/`. The
repository root `.gitignore` ignores every `.venv/` and `__pycache__/`, so
neither is committed.

The sample diffs and the toy repository mention FastAPI, Pydantic, slowapi,
bcrypt, Stripe, and `requests`. Those names live inside Python strings. The
lessons never import them, and `requirements.txt` does not install them.

Credentials live in a single `.env` at the **repository root** (one level above
this folder), so every script in the repository shares it:

```
ai-engineer-roadmap/
├── .env                                    # real credentials (gitignored)
└── 09_ai_code_review/
    └── 01_why_context_matters.py
```

## First-time setup

This folder works with the system Python (here, 3.14). Check your version:

```bash
python3 --version
```

Then:

```bash
cd ~/code/ai-engineer-roadmap/09_ai_code_review
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### What each step does

**`cd ~/code/ai-engineer-roadmap/09_ai_code_review`** moves into the folder
that contains the scripts. The environment is created here, next to the code
it is used for.

**`python3 -m venv .venv`** creates a self-contained virtual environment in
`.venv/`, so packages are installed for this project without modifying your
system Python.

**`source .venv/bin/activate`** makes `python` and `pip` point into `.venv/`.
You will usually see `(.venv)` in your prompt.

**`pip install -r requirements.txt`** installs the pinned packages into
`.venv/`:

- `openai==2.41.1` — the OpenAI client. `reviewer.py`, `specialized.py`,
  and the two unused reviewers call `chat.completions.create`.
  `embedder.py` and `retriever.py` call `embeddings.create` with
  `text-embedding-3-large`. `matching.py` calls it with
  `text-embedding-3-small`.
- `chromadb==1.5.9` — `ContextRetriever` builds an in-memory collection
  with `chromadb.Client` and `is_persistent=False`. Lessons 02 and 03
  create that index and throw it away when the process exits.
- `pandas==2.3.3` — metric tables and the per-PR summary.
- `jinja2==3.1.6` — `DataFrame.style` imports jinja2 as soon as a helper
  builds a styled table. `print_table` then reads the underlying frame and
  draws it with rich, so the HTML template is never rendered, but the
  import still runs.
- `plotly==6.8.0` — the bar charts and the context-size scatter. Each
  lesson sets the renderer to `browser` and calls `fig.show()`.
- `python-dotenv==1.2.1` — `load_dotenv(find_dotenv())` loads
  `OPENAI_API_KEY` from the root `.env`.
- `rich==15.0.0` — `print_table` and the lesson scripts' `print`.
- `ipython==9.19.1` — `src/utils/display.py` imports `IPython.display` at
  import time. Lesson 02 prints the three-way metrics table through
  `IPython.display.display`.

`numpy` is not imported by this folder. Chroma pulls it in. `pydantic` is
not imported either. The OpenAI client and Chroma pull it in. They are not
pinned on their own lines in `requirements.txt`.

`requirements.txt` is the Python equivalent of `package.json` in a Node
project: it records the exact versions this folder needs, so the environment can
be recreated elsewhere.

> `os`, `sys`, `ast`, `dataclasses`, `warnings`, and `typing` are part of
> Python's standard library, so they are **not** installed with `pip`.
> Importing them always works. The chunker uses `ast.parse`. A file that
> raises `SyntaxError` contributes no chunks. `matching.py` computes cosine
> similarity with `sum` and `** 0.5`.

## Credentials: keep them secret

The scripts read one environment variable:

- `OPENAI_API_KEY`

This is a **critical secret**. It can be used to call OpenAI and bill your
account, so it must never be committed, pasted into chat, or shared.

It lives in a single `.env` file at the **repository root**. Create or edit it:

```bash
cd ~/code/ai-engineer-roadmap
nano .env
```

Add this line (alongside any other keys this repo already uses):

```dotenv
OPENAI_API_KEY=your-secret-key
```

Rules for this file:

- `.env` is listed in the repository-root `.gitignore`, so Git ignores it.
- There is no committed template: never put real keys in a tracked file.
- If you ever commit a key by accident, rotate it immediately in OpenAI.
- The scripts load `.env` with `load_dotenv(find_dotenv())`, which walks up
  from the current working directory. Run them from this folder or
  elsewhere inside the repository so they can find the root `.env`.

`reviewer.py`, `specialized.py`, `matching.py`, and the two unused
reviewers each construct `OpenAI()` at import time. The lessons load
`.env` before those imports. A missing key prints
`WARNING: OPENAI_API_KEY not set.` and the file keeps going. The first
`chat.completions.create` then fails, `review()` catches it, prints the
error, and returns an empty findings list. The tables still appear, with
scores computed from those empty reviews.

## Running the scripts

Every time you open a **new terminal**, activate the environment first:

```bash
cd ~/code/ai-engineer-roadmap/09_ai_code_review
source .venv/bin/activate

python 01_why_context_matters.py
python 02_building_context_engine.py
python 03_building_specialized_code_reviews_agents.py
```

Each file is standalone. Lesson 01 never builds the index. It passes the
`context` string stored on each sample PR. Lessons 02 and 03 each embed
the toy repository again and keep the Chroma collection in memory for that
process only. There is no `docs/chroma/` directory to reuse.

Run them from this folder. Each script inserts the parent directory at the
front of `sys.path`. Python still finds `src` because the script's own
directory stays on the path, and the repository root has no `src` package.

These runs call the API many times. Budget a few minutes and the
corresponding spend for each file.

`01_why_context_matters.py` reviews `pr_001_auth_bypass` twice before the
printed evaluation, once with `context=None` and once with that PR's task
and context. The finding text and the three matching tables for that pair
are built and then not printed. It then loads all 15 PRs and
`evaluate_reviewers` reviews each one twice (diff-only, then
context-aware): 32 `gpt-4o-mini` chat calls in total, `temperature=0`,
`max_tokens=800`. Matching a finding to a known issue tries keyword overlap
and substring containment first. When that score stays under 0.3 it embeds
both sentences with `text-embedding-3-small` and accepts cosine similarity
of at least 0.45. The file prints `Loaded 15 PRs for evaluation`, a
progress line per PR, a rich metrics table, the precision/recall/F1 delta,
and a per-PR summary. `fig.show()` opens
`Review Performance: Diff-Only vs Context-Aware` in the browser.

`02_building_context_engine.py` prints the 25 toy files and their line
counts, the chunk-type counts, and the first three chunks. It embeds every
chunk with `text-embedding-3-large` in batches of 100, builds the index,
and prints the top 10 hits for `pr_002_sql_injection` with a similarity of
`1 - distance`. It then prints the character size of the full chunk dump
against the top 15 chunks. The evaluation loop reviews every PR three
times (no context, full context, selective top 15): 45 `gpt-4o-mini` chat
calls. Query embeddings are separate: one for the `pr_002` demo, one for
the size comparison, and one `retrieve_for_pr` per PR in the loop. The three-way
metrics table goes through `IPython.display.display`, which prints the
frame in the terminal. Two browser charts follow: the grouped bars
`Context Quality Comparison: Full vs Selective`, and the scatter
`Context Efficiency: Quality vs. Cost Trade-off`, with an F1-per-KB line
under the scatter.

`03_building_specialized_code_reviews_agents.py` embeds the toy repository
again, prints the character length of the general, security, and pattern
prompts, and runs `evaluate_general_and_ensemble`. For each of the 15 PRs
that helper retrieves the top 15 chunks once, calls `review()`, then calls
`review_ensemble()`. The ensemble itself calls the security agent and the
pattern agent: 45 `gpt-4o-mini` chat calls, plus 15 query embeddings. The
merge keeps findings both agents share, then adds at most one extra
high or medium finding from each agent. The file prints a rich comparison
table, the metric delta, the bar chart `General Agent vs Ensemble
Performance`, and a per-PR table of issues found over issues expected.

You can tell the environment is active because `(.venv)` appears at the start of
your prompt. To check which Python is being used:

```bash
which python
```

It should print a path inside `09_ai_code_review/.venv/bin/`.

`__pycache__/` is created by Python when it compiles a local module. You do
not create it by hand. Deleting `__pycache__/` is safe. Python regenerates
it when needed.

## When you are done

```bash
deactivate
```

This restores your terminal to the system Python. It does **not** delete the
environment or uninstall anything, so you can activate it again later.

## Coming back later

You do **not** need to reinstall anything:

```bash
cd ~/code/ai-engineer-roadmap/09_ai_code_review
source .venv/bin/activate
python 01_why_context_matters.py
deactivate
```

## Virtual environment rules

- A virtual environment contains **absolute paths**. It cannot be moved or
  renamed. If it is in the wrong folder, delete it and create it again.
- Only one environment can be active in a terminal at a time. Run `deactivate`
  before activating a different one.
- Activation is per terminal. A new terminal starts with the system Python, so
  activate the environment again.

## Course notes that differ from the study note

The study note's review example calls `client.responses.create` and reads
`output_text`, and it says to take the model id from the provider's current
list. The lessons call `client.chat.completions.create` and read
`choices[0].message.content`. `review()` and both specialists hardcode
`gpt-4o-mini` with `temperature=0` and `max_tokens=800`. The unused
`review_diff_only` and `review_with_context` hardcode `gpt-4o`.

The index and each retrieval query use `text-embedding-3-large`. Issue
matching uses `text-embedding-3-small` only after keyword overlap and
substring containment both miss, and it accepts a pair at cosine similarity
0.45. Cosine similarity is computed in Python. This folder does not import
NumPy.

The study note shows `chromadb.EphemeralClient()` and
`chromadb.PersistentClient(path=...)`. `ContextRetriever` uses
`chromadb.Client(Settings(anonymized_telemetry=False, is_persistent=False))`.
`create_index` deletes any existing collection of the same name and adds
the chunks again. The collection lives for that process.

Chunking uses `ast.parse`, keeps each function, async function, and class,
and visits methods inside a class. A function whose name starts with
`test_` is marked `test`. A nested function stays inside its parent chunk.
The chunker does not use `ast-comments`.

Comparison tables are pandas Stylers. `print_table` draws them with rich.
Lesson 02's three-way table is the one path that still calls
`IPython.display.display`. Charts use the Plotly `browser` renderer.
`nbformat` is not installed. The notebook renderers (`png`, `vscode`) raise
without it, which is why each lesson sets `pio.renderers.default` before
the first `show()`.

## Troubleshooting

- `ModuleNotFoundError: No module named 'openai'` / `'chromadb'` /
  `'pandas'` / `'plotly'` / `'dotenv'` / `'rich'` / `'IPython'` /
  `'jinja2'`: the environment is not activated, or the packages were
  installed elsewhere. Activate it and run `pip install -r requirements.txt`.
- `ModuleNotFoundError: No module named 'src'`: the script directory is not
  on `sys.path`. Run `python 01_why_context_matters.py` from this folder
  rather than importing the file as a module from the repository root.
- `WARNING: OPENAI_API_KEY not set.` followed by `Error in diff-only review`
  or `Error in context-aware review`: the root `.env` has no key, or the
  shell was started outside the repository so `find_dotenv()` could not
  walk up to it. The script still prints tables. Those scores are from
  empty finding lists.
- `AuthenticationError` / `401`: the key is present and OpenAI rejected it.
  Replace `OPENAI_API_KEY` in the root `.env` and run again from this folder.
- `BadRequestError` from `chat.completions.create`: the call sends
  `model="gpt-4o-mini"`, `temperature=0`, and `max_tokens=800`. A model
  snapshot that rejects `temperature=0` fails on every review, and
  `review()` turns that into an empty findings list.
- The file sits for several minutes after `Loaded 15 PRs`: lesson 01 makes
  32 chat calls, lesson 02 makes 45, and lesson 03 makes 45, plus the
  embedding calls described above. Leave the process running.
- A chart does not open: `fig.show()` uses the browser renderer and asks
  the system browser to open a temporary HTML file. The tables have
  already been printed. On a machine with no browser, that step is the
  one that fails.
- `ImportError` mentioning `nbformat`: something set the Plotly renderer
  back to `notebook`, `png`, or `vscode`. The lessons set `browser` before
  they import the helpers that call `show()`.
- Lesson 01 finishes the single `pr_001` reviews with no finding text:
  those `print` calls sit in triple-quoted blocks or behind `#`. The chat
  calls still run. The first output of the evaluation is
  `Loaded 15 PRs for evaluation`.
- Chunk count is smaller than the number of functions you can see in a
  toy file: `chunk_code` returns `[]` for a `SyntaxError`, and a function
  nested inside another function is not its own chunk.

## Managing dependencies

`requirements.txt` in this folder lists the packages these lessons import,
pinned to the versions installed in this folder's `.venv/`. It plays the
same role as `package.json` in a Node project: it is the record of what
must be installed.

To install (or reinstall) everything into an activated environment:

```bash
cd ~/code/ai-engineer-roadmap/09_ai_code_review
source .venv/bin/activate
pip install -r requirements.txt
```

If you add a package you intend to keep, add its pinned version to
`requirements.txt` by hand. Prefer a short list of **direct** imports
(`openai`, `chromadb`, `pandas`, `jinja2`, `plotly`, `python-dotenv`,
`rich`, `ipython`) over `pip freeze`, which also dumps transitive
packages. FastAPI, Uvicorn, Pydantic, NumPy, Kaleido, and `ast-comments`
are not imports of this folder. The first two appear only as text in the
toy repository and the sample diffs. The chunker uses the standard-library
`ast` module. Charts call `fig.show()` and do not export a static image.
