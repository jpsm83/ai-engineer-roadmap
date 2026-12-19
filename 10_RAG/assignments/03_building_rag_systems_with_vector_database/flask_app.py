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

# Model names and network settings are environment-overridable so a local
# setup can point at cached weights or another port. These values are reported
# by /meta and used by the startup helpers below.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5"
)
RERANKER_MODEL_NAME = os.environ.get(
    "RERANKER_MODEL_NAME", "BAAI/bge-reranker-base"
)

HOST = os.environ.get("FLASK_HOST", "127.0.0.1")
PORT = int(os.environ.get("FLASK_PORT", "5000"))
APP_ID = "rag-course-flask-app"

# app is the Flask WSGI object whose routes handle Weaviate's HTTP calls.
# Quieting werkzeug keeps request logs from flooding the notebook output.
app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)

# The reranker model is not thread-safe for concurrent requests, so routes
# serialize calls to predict() with this lock.
_reranker_lock = threading.Lock()


# _load_reranker constructs the sentence-transformers CrossEncoder once.
# It prefers an explicit model path, then a local directory under MODELS, then
# a cache folder, and finally lets the library resolve/download the model name.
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


def _as_float(score):
    # CrossEncoder.predict can return a scalar per pair wrapped in an array or
    # list; unwrap the first element and convert to a plain Python float so it
    # can be JSON-serialized in a response.
    if isinstance(score, (list, tuple)):
        score = score[0]
    return float(score)


def _payload():
    """Read JSON even when the client (Weaviate) sends no Content-Type."""
    # get_json parses the request body as JSON; if that fails because headers
    # are missing, fall back to loading the raw request bytes directly.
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

# The course version eager-loads the models above. Here both handles stay None,
# and the /vectors and /rerank routes return 503 until loading is enabled.
embedding_model = None
reranker = None


# Both GET routes are health checks Weaviate polls before sending inference
# requests. A 204 with an empty body means the server is ready.
@app.route("/.well-known/ready", methods=["GET"])
@app.route("/.well-known/live", methods=["GET"])
def readiness_check():
    return "", 204


# GET /meta reports the configured model names and service type; the startup
# helpers also use the "app" field to recognize their own server.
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


# POST /vectors is the text2vec-transformers inference endpoint. It reads the
# submitted text, encodes it into a normalized embedding, and returns the
# vector along with its dimension under both "dim" and "dims" keys so different
# Weaviate clients can read the response shape they expect.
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


# POST /rerank scores candidate documents against a query with the reranker.
# The newer payload shape sends "documents": score each query-document pair,
# then return a list of {"document", "score"} entries in input order.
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
            # CrossEncoder.predict takes [query, document] pairs and returns
            # one relevance score per pair; run under the lock and normalize
            # numpy/list results to plain floats before jsonify.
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
        # Here the payload carries one "property" string and the response
        # returns a single numeric score instead of a list.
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


# _port_is_open probes whether anything already accepts TCP connections on the
# configured port; the timeout keeps the check responsive.
def _port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((HOST, port)) == 0


# _is_our_server asks GET /meta and checks the returned app id, distinguishing
# a previous instance of this app from some unrelated service on the port.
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


# _run is the target for the background thread: Flask serves requests forever
# using the configured host and port without the debugger or reloader.
def _run():
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)


# start_inference_server returns immediately if our server is already up, raises
# if another service occupies the port, otherwise starts a daemon thread and
# polls readiness until the timeout expires.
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

# Importing this file normally starts the server, but in this study copy the
# guard aborts the import before any model download or server startup happens.
raise SystemExit(
    "flask_app.py is disabled in this study copy so that importing it does not "
    "download the BGE models. See the comments in this file to enable labs 04, "
    "05, the module 4 chatbot assignment, and section 4 of the tracing lab."
)
