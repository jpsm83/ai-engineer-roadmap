# Assignment 3 — Building RAG Systems with a Vector Database

Module 3 graded programming assignment from DeepLearning.AI's *Retrieval
Augmented Generation (RAG)* course. A study copy of the completed notebook
transpiled into `03_building_rag_systems_with_vector_database.py`.

## What is covered

- Connecting to Weaviate and inspecting the `bbc_collection` BBC News data.
- Graded Exercise 1: `filter_by_metadata` with `Filter.by_property(...).contains_any`.
- Graded Exercise 2: `semantic_search_retrieve` with `near_text`.
- Graded Exercise 3: `bm25_retrieve` with `bm25`.
- Graded Exercise 4: `hybrid_retrieve` with `hybrid` and `alpha`.
- Graded Exercise 5: `semantic_search_with_reranking` with `Rerank`.
- Wiring the retrievers into the RAG prompt and LLM call.

## Files

- `03_building_rag_systems_with_vector_database.py` — completed assignment script.
- `utils.py`, `flask_app.py`, `weaviate_server.py` — local Weaviate and BGE
  inference helpers.
- `setup_collection.py` — local helper that builds `bbc_collection` from
  `data/bbc_data.joblib` when it does not exist.
- `unittests.py` — course public tests (`dlai_grader`).
- `data/bbc_data.joblib` — BBC News articles dataset (43 MB).

## Running locally

The course environment preloads `bbc_collection`. This copy builds an
approximate local collection from `data/bbc_data.joblib` on first run, so the
course test expectations that target the hosted collection may differ
locally. The local setup also leaves `flask_app.py` guarded so importing it
does not download the BGE models.

To enable the full local run:

1. In `flask_app.py`, uncomment the model loads and autostart blocks and
   remove the `SystemExit` guard at the bottom.
2. Run the script from this folder:

```bash
cd 10_RAG/assignments/03_building_rag_systems_with_vector_database
python 03_building_rag_systems_with_vector_database.py
```

Embedded Weaviate data is written to `./.collections/03_vector_database`
(ignored by git).

Quiz notes: [`study_docs_qa/04_RAG/module_03.md`](../../../study_docs_qa/04_RAG/module_03.md).
