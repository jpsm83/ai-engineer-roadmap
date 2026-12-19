"""
Local replacement for the inference server used by the course's Weaviate labs.

The DeepLearning.AI environment starts this Flask app for you. It exposes the
endpoints that Weaviate's ``text2vec-transformers`` and
``reranker-transformers`` modules call:

    POST /vectors  -> embeddings from BAAI/bge-base-en-v1.5
    POST /rerank   -> scores from BAAI/bge-reranker-base
    GET  /meta     -> model information
    GET  /.well-known/ready, /.well-known/live -> health checks

In the course environment, importing this module loads the models and starts
the server in a background thread on 127.0.0.1:5000, which is what the
notebooks rely on when they do ``import flask_app``.

Study copy: the model downloads and server autostart are commented out so that
running the labs cannot accidentally fetch the large model files. See the
commented blocks in this file to enable labs 04, 05, the module 4 chatbot
assignment, and section 4 of the tracing lab.
"""

import json
import logging
import os
import socket
import threading
import time

import requests
from flask import Flask, jsonify, request

from utils import generate_embedding, get_embedding_model

# Model names and bind address come from env vars so the same app can run
# against local model folders/cache or a different port.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5"
)
RERANKER_MODEL_NAME = os.environ.get(
    "RERANKER_MODEL_NAME", "BAAI/bge-reranker-base"
)

HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
PORT = int(os.environ.get("FLASK_PORT", "5000"))
APP_ID = "rag-course-flask-app"

# Flask app instance that the @app.route decorators below attach endpoints to.
app = Flask(__name__)
# Keep request logs quiet so the notebook output stays readable.
logging.getLogger("werkzeug").setLevel(logging.ERROR)

# CrossEncoder.predict is shared across requests, so serialize calls with a lock.
_reranker_lock = threading.Lock()


# CrossEncoder scores (query, document) pairs; resolve a local model path or
# cache first, then let sentence-transformers download/use the model name.
def _load_reranker():
    """Load the cross-encoder, honouring a local model/cache path if present."""
    # Imported inside the function so importing this file does not need the
    # sentence-transformers stack unless the reranker is actually loaded.
    from sentence_transformers import CrossEncoder

    model_path = os.environ.get("RERANKER_MODEL_PATH")
    if model_path:
        return CrossEncoder(model_path)

    models_root = os.environ.get("MODELS")
    if models_root:
        local_candidate = os.path.join(models_root, RERANKER_MODEL_NAME)
        if os.path.isdir(local_candidate):
            return CrossEncoder(local_candidate)

    cache_folder = os.environ.get("MODEL_M3")
    if cache_folder:
        return CrossEncoder(RERANKER_MODEL_NAME, cache_folder=cache_folder)

    return CrossEncoder(RERANKER_MODEL_NAME)


# Normalize a reranker prediction, which may come back as a one-element array.
def _as_float(score):
    if isinstance(score, (list, tuple)):
        score = score[0]
    return float(score)


# Read the JSON body even when the caller (Weaviate) omits Content-Type.
def _payload():
    """Read JSON even when the client (Weaviate) sends no Content-Type."""
    data = request.get_json(force=True, silent=True)
    if data is None:
        raw = request.get_data()
        data = json.loads(raw) if raw else {}
    return data


# ---------------------------------------------------------------------------
# Study copy: model loading is disabled to keep this repository light.
# To run labs 04, 05, the module 4 chatbot assignment, and section 4 of the
# tracing lab later, uncomment the two lines below and remove the SystemExit
# guard at the bottom of this file.
# ---------------------------------------------------------------------------
# Load once at import time, mirroring the course environment.
# embedding_model = get_embedding_model()
# reranker = _load_reranker()

# Placeholder model handles in the study copy: leaving these as None makes the
# vector and rerank endpoints return 503 instead of downloading models.
embedding_model = None
reranker = None


# Weaviate polls these endpoints to know the inference server is ready.
@app.route("/.well-known/ready", methods=["GET"])
@app.route("/.well-known/live", methods=["GET"])
def readiness_check():
    return "", 204


# Model metadata endpoint: Weaviate and _is_our_server use it to identify us.
@app.route("/meta", methods=["GET"])
def meta():
    return jsonify(
        {
            "app": APP_ID,
            "model": EMBEDDING_MODEL_NAME,
            "type": "text2vec-transformers",
            "reranker": RERANKER_MODEL_NAME,
        }
    )


# Embedding endpoint: Weaviate posts {"text": ...} and expects "vector" plus
# the dimension under both "dim" and the plural "dims" that newer clients read.
@app.route("/vectors", methods=["POST"])
@app.route("/vectors/", methods=["POST"])
def vectorize():
    if embedding_model is None:
        return jsonify(
            {"error": "Model loading is disabled in this study copy."}
        ), 503

    try:
        payload = _payload()
        text = payload.get("text", "")
        if not text:
            return jsonify({"error": "No text provided"}), 400

        vector = generate_embedding(text)
        return jsonify(
            {
                "text": text,
                "vector": vector,
                "dim": len(vector),
                # The current Weaviate client reads the plural key.
                "dims": len(vector),
            }
        )
    except Exception as exc:  # pragma: no cover - surfaced to Weaviate
        app.logger.exception("Failed to vectorize text")
        return jsonify({"error": str(exc)}), 500


# Reranking endpoint: Weaviate sends a query and candidate documents, and the
# CrossEncoder returns one relevance score per pair.
@app.route("/rerank", methods=["POST"])
def rerank():
    if reranker is None:
        return jsonify(
            {"error": "Model loading is disabled in this study copy."}
        ), 503

    try:
        payload = _payload()
        query = payload.get("query", "")
        documents = payload.get("documents")

        # Current client shape: score every query/document pair in one batch.
        if documents is not None:
            pairs = [[query, document] for document in documents]
            with _reranker_lock:
                raw_scores = reranker.predict(pairs)
            if hasattr(raw_scores, "tolist"):
                raw_scores = raw_scores.tolist()
            scores = [_as_float(score) for score in raw_scores]
            return jsonify(
                {
                    "query": query,
                    "scores": [
                        {"document": document, "score": score}
                        for document, score in zip(documents, scores)
                    ],
                }
            )

        # Single property/document score, used by older reranker versions.
        prop = payload.get("property", "")
        with _reranker_lock:
            raw_score = reranker.predict([[query, prop]])
        if hasattr(raw_score, "tolist"):
            raw_score = raw_score.tolist()
        score = _as_float(raw_score[0])
        return jsonify({"query": query, "property": prop, "score": score})
    except Exception as exc:  # pragma: no cover - surfaced to Weaviate
        app.logger.exception("Failed to rerank documents")
        return jsonify({"error": str(exc)}), 500


# Probe whether anything is listening on the configured port.
def _port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((HOST, port)) == 0


# Check whether the listener on the port is this inference app (matching APP_ID)
# so startup does not treat an unrelated service as its own server.
def _is_our_server(port: int) -> bool:
    try:
        response = requests.get(
            f"http://{HOST}:{port}/meta",
            timeout=1,
            # Never route the local readiness check through an HTTP proxy.
            proxies={"http": None, "https": None},
        )
        return response.ok and response.json().get("app") == APP_ID
    except Exception:
        return False


# Flask entry point used by the background thread.
def _run():
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)


# Start the Flask app in a daemon thread if needed, then poll /meta until it is
# ready (or fail after the timeout). The notebooks rely on this side effect.
def start_inference_server(timeout: float = 30.0):
    """Start the server in a daemon thread if it is not already running."""
    # An earlier import or run may already have started this same app.
    if _is_our_server(PORT):
        return

    # A different process on the port would confuse Weaviate; fail clearly.
    if _port_is_open(PORT):
        raise RuntimeError(
            f"Port {PORT} is already in use by another service. "
            "Stop it or set FLASK_PORT to a free port."
        )

    thread = threading.Thread(target=_run, name="flask-inference", daemon=True)
    thread.start()

    # Poll the meta endpoint until the server answers or the deadline passes.
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _is_our_server(PORT):
            return
        time.sleep(0.1)

    raise RuntimeError(
        f"The inference server did not become ready on http://{HOST}:{PORT} "
        f"within {timeout:.0f}s."
    )


# Study copy: server autostart is disabled together with the model downloads.
# To run labs 04, 05, the module 4 chatbot assignment, and section 4 of the
# tracing lab later, uncomment the two blocks below and remove the SystemExit
# guard.
# if __name__ != "__main__":
#     start_inference_server()

# if __name__ == "__main__":
#     _run()

# Importing this study copy stops here so the notebook run cannot proceed
# without explicitly enabling the server and model loading above.
raise SystemExit(
    "flask_app.py is disabled in this study copy so that importing it does not "
    "download the BGE models. See the comments in this file to enable labs 04, "
    "05, the module 4 chatbot assignment, and section 4 of the tracing lab."
)
