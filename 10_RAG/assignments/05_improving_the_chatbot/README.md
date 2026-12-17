# Assignment 5 — Improving the ChatBot

Module 5 graded programming assignment from DeepLearning.AI's *Retrieval
Augmented Generation (RAG)* course. A study copy of the completed notebook
transpiled into `05_improving_the_chatbot.py`.

## What is covered

- Phoenix/OpenTelemetry tracing setup for the Fashion Forward Hub chatbot.
- Loading the `Faq` and `products` Weaviate collections and environment values.
- Graded Exercise 1: shortened `check_if_faq_or_product` prompt (< 180 tokens).
- Graded Exercise 2: `query_on_faq(..., simplified=True)` using Weaviate
  semantic search for the top 5 FAQ entries.
- Graded Exercise 3: shortened `decide_task_nature` prompt.
- Graded Exercise 4: `get_relevant_products_from_query(..., simplified=True)`
  skipping metadata filters for a direct semantic search.
- Logging exercise: `generate_log(query, kwargs, total_tokens, result, logging_dataset)`.
- Comparing standard and simplified prompts by tokens, cost, and traces.

## Files

- `05_improving_the_chatbot.py` — completed assignment script.
- `utils.py` — assignment helpers including tracing-aware `ChatBot` /
  `ChatWidget`, Phoenix endpoint helpers, and filtering helpers.
- `flask_app.py`, `weaviate_server.py` — local inference and embedded Weaviate.
- `setup_collections.py` — creates local `Faq` and `products` collections from
  the dataset when missing.
- `unittests.py` — course public tests (`dlai_grader`).
- `dataset/` — `clothes.csv`, `clothes_json.joblib`, `faq.joblib`,
  `clothing_ft_format.csv`.
- `faq_or_products.csv` — labelled FAQ/product prompt examples.

## Running

The course environment provides the Weaviate collections and Phoenix service.
Locally, the script imports guarded `flask_app.py` first, so it stops before
starting Weaviate or Phoenix until models are enabled. To run the full
assignment:

1. In `flask_app.py`, uncomment the model loads and autostart blocks and
   remove the bottom `SystemExit` guard.
2. Optionally remove the `make_url()` / `px.launch_app()` cells if you do not
   need the Phoenix UI; tracing uses `http://localhost:6006`.
3. Run from this folder:

```bash
cd 10_RAG/assignments/05_improving_the_chatbot
python 05_improving_the_chatbot.py
```

The local collections are stored in `./.collections/05_chatbot` and are built
once from `dataset/`. Generated data is ignored by git.

Quiz notes: [`study_docs_qa/04_RAG/module_05.md`](../../../study_docs_qa/04_RAG/module_05.md).
