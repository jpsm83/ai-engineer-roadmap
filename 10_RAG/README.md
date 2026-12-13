# Retrieval Augmented Generation (RAG)

Study copies of the DeepLearning.AI / Weaviate RAG course code examples:

1. `01_llm_calls_crafiting_simple_augmented_prompts.py` — LLM calls and simple augmented prompts
2. `02_vector_embeddings_rag.py` — vector embeddings and similarity metrics
3. `03_retrival_metrics.py` — retrieval precision/recall on 20 Newsgroups
4. `04_intro_weaviate_api.py` — Weaviate collections, filters, BM25, hybrid search and reranking
5. `05_chunking.py` — chunking strategies evaluated with Weaviate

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
dataset, and no embedded Weaviate binary.

`01_llm_calls_crafiting_simple_augmented_prompts.py` does not need local models;
it only needs network access and a `TOGETHER_API_KEY`.

To enable a lab later, uncomment the blocks marked “Study copy” and remove the
`SystemExit` guard:

- `02_vector_embeddings_rag.py` — uncomment the model-loading block.
- `03_retrival_metrics.py` — remove the guard at the top and uncomment the
  model-loading block.
- `flask_app.py` — uncomment the model loads and the autostart block, and remove
  the guard at the bottom. Labs 04 and 05 then work.

Models then cache in `~/.cache/huggingface/hub` (or under `HF_HOME`/`MODEL_M3`):

- `BAAI/bge-base-en-v1.5` (~440 MB)
- `BAAI/bge-reranker-base` (~1.1 GB)

Set `TOGETHER_API_KEY` to call Together AI directly. If it is unset, `utils`
falls back to the course proxy at `TOGETHER_BASE_URL`.

## Support files

These are the files the course lab environment provides alongside the notebooks:

- `flask_app.py` — Flask server used by Weaviate's `text2vec-transformers` and
  `reranker-transformers` modules. In the course, importing it loads the models
  and starts the server on `127.0.0.1:5000`. In this study copy those steps are
  commented out, so importing it stops with an explanatory message.
- `utils/` — helper functions (LLM calls, embeddings, printing, output
  suppression), exported from `utils/__init__.py`.
- `data.json` / `data.joblib` — travel dataset used by `04_intro_weaviate_api.py`.
  The binary is the serialized form loaded by the tutorial; `data.json` is the
  readable source. The course does not distribute its original dataset, so this
  is a representative sample with the same fields and value ranges.
- `requirements.txt` — all dependencies needed by the five scripts.

## Running

With downloads disabled, only lab 01 can run without fetching models:

```bash
python 01_llm_calls_crafiting_simple_augmented_prompts.py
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
- Scripts 02/03 load the embedding model from Hugging Face when the lab's local
  `MODELS` directory is not present.
- `flask_app.py` uses `sentence-transformers`' `CrossEncoder` in place of the
  lab's `FlagEmbedding.FlagReranker`; it exposes the same `/vectors` and
  `/rerank` contract to Weaviate.
- `02`, `03`, and `flask_app.py` have their model-loading/download blocks
  commented out and guarded so the study copy cannot download large files by
  accident.
