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

# Flask serves the HTTP contract Weaviate calls; utils loads the embedding
# model and embeds text for the /vectors route.
import json
import logging
import os
import socket
import threading
import time

import requests
from flask import Flask, jsonify, request

from utils import generate_embedding, get_embedding_model

# Model names and the listen address can be overridden with environment
# variables. APP_ID is returned by /meta so callers can tell this app apart
# from some other process occupying the same port.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5"
)
RERANKER_MODEL_NAME = os.environ.get(
    "RERANKER_MODEL_NAME", "BAAI/bge-reranker-base"
)

HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
PORT = int(os.environ.get("FLASK_PORT", "5000"))
APP_ID = "rag-course-flask-app"

# One Flask app instance; quiet Werkzeug request logging so lab output stays
# readable. The lock around reranker.predict prevents concurrent requests
# from sharing the model at once.
app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)

_reranker_lock = threading.Lock()


# Resolve the cross-encoder reranker in priority order: explicit model path,
# a local <MODELS>/<model> directory, a cache folder from MODEL_M3, or the
# default Hugging Face cache. Returns a CrossEncoder whose predict() takes
# [query, document] pairs and returns relevance scores.
def _load_reranker():
    """Load the cross-encoder, honouring a local model/cache path if present."""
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


# model.predict may return a scalar, a 1-element array/list, or a numpy
# scalar. Normalize all of those to one Python float for JSON.
def _as_float(score):
    if isinstance(score, (list, tuple)):
        score = score[0]
    return float(score)


# Weaviate may POST JSON without a Content-Type header, so force parsing and
# fall back to reading the raw body as JSON if request.get_json() found
# nothing. Returns a dict (empty if the body is empty).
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

# In the enabled version these two names hold the loaded embedding and
# reranker models; in the study copy they stay None so the routes below can
# reply 503 without downloading anything.
embedding_model = None
reranker = None


# Health endpoints Weaviate polls before sending vector/rerank requests. An
# empty body with status 204 means ready and alive.
@app.route("/.well-known/ready", methods=["GET"])
@app.route("/.well-known/live", methods=["GET"])
def readiness_check():
    return "", 204


# /meta describes the inference contract to Weaviate: model names, module
# type, and this app's id. Returns a JSON object.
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


# /vectors accepts {"text": "..."} and returns that text's embedding vector.
# The response includes both "dim" and "dims" for older/newer Weaviate clients;
# generate_embedding returns a plain list of floats. Errors return JSON messages
# with 400 (missing text) or 500 (model failure).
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


# /rerank scores each document against the query with the cross-encoder. The
# modern contract sends {"query", "documents"} and receives a "scores" list of
# {document, score}; an older contract sends {"query", "property"} and receives
# one {query, property, score}. predict returns raw scores, normalized through
# _as_float. The lock serializes model calls because one model instance is shared.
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


# Port and process checks used before starting the background server.
# _port_is_open tries a TCP connection; _is_our_server asks /meta whether the
# process on the port is this app (ignoring environment HTTP proxies so the
# check always hits localhost directly).
def _port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((HOST, port)) == 0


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


# Flask entry point run inside the background thread. Threaded mode lets
# vector and rerank requests overlap; the reloader is off because this is an
# imported helper, not a development server launched from the CLI.
def _run():
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)


# start_inference_server is the function an enabled flask_app.py calls at
# import time. It returns immediately if this app is already answering, raises
# if another process owns the port, otherwise starts a daemon thread and waits
# up to timeout seconds for /meta to identify this app. Returns None on success.
def start_inference_server(timeout: float = 30.0):
    """Start the server in a daemon thread if it is not already running."""
    if _is_our_server(PORT):
        return

    if _port_is_open(PORT):
        raise RuntimeError(
            f"Port {PORT} is already in use by another service. "
            "Stop it or set FLASK_PORT to a free port."
        )

    thread = threading.Thread(target=_run, name="flask-inference", daemon=True)
    thread.start()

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

raise SystemExit(
    "flask_app.py is disabled in this study copy so that importing it does not "
    "download the BGE models. See the comments in this file to enable labs 04, "
    "05, the module 4 chatbot assignment, and section 4 of the tracing lab."
)
