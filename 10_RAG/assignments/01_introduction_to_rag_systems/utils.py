# Study-copy helpers for Assignment 1: Introduction to RAG Systems.
# Adapted from the course notebook helpers for this local repo:
# - data files are resolved relative to this folder
# - Together calls use TOGETHER_BASE_URL (default https://api.together.xyz/)
# - the embedding model is loaded lazily so importing this file causes no download

# Shared helper module for the lesson script and its unittests. It centralizes
# dataset loading, embedding-based retrieval, the Together LLM request, and the
# notebook widget so the lesson file can focus on the RAG flow.

# Core imports: joblib loads saved embeddings, numpy does vector math, pandas
# reads the CSV, requests and Together call the LLM API, and dateutil parses
# date strings from the dataset.
import json
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from dateutil import parser
from together import Together

# Prefer scikit-learn's optimized cosine_similarity; if importing it fails, the
# pure-numpy fallback defined below is used instead.
try:
    from sklearn.metrics.pairwise import cosine_similarity as _sk_cosine_similarity
except Exception:  # pragma: no cover - scikit-learn is in requirements.txt
    _sk_cosine_similarity = None

# FOLDER anchors relative data files to this helper's directory. The embedding
# model name can be overridden by environment, and _embedding_model caches the
# loaded SentenceTransformer so repeated queries do not reload or redownload it.
FOLDER = Path(__file__).resolve().parent
EMBEDDING_MODEL_NAME = os.environ.get("EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5")
_embedding_model = None


# Load the BGE sentence-transformer on first use and reuse it afterwards.
# Model resolution checks EMBEDDING_MODEL_PATH first, then a local candidate
# under MODELS, then a cache folder (MODEL_M3 or MODELS), and finally falls
# back to loading by model name from the normal Hugging Face cache.
def get_embedding_model():
    """Load the BGE query encoder once, honouring local cache paths."""
    global _embedding_model
    if _embedding_model is not None:
        return _embedding_model

    from sentence_transformers import SentenceTransformer

    model_path = os.environ.get("EMBEDDING_MODEL_PATH")
    models_root = os.environ.get("MODELS")
    cache_folder = os.environ.get("MODEL_M3") or models_root

    if not model_path and models_root:
        local_candidate = os.path.join(models_root, EMBEDDING_MODEL_NAME)
        if os.path.isdir(local_candidate):
            model_path = local_candidate

    if model_path:
        _embedding_model = SentenceTransformer(model_path)
    elif cache_folder:
        _embedding_model = SentenceTransformer(
            EMBEDDING_MODEL_NAME, cache_folder=cache_folder
        )
    else:
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _embedding_model


# Resolve Together API connection details from environment variables. The
# course lab points TOGETHER_BASE_URL at its proxy; locally it defaults to the
# public Together endpoint, and the key/header may be empty for a proxy.
def get_proxy_url():
    """Together base URL. The course lab uses its Coursera proxy."""
    return os.environ.get("TOGETHER_BASE_URL", "https://api.together.xyz/")


def get_proxy_headers():
    return {"Authorization": os.environ.get("TOGETHER_API_KEY", "")}


def get_together_key():
    return os.environ.get("TOGETHER_API_KEY", "")


# pprint displays Python data structures as indented JSON, used by lessons to
# show record dicts and retrieval results in a readable form.
def pprint(*args, **kwargs):
    print(json.dumps(*args, indent=2))


# format_date normalizes CSV date strings to YYYY-MM-DD.
def format_date(date_string):
    date_object = parser.parse(date_string)
    return date_object.strftime("%Y-%m-%d")


# Resolve a data filename against this helper's folder when the path is not
# absolute and does not already exist from the current working directory.
def _resolve_data_path(path):
    path = Path(path)
    if path.is_absolute() or path.exists():
        return path
    candidate = FOLDER / path
    return candidate if candidate.exists() else path


# read_dataframe loads the CSV, normalizes both date columns with format_date,
# and returns a list of row dicts (records) instead of a DataFrame.
def read_dataframe(path):
    df = pd.read_csv(_resolve_data_path(path))
    df["published_at"] = df["published_at"].apply(format_date)
    df["updated_at"] = df["updated_at"].apply(format_date)
    return df.to_dict(orient="records")


# concatenate_fields joins the chosen text fields of each row with spaces,
# strips surrounding whitespace, and truncates to 493 characters; this builds
# compact searchable text from sparse document records.
def concatenate_fields(dataset, fields):
    concatenated_data = []
    for data in dataset:
        text = ""
        for field in fields:
            context = data.get(field, "")
            if context:
                text += f"{context} "
        concatenated_data.append(text.strip()[:493])
    return concatenated_data


# Load shared news rows and precomputed document embeddings once at import
# time. Their row order must match: cosine similarity scores align index-wise
# with NEWS_DATA entries.
NEWS_DATA = read_dataframe("news_data_dedup.csv")
EMBEDDINGS = joblib.load(FOLDER / "embeddings.joblib")


# cosine_similarity scores one query vector against a single vector or a stack
# of vectors, returning a 1-D array aligned with the candidate rows so callers
# can sort scores and map positions back to documents.
def cosine_similarity(v1, array_of_vectors):
    """Cosine similarity between one vector and a vector or matrix of vectors."""
    v1 = np.asarray(v1)
    if len(np.shape(array_of_vectors)) == 1:
        array_of_vectors = [array_of_vectors]
    if _sk_cosine_similarity is not None:
        # Reshape v1 into one row so sklearn can broadcast it against the
        # candidate matrix, then keep the score array for those rows.
        v1_2d = v1.reshape(1, -1)
        if np.ndim(array_of_vectors) == 2:
            return _sk_cosine_similarity(v1_2d, array_of_vectors)[0]
        return _sk_cosine_similarity(v1_2d, np.asarray(array_of_vectors))[0]

    # Fallback: compute normalized dot products manually for each vector.
    similarities = []
    for v2 in array_of_vectors:
        v2 = np.asarray(v2)
        similarities.append(
            float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))
        )
    return np.asarray(similarities)


# retrieve is the embedding retriever used by get_relevant_data: it encodes the
# query with the shared model, scores it against every EMBEDDINGS row, and
# returns the indices of the top_k highest scores. argsort on negated scores
# sorts best first without changing the score array itself.
def retrieve(query, top_k=5):
    query_embedding = get_embedding_model().encode(query)
    similarity_scores = cosine_similarity(query_embedding, EMBEDDINGS)
    similarity_indices = np.argsort(-similarity_scores)
    return similarity_indices[:top_k]


# generate_with_single_input sends one prompt as a single assistant message to
# Together's chat completions API and normalizes the response into a small dict
# with "role" and "content" (plus "total_tokens" when usage is included). If no
# API key is configured, it posts to the configured proxy URL directly; when a
# key exists, it uses the Together SDK client.
def generate_with_single_input(
    prompt: str,
    role: str = "assistant",
    top_p: float = None,
    temperature: float = None,
    max_tokens: int = 500,
    model: str = "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo",
    together_api_key=None,
    **kwargs,
):
    # Build the request body; optional sampling settings are included only
    # when provided so the API defaults apply otherwise.
    payload = {
        "model": model,
        "messages": [{"role": role, "content": prompt}],
        "max_tokens": max_tokens,
        **kwargs,
    }
    if top_p is not None:
        payload["top_p"] = top_p
    if temperature is not None:
        payload["temperature"] = temperature

    # Without an explicit key or TOGETHER_API_KEY, call the proxy endpoint over
    # HTTP; otherwise use the official Together SDK and convert its response to
    # a plain dict with model_dump().
    if (not together_api_key) and ("TOGETHER_API_KEY" not in os.environ):
        url = os.path.join(get_proxy_url(), "v1/chat/completions")
        response = requests.post(
            url, json=payload, headers=get_proxy_headers(), verify=False
        )
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        json_dict = json.loads(response.text)
    else:
        if together_api_key is None:
            together_api_key = os.environ["TOGETHER_API_KEY"]
        client = Together(api_key=together_api_key)
        json_dict = client.chat.completions.create(**payload).model_dump()
        role_value = json_dict["choices"][-1]["message"]["role"]
        json_dict["choices"][-1]["message"]["role"] = getattr(
            role_value, "name", role_value
        ).lower()

    # Collapse the last chat choice's message into the {"role", "content"}
    # shape lessons expect; enum roles are converted to lowercase names.
    try:
        message = json_dict["choices"][-1]["message"]
        output_dict = {
            "role": message["role"],
            "content": message["content"],
        }
        if "usage" in json_dict:
            output_dict["total_tokens"] = json_dict["usage"]["total_tokens"]
        return output_dict
    except Exception as e:
        raise Exception(
            f"Failed to get correct output dict. Please try again. Error: {e}"
        )


# Notebook-only widget helpers, imported after the core functions so the rest
# of the module works without using them.
import ipywidgets as widgets
from IPython.display import Markdown, display


# display_widget builds an interactive panel with a query box, an optional
# custom prompt template, and a Top K slider. Clicking the button runs
# llm_call_func twice, with RAG enabled and disabled, and renders both Markdown
# responses side by side in separate Output widgets.
def display_widget(llm_call_func):
    # The click handler reads the widget values, clears stale panes, makes the
    # two RAG/no-RAG calls, and writes each response into its output pane.
    def on_button_click(b):
        output1.clear_output()
        output2.clear_output()
        status_output.clear_output()
        status_output.append_stdout("Generating...\n")
        query = query_input.value
        top_k = slider.value
        prompt = prompt_input.value.strip() if prompt_input.value.strip() else None
        response1 = llm_call_func(query, use_rag=True, top_k=top_k, prompt=prompt)
        response2 = llm_call_func(query, use_rag=False, top_k=top_k, prompt=prompt)
        with output1:
            display(Markdown(response1))
        with output2:
            display(Markdown(response2))
        status_output.clear_output()

    query_input = widgets.Text(
        description="Query:",
        placeholder="Type your query here",
        layout=widgets.Layout(width="100%"),
    )
    # The optional prompt template must contain {query} and {documents}; blank
    # falls back to the default prompt inside generate_final_prompt.
    prompt_input = widgets.Textarea(
        description="Augmented prompt layout:",
        placeholder=(
            "Type your prompt layout here, don't forget to add {query} and "
            "{documents} where you want them to be placed! Leaving this blank "
            "will default to the prompt in generate_final_prompt."
        ),
        layout=widgets.Layout(width="100%", height="100px"),
        style={"description_width": "initial"},
    )
    slider = widgets.IntSlider(
        value=5,
        min=1,
        max=20,
        step=1,
        description="Top K:",
        style={"description_width": "initial"},
    )
    output1 = widgets.Output(layout={"border": "1px solid #ccc", "width": "45%"})
    output2 = widgets.Output(layout={"border": "1px solid #ccc", "width": "45%"})
    status_output = widgets.Output()
    submit_button = widgets.Button(
        description="Get Responses",
        style={"button_color": "#f0f0f0", "font_color": "black"},
    )
    # Register the button callback and display the inputs and output layout.
    submit_button.on_click(on_button_click)
    label1 = widgets.Label(
        value="With RAG", layout={"width": "45%", "text_align": "center"}
    )
    label2 = widgets.Label(
        value="Without RAG", layout={"width": "45%", "text_align": "center"}
    )

    display(query_input, prompt_input, slider, submit_button, status_output)
    hbox_labels = widgets.HBox(
        [label1, label2], layout={"justify_content": "space-between"}
    )
    hbox_outputs = widgets.HBox(
        [output1, output2], layout={"justify_content": "space-between"}
    )
    for output in (output1, output2):
        output.layout.margin = "5px"
        output.layout.height = "300px"
        output.layout.padding = "10px"
        output.layout.overflow = "auto"
    display(hbox_labels)
    display(hbox_outputs)
