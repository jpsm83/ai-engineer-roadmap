# Retrieval Augmented Generation (RAG)

Study copies of the DeepLearning.AI *Retrieval Augmented Generation (RAG)* course code examples, including the Weaviate labs:

1. `01_llm_calls_crafiting_simple_augmented_prompts.py` — LLM calls, message roles, and a simple augmented prompt
2. `02_vector_embeddings_rag.py` — vector embeddings, cosine similarity, and Euclidean distance
3. `03_retrival_metrics.py` — retrieval precision/recall on 20 Newsgroups
4. `04_intro_weaviate_api.py` — Weaviate collections, filters, BM25, hybrid search and reranking
5. `05_chunking.py` — fixed-size, overlap, paragraph, AsciiDoc, and mixed chunking, evaluated with Weaviate
6. `06_exploring_llm_capabilities.py` — conversation context, `top_p`, `top_k`, temperature, repetition penalty, and an interactive chatbot
7. `07_prompt_engineering.py` — text classification, task-specific sampling parameters, and Pydantic-schema JSON output
8. `08_developing_a_rag_based_chatbot.py` — graded assignment: FAQ vs product routing, task parameters, metadata filters, and a clothing-store chatbot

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
dataset, and no embedded Weaviate binary. `08_developing_a_rag_based_chatbot.py`
runs the LLM exercises first, then imports `flask_app` and stops the same way
before starting Weaviate.

`01_llm_calls_crafiting_simple_augmented_prompts.py`,
`06_exploring_llm_capabilities.py`, and `07_prompt_engineering.py` do not need
local models; they only need network access and a `TOGETHER_API_KEY`.

To enable a lab later, uncomment the blocks marked “Study copy” and remove the
`SystemExit` guard:

- `02_vector_embeddings_rag.py` — remove the guard at the top and uncomment the
  model-loading block.
- `03_retrival_metrics.py` — remove the guard at the top and uncomment the
  model-loading block.
- `flask_app.py` — uncomment the model loads and the autostart blocks, and
  remove the guard at the bottom. Labs 04 and 05, and the product-search half
  of lab 08, then work.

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
  suppression, and the module 4 `ChatBot` / `ChatWidget`), exported from
  `utils/__init__.py`.
- `weaviate_server.py` — starts the embedded Weaviate instance used by lab 08.
  The course path `/home/jovyan/data/collections/collections_assignment_4/` is
  `./.collections/08_chatbot`.
- `unittests.py` — the assignment's public tests (`dlai_grader`).
- `data.json` / `data.joblib` — travel dataset used by `04_intro_weaviate_api.py`.
  The binary is the serialized form loaded by the tutorial; `data.json` is the
  readable source. The course does not distribute its original dataset, so this
  is a representative sample with the same fields and value ranges.
- `dataset/clothes_json.joblib` — product records loaded by lab 08 (44,424
  items, including `price` and `product_id`). `dataset/clothes.csv` is the
  source table (44,446 rows, no price). `dataset/faq.joblib` is the 25-entry
  FAQ. Product images are not included.
- `requirements.txt` — all dependencies needed by the bundled scripts.

## Running

With downloads disabled, labs 01, 06, and 07 can run without fetching models:

```bash
python 01_llm_calls_crafiting_simple_augmented_prompts.py
python 06_exploring_llm_capabilities.py
python 07_prompt_engineering.py
```

Lab 06 ends with an interactive chatbot; type `STOP` to exit it.

Lab 08 calls Together for the routing and FAQ exercises, then stops when it
imports `flask_app`. `generate_metadata_from_query` is still the assignment
blank (`prompt`, `response`, and `content` are `None`), so a full run raises
once that function's result is parsed. Fill it in before expecting product
search to run. After enabling `flask_app`, the script builds the `products`
collection from `dataset/clothes_json.joblib` the first time (one embedding
per catalog item). In a terminal the chatbot at the end is `ChatBot`; type
`end conversation` to leave it. In Jupyter it opens `ChatWidget`.

```bash
python 08_developing_a_rag_based_chatbot.py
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
- `08_developing_a_rag_based_chatbot.py` imports `flask_app` and
  `weaviate_server` only when product retrieval starts, and imports
  `ChatWidget`, `generate_with_single_input`, and `generate_params_dict` from
  the local `utils` package. The chatbot model is `Qwen/Qwen3.5-9B`.
- `weaviate_server.py` imports `suppress_subprocess_output` and `extract_ports`
  from `utils`.
