# Assignment 4 — Developing a RAG-based Chatbot

Module 4 graded programming assignment from DeepLearning.AI's *Retrieval
Augmented Generation (RAG)* course. A study copy of the completed notebook
transpiled into `04_developing_a_rag_based_chatbot.py`.

## What is covered

- Loading Fashion Forward Hub products and FAQ data.
- Graded Exercise 1: `check_if_faq_or_product(query)` routing prompt.
- Formatting the FAQ layout and answering FAQ questions.
- Graded Exercise 2: `query_on_faq(query, **kwargs)`.
- Graded Exercise 3: `decide_task_nature(query)` creative vs technical routing.
- Graded Exercise 4: `get_params_for_task(task)` sampling parameters.
- Graded Exercise 5: `generate_metadata_from_query(query)` JSON metadata.
- Metadata-filtered product search and the final `answer_query` / chatbot.

## Files

- `04_developing_a_rag_based_chatbot.py` — completed assignment script.
- `utils.py` — assignment helpers (`ChatBot`, `ChatWidget`, LLM helpers).
- `flask_app.py`, `weaviate_server.py` — local inference and embedded Weaviate.
- `unittests.py` — course public tests (`dlai_grader`).
- `dataset/` — `clothes.csv`, `clothes_json.joblib`, `faq.joblib`.
- `clothing_ft_format.csv` — course fine-tuning-format reference data.

## Running

The script runs the Together AI routing/FAQ exercises and then imports the
guarded `flask_app.py` for product search. To run the final product-search
half, enable `flask_app.py` (uncomment model loads and autostart, remove the
bottom `SystemExit` guard), then run from this folder:

```bash
cd 10_RAG/assignments/04_developing_a_rag_based_chatbot
python 04_developing_a_rag_based_chatbot.py
```

The local product collection is stored in `./.collections/04_chatbot`
(ignored by git). The script creates `products` from `dataset/clothes_json.joblib`
when missing.

Quiz notes: [`study_docs_qa/04_RAG/module_04.md`](../../../study_docs_qa/04_RAG/module_04.md).
