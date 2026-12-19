# Building and Evaluating Advanced RAG

Local script versions of the DeepLearning.AI course **Building and Evaluating Advanced RAG** (Lessons 1–4). The code follows the course notebooks cell-by-cell, with only the changes needed to run locally: local asset paths, `.env` loading, current LlamaIndex 0.14 / TruLens 2.x APIs, and `gpt-4o-mini` in place of the retired `gpt-3.5-turbo` model.

## Files

| File | Description |
| --- | --- |
| `01_advance_rag_pipeline.py` | Lesson 1: baseline RAG, TruLens evaluation harness, sentence-window retrieval, and auto-merging retrieval overview. |
| `02_rag_triad_of_metrics.py` | Lesson 2: sentence-window query engine evaluated with the TruLens RAG triad — Answer Relevance, Context Relevance, and Groundedness. |
| `03_sentence-window_retrieval.py` | Lesson 3: sentence-window node parsing, metadata replacement, reranking, index build/load, and evaluation with window sizes 1 and 3. |
| `04_auto-merging_retrieval.py` | Lesson 4: hierarchical node parsing, auto-merging retrieval, two-layer and three-layer index evaluations, leaderboard, and dashboard. |
| `utils.py` | Shared helpers for API keys, TruLens RAG triad metrics/recorders, and sentence-window / auto-merging index and query-engine builders. |
| `requirements.txt` | Pinned Python dependencies for all scripts. |
| `eBook-How-to-Build-a-Career-in-AI.pdf` | Source document used to build the RAG indexes. |
| `eval_questions.txt` | 10 evaluation questions used in Lesson 2. |
| `generated_questions.text` | Lecture evaluation question used in Lessons 3 and 4. |

## Prerequisites

- Python 3.10+ (this folder was set up and syntax-checked with Python 3.14)
- An OpenAI API key
- Internet access on first run to download the Hugging Face embedding model (`BAAI/bge-small-en-v1.5`) and reranker model (`BAAI/bge-reranker-base`)

## Setup

1. Create and activate a virtual environment in this folder:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

   For a CPU-only Linux install, you can install CPU PyTorch instead:

   ```bash
   pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
   pip install -r requirements.txt
   ```

3. Create a `.env` file in the repository root (or this folder) with your API key:

   ```env
   OPENAI_API_KEY=sk-...
   ```

   `utils.get_openai_api_key()` loads it via `python-dotenv`.

## Running

Run a lesson script from this folder:

```bash
source .venv/bin/activate
python 01_advance_rag_pipeline.py
python 02_rag_triad_of_metrics.py
python 03_sentence-window_retrieval.py
python 04_auto-merging_retrieval.py
```

Notes:

- Scripts `02`–`04` make multiple OpenAI calls (queries and LLM-judged evaluations), so they can take a while and incur API cost.
- Scripts persist generated indexes next to the scripts (`sentence_index/`, `sentence_index_1/`, `sentence_index_3/`, `merging_index/`, `merging_index_0/`, `merging_index_1/`) and load them on subsequent runs.
- Each dashboard call (`run_dashboard`) starts TruLens on `http://localhost:8501/` and blocks until stopped.
- `04_auto-merging_retrieval.py` preserves the tutorial's query-engine setup line passing `automerging_retriever` to `RetrieverQueryEngine.from_args`; the reusable `utils.get_automerging_query_engine` uses the wrapped `AutoMergingRetriever`.
- The scripts also clear the TruLens database on start so each run produces a clean evaluation session.
