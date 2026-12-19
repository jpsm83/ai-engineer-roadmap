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

# Standard-library pieces: json for request/response bodies, logging to quiet Werkzeug, os for
# environment configuration, socket/threading/time to manage and probe the background server.
import json
import logging
import os
import socket
import threading
import time

# requests sends the local /meta probe; Flask provides routing, request parsing, and JSON responses.
import requests
from flask import Flask, jsonify, request

# Utils supplies the embedding function and lazy model loader the /vectors endpoint uses.
from utils import generate_embedding, get_embedding_model

# Model names can be overridden by environment variables; the defaults match the course's BGE
# embedding and reranker models. HOST/PORT define the local HTTP address Weaviate calls, and
# APP_ID identifies this server in /meta so probes can tell it apart from another service.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5"
)
RERANKER_MODEL_NAME = os.environ.get(
    "RERANKER_MODEL_NAME", "BAAI/bge-reranker-base"
)

HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
PORT = int(os.environ.get("FLASK_PORT", "5000"))
APP_ID = "rag-course-flask-app"

# The Flask app object registers the routes below; Werkzeug's request logger is muted.
app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)

# serialize CrossEncoder.predict calls because the underlying model is not safe for concurrent use.
_reranker_lock = threading.Lock()


# _load_reranker resolves the reranker weights from the first available source: an explicit
# RERANKER_MODEL_PATH, a local <MODELS>/<name> directory, a cache folder, or the default HF cache.
# CrossEncoder.predict then scores [query, document] pairs for the /rerank endpoint.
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


# CrossEncoder.predict may return a scalar, list, tuple, or numpy array depending on batch shape;
# _as_float normalizes one score to a plain float for JSON.
def _as_float(score):
    if isinstance(score, (list, tuple)):
        score = score[0]
    return float(score)


# Weaviate can POST JSON without a Content-Type header; force=True still parses it, and the raw
# body is a fallback when get_json returns None. Every route reads its payload through this helper.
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
# In the course environment this import-time block loads the embedding model and reranker once;
# here the None placeholders below make /vectors and /rerank return 503 without downloading them.
# Load once at import time, mirroring the course environment.
# embedding_model = get_embedding_model()
# reranker = _load_reranker()

embedding_model = None
reranker = None


# Weaviate polls these health endpoints before using the server; 204 with an empty body means
# the inference server is ready and live.
@app.route("/.well-known/ready", methods=["GET"])
@app.route("/.well-known/live", methods=["GET"])
def readiness_check():
    return "", 204


# /meta reports app and model identity; startup probes compare APP_ID from this response.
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


# POST /vectors is the text2vec-transformers endpoint. It reads {"text": ...}, calls
# generate_embedding to get a list of floats, and returns "vector" plus both "dim" and "dims"
# because different Weaviate client versions expect different keys.
@app.route("/vectors", methods=["POST"])
@app.route("/vectors/", methods=["POST"])
def vectorize():
    if embedding_model is None:
        return jsonify(
            {"error": "Model loading is disabled in this study copy."}
        ), 503

    # Parse the request, reject empty text with 400, then embed and wrap the result in JSON.
    # Unexpected errors return 500 with the exception text so Weaviate surfaces a useful failure.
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


# POST /rerank scores how relevant candidate documents are to a query with the CrossEncoder.
# Two request shapes are supported: {"query", "documents": [...]} returns a score per document
# (newer Weaviate client), while {"query", "property"} returns one score (older client).
@app.route("/rerank", methods=["POST"])
def rerank():
    if reranker is None:
        return jsonify(
            {"error": "Model loading is disabled in this study copy."}
        ), 503

    # Batched-documents path: build [query, document] pairs, predict under the lock, normalize
    # any numpy array to Python lists/floats, and return scores in input order.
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
        # Score one [query, property] pair and return a single "score" field.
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


# Small socket probe: connect_ex returns 0 when something is already listening on HOST:port.
def _port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((HOST, port)) == 0


# GET /meta and compare the app ID so a different service on the same port is not mistaken for
# this inference server. Overriding proxies keeps the localhost probe direct.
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


# Flask's development server runs inside the background thread; use_reloader=False and threaded=True
# let it serve requests while the notebook continues.
def _run():
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)


# start_inference_server is idempotent: return if our server already answers, reject a port owned
# by another service, otherwise start a daemon thread and poll /meta until ready or timeout.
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
# In the course environment the first block starts the server when this module is imported by a
# notebook, and the second runs it directly as a script; both are commented out here.
# if __name__ != "__main__":
#     start_inference_server()

# if __name__ == "__main__":
#     _run()

# Fail fast on import in the study copy so labs stop with this explanation instead of silently
# downloading models. Remove this guard together with the disabled loading/startup blocks above.
raise SystemExit(
    "flask_app.py is disabled in this study copy so that importing it does not "
    "download the BGE models. See the comments in this file to enable labs 04, "
    "05, the module 4 chatbot assignment, and section 4 of the tracing lab."
)
