# Retrieval Augmented Generation (RAG)

Study copies of the DeepLearning.AI *Retrieval Augmented Generation (RAG)* course code examples, including the Weaviate labs and the five graded programming assignments:

1. `01_llm_calls_crafiting_simple_augmented_prompts.py` — LLM calls, message roles, and a simple augmented prompt
2. `02_vector_embeddings_rag.py` — vector embeddings, cosine similarity, and Euclidean distance
3. `03_retrival_metrics.py` — retrieval precision/recall on 20 Newsgroups
4. `04_intro_weaviate_api.py` — Weaviate collections, filters, BM25, hybrid search and reranking
5. `05_chunking.py` — fixed-size, overlap, paragraph, AsciiDoc, and mixed chunking, evaluated with Weaviate
6. `06_exploring_llm_capabilities.py` — conversation context, `top_p`, `top_k`, temperature, repetition penalty, and an interactive chatbot
7. `07_prompt_engineering.py` — text classification, task-specific sampling parameters, and Pydantic-schema JSON output
8. `09_tracing_rag_system.py` — tracing a RAG system with OpenTelemetry, Phoenix, and Weaviate

The five graded programming assignments are in `assignments/`, one
self-contained folder per module (including the Module 4 chatbot assignment
that was previously `08_developing_a_rag_based_chatbot.py`):

- `assignments/01_introduction_to_rag_systems/` — Introduction to RAG systems
- `assignments/02_implementing_retriever_functions/` — BM25, semantic search, and RRF
- `assignments/03_building_rag_systems_with_vector_database/` — Weaviate retrieval, hybrid search, and reranking
- `assignments/04_developing_a_rag_based_chatbot/` — FAQ/product routing, metadata filters, and chatbot
- `assignments/05_improving_the_chatbot/` — simplified prompts, cost/token tracking, Phoenix tracing, and logging

Each assignment folder contains its script, local helpers (`utils.py`, and
where needed `flask_app.py` / `weaviate_server.py`), tests, datasets, and a
folder README. See [`assignments/README.md`](assignments/README.md).

## Setup

```bash
cd 10_RAG
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On a CPU-only machine, install the CPU build of PyTorch first to avoid the large
CUDA wheels:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

## Model downloads are disabled

This copy is kept as a code reference. Scripts 02-05 stop with an explanatory
message before downloading anything: no Hugging Face models, no 20 Newsgroups
dataset, and no embedded Weaviate binary. `09_tracing_rag_system.py` runs the
OpenTelemetry and Phoenix toy sections, then stops before section 4 imports
`flask_app` and `weaviate_server`. In `assignments/`:
`01_introduction_to_rag_systems.py` and `02_implementing_retriever_functions.py`
start with a guard before loading the BGE encoder;
`03_building_rag_systems_with_vector_database.py` and
`05_improving_the_chatbot.py` stop at the guarded local `flask_app.py`;
`04_developing_a_rag_based_chatbot.py` runs the LLM exercises first, then
imports `flask_app` and stops before starting Weaviate.

`01_llm_calls_crafiting_simple_augmented_prompts.py`,
`06_exploring_llm_capabilities.py`, and `07_prompt_engineering.py` do not need
local models; they only need network access and a `TOGETHER_API_KEY`.
Sections 1-3 of `09_tracing_rag_system.py` need no API key: they print spans to
the console and send Phoenix traces to `http://localhost:6006`.

To enable a lab later, uncomment the blocks marked “Study copy” and remove the
`SystemExit` guard:

- `02_vector_embeddings_rag.py` — remove the guard at the top and uncomment the
  model-loading block.
- `03_retrival_metrics.py` — remove the guard at the top and uncomment the
  model-loading block.
- `flask_app.py` — uncomment the model loads and the autostart blocks, and
  remove the guard at the bottom. Labs 04 and 05, the product-search half of
  lab 08, and section 4 of `09_tracing_rag_system.py` then work.
- `09_tracing_rag_system.py` — remove the guard before section 4 after enabling
  `flask_app.py`. Section 4 also imports `weaviate_server` and expects a
  Weaviate collection named `Faq`; `dataset/faq.joblib` holds the FAQ data it
  loads.
- Assignment folders 01-05 — each folder has its own README with the guard to
  remove or the local `flask_app.py` blocks to enable. Assignment 03 builds its
  `bbc_collection` from `data/bbc_data.joblib`; assignment 04 creates
  `products` from `dataset/clothes_json.joblib`; assignment 05 creates `Faq`
  and `products` from `dataset/`.

Models then cache in `~/.cache/huggingface/hub` (or under `HF_HOME`/`MODEL_M3`):

- `BAAI/bge-base-en-v1.5` (~440 MB)
- `BAAI/bge-reranker-base` (~1.1 GB)

Set `TOGETHER_API_KEY` to call Together AI with the official client. If the key
is unset, `utils` POSTs to `TOGETHER_BASE_URL` joined with `v1/chat/completions`.
That variable defaults to `https://api.together.xyz/`; the course lab sets it
to its proxy.

## Support files

These are the files the course lab environment provides alongside the notebooks:

- `flask_app.py` — Flask server used by Weaviate's `text2vec-transformers` and
  `reranker-transformers` modules. In the course, importing it loads the models
  and starts the server on `127.0.0.1:5000`. In this study copy those steps are
  commented out, so importing it stops with an explanatory message.
- `utils/` — helper functions (LLM calls, embeddings, printing, output
  suppression, Phoenix URL printing, the notebook-only `restart_kernel`, and
  the module 4 `ChatBot` / `ChatWidget`), exported from `utils/__init__.py`.
- `weaviate_server.py` — starts the embedded Weaviate instance used by section 4
  of the tracing lab. The module 4 and 5 assignment folders carry their own
  local copies. The course path from the Module 4 assignment
  `/home/jovyan/data/collections/collections_assignment_4/` maps to each
  assignment's `./.collections/` folder.
- `assignments/` — the five graded programming assignments, each with its own
  folder, script, tests, datasets, and helpers. The Module 4 tests are in
  `assignments/04_developing_a_rag_based_chatbot/unittests.py`; each
  assignment has its own `unittests.py` (`dlai_grader`).
- `data.json` / `data.joblib` — travel dataset used by `04_intro_weaviate_api.py`.
  The binary is the serialized form loaded by the tutorial; `data.json` is the
  readable source. The course does not distribute its original dataset, so this
  is a representative sample with the same fields and value ranges.
- `dataset/clothes_json.joblib` — product records loaded by lab 08 (44,424
  items, including `price` and `product_id`). `dataset/clothes.csv` is the
  source table (44,446 rows, no price). `dataset/faq.joblib` is the 25-entry
  FAQ. Product images are not included.
- `requirements.txt` — all dependencies needed by the bundled scripts,
  including the Phoenix and OpenTelemetry packages for script 09 and
  assignment 05, and `bm25s` / `python-dateutil` for assignments 01-02.

## Running

With downloads disabled, labs 01, 06, 07, and 09 can run without fetching
models:

```bash
python 01_llm_calls_crafiting_simple_augmented_prompts.py
python 06_exploring_llm_capabilities.py
python 07_prompt_engineering.py
python 09_tracing_rag_system.py
```

Lab 06 ends with an interactive chatbot; type `STOP` to exit it.

Lab 09 runs the OpenTelemetry toy pipeline and the Phoenix toy pipeline, then
stops before Weaviate. The Phoenix UI is `http://localhost:6006` while the
process is running; the process exits at the section 4 guard, which shuts that
UI down with it.

Section 4 is still in the file, after the guard:

- `import flask_app` and `import weaviate_server` load the helpers in this
  folder.
- `joblib.load("dataset/faq.joblib")` loads the FAQ file in this repo. The
  course environment already has a Weaviate collection named `Faq`; this copy
  does not create it.
- The retriever calls `chunks.query.near_text` on that collection.
- The LLM call uses `meta-llama/Llama-3.2-3B-Instruct-Turbo`, the model in the
  lab, through Together via the OpenAI client.

To run section 4 later, enable `flask_app.py` as described above and remove the
`SystemExit` guard in `09_tracing_rag_system.py`. This copy does not create the
Weaviate `Faq` collection; create and populate it to run that section. The lab
then connects with `weaviate.connect_to_local(port=8079, grpc_port=50050)`.

Assignment 04 (`assignments/04_developing_a_rag_based_chatbot/`) calls
Together for the routing and FAQ exercises, then stops when it imports
`flask_app`. The reference solution now fills `generate_metadata_from_query`.
After enabling `flask_app.py`, the script builds the `products` collection
from `dataset/clothes_json.joblib` the first time (one embedding per catalog
item). In a terminal the chatbot at the end is `ChatBot`; type
`end conversation` to leave it. In Jupyter it opens `ChatWidget`.

```bash
cd assignments/04_developing_a_rag_based_chatbot
python 04_developing_a_rag_based_chatbot.py
```

Scripts 02-05 exit before downloading anything. After enabling them as described
above, run them from this directory so the relative data paths resolve:

```bash
python 04_intro_weaviate_api.py
python 05_chunking.py
```

Generated state is ignored by git: `.collections/`, `.models/`, and
`embeddings.joblib` (rebuilt by script 03).

## Local adaptations

Only environment-specific details were changed from the lab notebooks:

- `05_chunking.py` uses `./.collections/05_chunking` instead of the platform's
  `/home/jovyan/...` path, and imports `extract_ports` from `utils`.
- `06_exploring_llm_capabilities.py` uses the course's current
  `Qwen/Qwen3.5-9B` model and keeps temperature values within the API limit
  (the lab's older `3` values are capped at `2.0`).
- Scripts 02/03 load the embedding model from Hugging Face when the lab's local
  `MODELS` directory is not present.
- `flask_app.py` uses `sentence-transformers`' `CrossEncoder` in place of the
  lab's `FlagEmbedding.FlagReranker`; it exposes the same `/vectors` and
  `/rerank` contract to Weaviate.
- `02`, `03`, and `flask_app.py` have their model-loading/download blocks
  commented out and guarded so the study copy cannot download large files by
  accident.
- `assignments/04_developing_a_rag_based_chatbot/04_developing_a_rag_based_chatbot.py`
  imports its local `flask_app` and `weaviate_server` only when product
  retrieval starts, and imports `ChatWidget`, `generate_with_single_input`,
  and `generate_params_dict` from its local `utils.py`. The chatbot model is
  `Qwen/Qwen3.5-9B`. The other assignment folders likewise use their own
  local helpers and datasets; see [`assignments/README.md`](assignments/README.md).
- `weaviate_server.py` imports `suppress_subprocess_output` and `extract_ports`
  from `utils`.
- `09_tracing_rag_system.py` is the study copy of the DeepLearning.AI *RAG*
  Module 5 lab "Tracing a RAG system"
  ([lesson](https://learn.deeplearning.ai/courses/retrieval-augmented-generation/lesson/tthfip/tracing-a-rag-system)).
  It shares the helpers in this folder instead of shipping duplicate copies.
  The tutorial functions are the lab notebook; only the imports and the
  hosted-notebook helpers were changed:
  - `utils.make_url()` prints a Coursera URL when `WORKSPACE_ID` is set.
    Otherwise it prints `http://localhost:6006/`.
  - The LLM client uses `get_proxy_url()`, `get_together_key()`, and
    `get_proxy_headers()` from `utils`. If `TOGETHER_API_KEY` is unset, the
    shared helpers POST to `TOGETHER_BASE_URL` joined with `v1/chat/completions`;
    that variable defaults to `https://api.together.xyz/`.
  - The notebook's `utils.restart_kernel()` calls are omitted because a script
    cannot restart itself. The next section calls `register()` again; the lab
    notes that "Overriding of current TracerProvider is not allowed" does not
    stop the notebook, and the script catches the intentional `ValueError` from
    the second toy trace so Phoenix still runs.
  - Section 4 stops on a `SystemExit` before `import flask_app` and
    `import weaviate_server`. Those imports are the lab's: `flask_app` starts
    the inference server, and `weaviate_server` starts embedded Weaviate.
