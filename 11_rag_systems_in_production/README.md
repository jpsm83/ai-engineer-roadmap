# RAG Systems in Production

Study copy of the DeepLearning.AI *Retrieval Augmented Generation (RAG)* course, Module 5 lab:

1. `01_tracing_rag_system.py` — tracing a RAG system with OpenTelemetry, Phoenix, and Weaviate

Lesson: [Tracing a RAG system](https://learn.deeplearning.ai/courses/retrieval-augmented-generation/lesson/tthfip/tracing-a-rag-system)

The tutorial functions are the lab notebook. Only the imports and the hosted-notebook helpers were changed. See [Local adaptations](#local-adaptations).

## Setup

```bash
cd 11_rag_systems_in_production
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Sections 1–3 need no API key. They print spans to the console and send the Phoenix traces to `http://localhost:6006`.

Section 4 calls Together through the OpenAI client. Set `TOGETHER_API_KEY`. If it is unset, `utils.py` POSTs to `TOGETHER_BASE_URL` joined with `v1/chat/completions`. That variable defaults to `https://api.together.xyz/`.

## What runs

```bash
python 01_tracing_rag_system.py
```

The script runs the OpenTelemetry toy pipeline and the Phoenix toy pipeline, then stops before Weaviate. The Phoenix UI is `http://localhost:6006` while the process is running. The process exits at the section 4 guard, which shuts that UI down with it.

Section 4 is still in the file, after the guard:

- `import flask_app` and `import weaviate_server` load the helpers in this folder.
- `joblib.load("faq.joblib")` is the lab path. The FAQ file in this repo is `10_RAG/dataset/faq.joblib`. The course environment already has a Weaviate collection named `Faq`; this copy does not create it. `data[0]` only shows the record shape.
- The retriever calls `chunks.query.near_text` on that collection.
- The LLM call uses `meta-llama/Llama-3.2-3B-Instruct-Turbo`, the model in the lab.

To run section 4 later, remove the `SystemExit` guard. Importing `flask_app` starts the inference server on port 5000. Importing `weaviate_server` starts embedded Weaviate and can download its binary. Place `faq.joblib` next to the script. The lab then connects with `weaviate.connect_to_local(port=8079, grpc_port=50050)`.

## Local adaptations

The lab notebook is unchanged except for what the hosted environment supplied:

- `utils.py`, `flask_app.py`, and `weaviate_server.py` live in this folder, as they do beside the lab notebook. They are this lesson's helpers. The Module 4 copies under `10_RAG` are separate: that `utils` package has no `make_url` or `restart_kernel`, and that `flask_app` loads local BGE models.
- `utils.make_url()` prints a Coursera URL when `WORKSPACE_ID` is set. Otherwise it prints `http://localhost:6006/`.
- `utils.generate_with_single_input` and `utils.generate_embedding` call `get_proxy_url()` instead of `https://proxy.dlai.link/coursera_proxy/together`.
- `utils.restart_kernel()` calls `os._exit` so Jupyter can build a new `TracerProvider`. A script cannot restart itself, so those calls are omitted and the next section calls `register()` again. The lab itself notes that "Overriding of current TracerProvider is not allowed" does not stop the notebook.
- The second toy trace raises `ValueError` on purpose. The notebook shows that error and continues to the next cell. The script catches it so Phoenix still runs.
- The OpenAI client uses `get_proxy_url()`, `get_together_key()`, and `get_proxy_headers()` from this folder's `utils.py`. The model name and the prompt are the lab's.
- Section 4 stops on a `SystemExit` before `import flask_app` and `import weaviate_server`. Those imports are the lab's: `flask_app` starts the server, and `weaviate_server` starts embedded Weaviate.
