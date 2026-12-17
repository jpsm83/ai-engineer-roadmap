# Graded Programming Assignments

The five graded programming assignments from DeepLearning.AI's
*Retrieval Augmented Generation (RAG)* course, transpiled from the course
notebooks into Python scripts with their local datasets, helper modules, and
public tests.

Each assignment has its own self-contained folder:

| Module | Assignment | Folder |
| --- | --- | --- |
| 1 | Introduction to RAG systems | `01_introduction_to_rag_systems/` |
| 2 | Implementing retriever functions in a RAG system | `02_implementing_retriever_functions/` |
| 3 | Building RAG systems with a Vector Database | `03_building_rag_systems_with_vector_database/` |
| 4 | Developing a RAG-based Chatbot | `04_developing_a_rag_based_chatbot/` |
| 5 | Improving the ChatBot | `05_improving_the_chatbot/` |

Each folder contains the runnable assignment script with the graded exercises
completed, the course `unittests.py`, local helpers (`utils.py`, and where
needed `flask_app.py` / `weaviate_server.py`), and the datasets used by that
assignment. The quiz study notes for each module are in
[`study_docs_qa/04_RAG/`](../../study_docs_qa/04_RAG/).

## Setup

Install the course dependencies from the parent folder:

```bash
cd 10_RAG
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run an assignment from inside its own folder so its relative data paths
resolve:

```bash
cd assignments/04_developing_a_rag_based_chatbot
python 04_developing_a_rag_based_chatbot.py
```

## Local adaptations

The assignment code keeps the course structure and graded logic. The study
copies differ in environment details:

- Together AI calls use `TOGETHER_BASE_URL` (default
  `https://api.together.xyz/`) and `TOGETHER_API_KEY`. If the key is unset,
  helpers POST to `TOGETHER_BASE_URL` joined with `v1/chat/completions`.
- Model downloads are disabled by default, matching the rest of `10_RAG`.
  Assignments 01 and 02 start with a `SystemExit` guard before loading the
  BGE query encoder. Assignments 03, 04, and 05 use guarded local copies of
  `flask_app.py` and start embedded Weaviate locally instead of relying on a
  prebuilt Coursera collection. See each folder's `README.md` to enable them.
- Assignment 03 builds its `bbc_collection` from
  `data/bbc_data.joblib` the first time it runs with `flask_app.py` enabled;
  assignment 05 builds `Faq` and `products` from `dataset/` when missing.
- Assignment 05 also includes the logging exercise (`generate_log`) and a
  local `get_phoenix_endpoint()` helper for Phoenix tracing.
