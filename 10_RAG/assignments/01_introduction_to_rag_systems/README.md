# Assignment 1 — Introduction to RAG Systems

Module 1 graded programming assignment from DeepLearning.AI's *Retrieval
Augmented Generation (RAG)* course. A study copy of the completed notebook
transpiled into `01_introduction_to_rag_systems.py`.

## What is covered

- Loading the 2024 BBC News dataset (`news_data_dedup.csv`) and its
  pre-computed embeddings (`embeddings.joblib`).
- Writing `query_news(indices)` and using the provided retrievers.
- Graded Exercise 1: `get_relevant_data(query, top_k)`.
- Graded Exercise 2: `format_relevant_data(relevant_data)` with title,
  description, published date, and URL.
- Building a RAG prompt and comparing with-RAG vs without-RAG answers.

## Files

- `01_introduction_to_rag_systems.py` — completed assignment script.
- `utils.py` — data loading, embeddings, retrieval, LLM call, widget helpers.
- `unittests.py` — course public tests (`dlai_grader`).
- `news_data_dedup.csv`, `embeddings.joblib` — assignment data.

## Running

The study copy stops at the top with a `SystemExit` guard so importing it
cannot download `BAAI/bge-base-en-v1.5`. To run it, remove that guard and make
sure the embedding model is available locally or through Hugging Face.

```bash
cd 10_RAG/assignments/01_introduction_to_rag_systems
python 01_introduction_to_rag_systems.py
```

Set `TOGETHER_API_KEY` for the LLM calls, or leave it unset to use
`TOGETHER_BASE_URL` (default `https://api.together.xyz/`).

Quiz notes: [`study_docs_qa/04_RAG/module_01.md`](../../../study_docs_qa/04_RAG/module_01.md).
