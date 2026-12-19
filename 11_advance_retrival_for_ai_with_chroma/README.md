# Advanced Retrieval for AI with Chroma

Study copies of the code examples for DeepLearning.AI's *Advanced Retrieval for
AI with Chroma* (Anton Troynikov / Chroma). The scripts build a small RAG
pipeline over the bundled Microsoft 2022 annual report, then show the retrieval
failure modes and four ways to improve retrieval:

1. `01_overview_of_embeddings_base_retrival.py` — PDF loading, chunking, Chroma
   embeddings retrieval, and a grounded RAG answer
2. `02_pitfalls_of_retrival.py` — UMAP visualisation of retrieval failures:
   distractors, relevancy vs. similarity, and out-of-domain queries
3. `03_query_expansion.py` — expanding a query with an LLM-generated answer and
   with multiple generated queries
4. `04_cross-encoder_re-ranking.py` — re-ranking retrieved candidates with a
   cross-encoder, with and without query expansion
5. `05_embedding_adaptors.py` — training a linear adaptor matrix on
   LLM-labelled relevance feedback to reshape query embeddings

Fast-reference Q&A for the same course:
[study_docs_qa/04_embeddings_&_RAG/02_advanced_retrieval_for_ai_with_chroma.md](../study_docs_qa/04_embeddings_&_RAG/02_advanced_retrieval_for_ai_with_chroma.md).

For a beginner-friendly study reference about `.venv/`, `__pycache__/`, and the
`__init__` method, see [PYTHON_REFERENCE.md](../PYTHON_REFERENCE.md) at the
repository root. It applies to every Python folder in this repository.

## Project layout

```
11_advance_retrival_for_ai_with_chroma/
├── .venv/                                  # local virtual environment (gitignored)
├── __pycache__/                            # compiled bytecode, if Python created it (gitignored)
├── README.md
├── requirementx.txt                        # pinned dependencies for this folder
├── helper_utils.py                         # shared PDF/chunk/Chroma/UMAP/printing helpers
├── microsoft_annual_report_2022.pdf        # source document embedded by every script
├── 01_overview_of_embeddings_base_retrival.py
├── 02_pitfalls_of_retrival.py
├── 03_query_expansion.py
├── 04_cross-encoder_re-ranking.py
└── 05_embedding_adaptors.py
```

The repository root `.gitignore` ignores every `.venv/` and `__pycache__/`, so
neither is committed.

Credentials live in a single `.env` at the **repository root** (one level above
this folder), so every script in the repository shares it:

```
ai-engineer-roadmap/
├── .env                                    # real credentials (gitignored)
└── 11_advance_retrival_for_ai_with_chroma/
    └── 01_overview_of_embeddings_base_retrival.py
```

## First-time setup

This folder works with the system Python (here, 3.14). Check your version:

```bash
python3 --version
```

Then:

```bash
cd ~/code/ai-engineer-roadmap/11_advance_retrival_for_ai_with_chroma
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirementx.txt
```

> The dependency file in this folder is named `requirementx.txt` (with an `x`),
> unlike the `requirements.txt` files in sibling folders. Pass that exact
> filename to `pip`.

On a CPU-only machine, install the CPU build of PyTorch first to avoid the large
CUDA wheels:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirementx.txt
```

### What each dependency is for

- `chromadb==1.5.9` — in-memory vector store, collection queries, and the
  `SentenceTransformerEmbeddingFunction` wrapper.
- `sentence-transformers==6.3.0` — default embedding model for Chroma
  (`all-MiniLM-L6-v2`) and the `CrossEncoder` reranker in `04`.
- `langchain-text-splitters==1.2.0` — `RecursiveCharacterTextSplitter` and
  `SentenceTransformersTokenTextSplitter` used to chunk the PDF. The scripts try
  the older `langchain.text_splitter` import first and fall back to
  `langchain_text_splitters` when `langchain` is not installed.
- `pypdf==7.4.0` — extracts text from each page of the annual report PDF.
- `openai==3.66.0` — OpenAI client used by `01` (RAG answer), `03` (query
  expansion), and `05` (query generation and relevance labels).
- `python-dotenv==1.2.4` — loads `OPENAI_API_KEY` from the root `.env` with
  `load_dotenv(find_dotenv())`.
- `numpy==2.5.5` — embedding arrays, projection buffers, and adaptor matrix
  math.
- `tqdm==4.70.2` — progress bars while projecting embeddings and training the
  adaptor.
- `umap-learn==0.6.0` — fits a 2D UMAP projection of the dataset embeddings
  for the scatter plots.
- `matplotlib==3.11.2` — plots the embedding space in `02`, `03`, and `05` and
  the adaptor weights bar chart in `05`.
- `PyQt6==6.12.1` — Qt backend that lets matplotlib open interactive figure
  windows on this setup.
- `torch==2.16.0` — tensor math and autograd for the embedding adaptor in `05`.

`os`, `pathlib`, and `sys`/`set` basics are part of Python's standard library, so
they are **not** installed with `pip`.

## Credentials: keep them secret

Scripts `01`, `03`, and `05` read one environment variable:

- `OPENAI_API_KEY`

This is a **critical secret**. It can be used to call OpenAI and bill your
account, so it must never be committed, pasted into chat, or shared.

It lives in a single `.env` file at the **repository root**. Create or edit it:

```bash
cd ~/code/ai-engineer-roadmap
nano .env
```

Add this line if it is not already there:

```dotenv
OPENAI_API_KEY=your-secret-key
```

Rules for this file:

- `.env` is listed in the repository-root `.gitignore`, so Git ignores it.
- There is no committed template: never put real keys in a tracked file.
- If you ever commit a key by accident, rotate it immediately in OpenAI.
- The scripts load `.env` with `load_dotenv(find_dotenv())`, which walks up from
  the current working directory. Run them from this folder or elsewhere inside
  the repository so they can find the root `.env`.

`02_pitfalls_of_retrival.py` and `04_cross-encoder_re-ranking.py` do not call
OpenAI and work without a key.

## Running the scripts

Every time you open a **new terminal**, activate the environment first:

```bash
cd ~/code/ai-engineer-roadmap/11_advance_retrival_for_ai_with_chroma
source .venv/bin/activate
```

Run them in order; each later script builds on the concepts from the previous
one:

```bash
python 01_overview_of_embeddings_base_retrival.py
python 02_pitfalls_of_retrival.py
python 03_query_expansion.py
python 04_cross-encoder_re-ranking.py
python 05_embedding_adaptors.py
```

Run every script from this folder so the bundled PDF path resolves. Each script
is self-contained: `02` through `05` call `helper_utils.load_chroma(...)`, which
re-reads the PDF, re-chunks it, and embeds the chunks into a fresh in-memory
Chroma collection. Nothing is persisted between runs, so expect the PDF
embedding step each time (and model downloads on the first run).

The first run downloads Hugging Face models into `~/.cache/huggingface/hub` (or
under `HF_HOME`):

- `sentence-transformers/all-MiniLM-L6-v2` (~80-90 MB) — default embedding
  function used by Chroma in all scripts.
- `cross-encoder/ms-marco-MiniLM-L-6-v2` (~90 MB) — reranker used by `04`.

### What each script does

`01_overview_of_embeddings_base_retrival.py` reads
`microsoft_annual_report_2022.pdf` with `pypdf`, drops empty pages, prints the
first page, and chunks the text twice: first into 1000-character pieces with
`RecursiveCharacterTextSplitter`, then into 256-token pieces with
`SentenceTransformersTokenTextSplitter` so chunks fit the embedding model's
input limit. It embeds every chunk with `SentenceTransformerEmbeddingFunction`,
creates the in-memory Chroma collection `microsoft_annual_report_2022`, and asks
"What was the total revenue?". The top 5 documents are printed and sent to
`gpt-4o-mini` via a RAG prompt that answers only from those passages.

`02_pitfalls_of_retrival.py` loads the annual report into Chroma, projects all
chunk embeddings to 2D with UMAP, and plots the embedding cloud. It then queries
"What is the total revenue?" and overlays the query embedding (red X) and its
five retrieved chunks (green circles). Two plot windows are opened with
`plt.show(block=False)` and kept open until the final blocking `plt.show()`.
Three additional queries sit in a triple-quoted block for you to uncomment and
replay: an AI strategy question, a research-and-development investment question,
and the off-topic "What has Michael Jordan done for us lately?", which
demonstrates how vector search always returns nearest neighbors (distractors)
even with no relevant match.

`03_query_expansion.py` demonstrates two query-expansion techniques that leave
the indexed documents unchanged:

- **Generated-answer expansion:** asks the LLM for a hypothetical answer that
  might appear in an annual report, concatenates it with the original query
  "Was there significant turnover in the executive team?", and searches with
  the combined text. The plot shows the original query embedding (red X), the
  augmented embedding (orange X), and the retrieved chunks.
- **Multiple-query expansion:** asks the LLM for up to five short related
  questions, one per line, searches Chroma with the original plus generated
  questions in a single call, prints per-query results, and collects the chunks
  into a deduplicated `unique_documents` set. The plot overlays the original
  query, generated queries, and all retrieved chunks.

Both expansion helpers in this file request the older `gpt-3.5-turbo` model; if
your account does not have access to it, change the `model` default in the
file to a current model.

`04_cross-encoder_re-ranking.py` retrieves the top 10 chunks for "What has been
the investment in research and development?", scores each `[query, document]`
pair with `CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')`, and prints the
scores plus the new 1-based ordering (`argsort` descending). It then combines a
hardcoded original query with five generated follow-up queries about revenue
growth, retrieves candidates for all six queries, deduplicates them into a list,
scores every unique chunk against the original query, and prints the new
0-based ordering. The script prints scores and positions; it does not print the
reordered documents themselves.

`05_embedding_adaptors.py` builds a small training set from LLM feedback: it
generates 10-15 annual-report analysis questions, retrieves the top 10 chunks
for each, and asks the LLM to label every query-chunk pair `yes` or `no`
(`+1` / `-1`). A `d × d` adaptor matrix `W` is initialised with random values
and trained for 100 epochs with manual gradient descent to maximise cosine
similarity between `W q` (the adapted query embedding) and relevant document
embeddings via MSE loss. The script prints the best loss, shows a bar chart of
`W` applied to an all-ones vector, then projects the original and adapted query
embeddings with UMAP and plots both over the document cloud with a legend.

`helper_utils.py` is shared by scripts `02`-`05`:

- `load_chroma(filename, collection_name, embedding_function)` — reads and
  chunks the PDF, creates a fresh in-memory Chroma client/collection, adds the
  chunks with numeric IDs, and returns the collection.
- `word_wrap(string, n_chars=72)` — wraps printed text for readability.
- `project_embeddings(embeddings, umap_transform)` — transforms embeddings into
  2D with a fitted UMAP object and a tqdm progress bar.

## Local adaptations and notes

- The tutorial's notebooks used hardcoded notebook paths. Here every script
  resolves the PDF relative to `__file__` with `BASE_DIR = Path(__file__).resolve().parent`,
  and `helper_utils` accepts the resolved `Path`.
- The splitter imports try `langchain.text_splitter` first and fall back to the
  standalone `langchain_text_splitters` package when `langchain` is not
  installed. The pinned requirements install `langchain-text-splitters` only.
- `02_pitfalls_of_retrival.py` opens plots non-blockingly so both figures stay
  visible together; the final `plt.show()` blocks until you close them.
- All collections are in-memory (`chromadb.Client()`), rebuilt from the bundled
  PDF on each run; there is no on-disk Chroma directory to manage.
- `03` and `05` still use `gpt-3.5-turbo` in their helper defaults, while `01`
  uses `gpt-4o-mini`. Update model names in the scripts if your OpenAI account
  cannot call those models.
- The UMAP projection is for visual inspection only; Chroma ranking uses the
  original embedding similarity.

## Troubleshooting

- `ModuleNotFoundError: No module named 'chromadb'` / `'sentence_transformers'`
  / `'umap'` / `'pypdf'` / `'openai'` / `'dotenv'` / `'torch'`: the environment
  is not activated, or the packages were not installed. Activate it and run
  `pip install -r requirementx.txt`.
- `ModuleNotFoundError: No module named 'langchain_text_splitters'`: install
  the pinned splitter package with `pip install -r requirementx.txt`. Avoid
  installing only `langchain`; the scripts prefer the standalone package when
  `langchain` is absent.
- `FileNotFoundError` for `microsoft_annual_report_2022.pdf`: run the script
  from this folder. The scripts locate the PDF next to `__file__`, and
  `helper_utils.py` is imported from this folder.
- `KeyError: 'OPENAI_API_KEY'` or `AuthenticationError` / `401` in `01`, `03`,
  or `05`: put `OPENAI_API_KEY` in the repository-root `.env` and run from
  inside the repository so `find_dotenv()` can walk up to it.
- `NotFoundError` / model-not-found from OpenAI in `03` or `05`: the scripts
  request `gpt-3.5-turbo`. Change the `model` argument/default to a model your
  account can access.
- The scripts take a while on first run: they download the sentence-transformer
  embedding model (and the cross-encoder in `04`) from Hugging Face, and each
  run re-embeds the whole PDF into a new in-memory collection.
- No plot window appears or Qt errors on a headless machine: matplotlib needs a
  display to open the figures from `02`, `03`, and `05`. Run in a desktop
  session, or use a non-interactive backend and save figures instead.
- `04_cross-encoder_re-ranking.py` prints index numbers rather than document
  text after re-ranking: that is the current file's behavior. Use the printed
  indices to look up the corresponding entries from the retrieved list.
- `02_pitfalls_of_retrival.py` appears to stop after the second plot: the final
  `plt.show()` waits until you close the open figure windows. The other three
  query demos are inside a triple-quoted block and do not run until uncommented.

## Managing dependencies

`requirementx.txt` in this folder lists the direct packages this example needs,
pinned to exact versions. It plays the same role as `package.json` in a Node
project: it is the record of what must be installed.

To install (or reinstall) everything into an activated environment:

```bash
cd ~/code/ai-engineer-roadmap/11_advance_retrival_for_ai_with_chroma
source .venv/bin/activate
pip install -r requirementx.txt
```

If you add a package you intend to keep, add its pinned version to
`requirementx.txt` by hand. Prefer a short list of **direct** imports over
`pip freeze`, which also dumps transitive packages. To check what is currently
installed:

```bash
pip list
```

When you are done:

```bash
deactivate
```

This restores your terminal to the system Python. It does **not** delete the
environment or uninstall anything, so you can activate it again later.
