# Assignment 2 — Implementing Retriever Functions in a RAG System

Module 2 graded programming assignment from DeepLearning.AI's *Retrieval
Augmented Generation (RAG)* course. A study copy of the completed notebook
transpiled into `02_implementing_retriever_functions.py`.

## What is covered

- Building a BM25 index over title + description with `bm25s`.
- Graded Exercise 1: `bm25_retrieve(query, top_k)`.
- Graded Exercise 2: `semantic_search_retrieve(query, top_k)` using
  pre-computed BGE embeddings and cosine similarity.
- Graded Exercise 3: `reciprocal_rank_fusion(list1, list2, top_k, K)`.
- Comparing semantic search, BM25, RRF, and the no-RAG prompt.

## Files

- `02_implementing_retriever_functions.py` — completed assignment script.
- `utils.py` — distance functions, data loading, LLM call, widget helpers.
- `unittests.py` — course public tests (`dlai_grader`).
- `news_data_dedup.csv`, `embeddings.joblib` — assignment data.

## Running

The study copy starts with a `SystemExit` guard before loading the BGE query
encoder. Remove the guard and make the model available locally or through
Hugging Face to run it.

```bash
cd 10_RAG/assignments/02_implementing_retriever_functions
python 02_implementing_retriever_functions.py
```

Quiz notes: [`study_docs_qa/04_RAG/module_02.md`](../../../study_docs_qa/04_RAG/module_02.md).
