# Study-copy helpers for Assignment 3: Building RAG Systems with a Vector Database.
# Adapted from the course notebook helpers for this local repo:
# - Together calls use TOGETHER_BASE_URL (default https://api.together.xyz/)
# - the embedding model is loaded lazily so importing this file causes no download

import json
import os
import re
import sys
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from typing import Dict, List, Union

import requests
from together import Together

# EMBEDDING_MODEL_NAME identifies the sentence-transformers model used by the
# local vectorizer. _embedding_model caches the loaded model across calls so
# repeated embeddings do not reload weights.
EMBEDDING_MODEL_NAME = os.environ.get("EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5")
_embedding_model = None


# Together API and proxy settings read from the environment lazily, so callers
# can configure them after importing this helper module.
def get_proxy_url():
    return os.environ.get("TOGETHER_BASE_URL", "https://api.together.xyz/")


# get_proxy_headers builds the Authorization header sent to the proxy endpoint.
def get_proxy_headers():
    return {"Authorization": os.environ.get("TOGETHER_API_KEY", "")}


# get_together_key is a tiny accessor for the Together API key environment var.
def get_together_key():
    return os.environ.get("TOGETHER_API_KEY", "")


# get_embedding_model loads the SentenceTransformer exactly once and stores it
# in _embedding_model. It checks env vars for an explicit model path, a models
# directory containing the model, or a cache folder before falling back to the
# model name (which may trigger a download).
def get_embedding_model():
    """Load the BGE inference model once, honouring local cache paths."""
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


# generate_embedding encodes one string into a normalized vector and returns it
# as a plain Python list of floats, which is the shape Weaviate and JSON expect.
def generate_embedding(prompt: str):
    vector = get_embedding_model().encode(prompt, normalize_embeddings=True)
    return vector.tolist()


# generate_with_single_input wraps a single user message into a chat completion
# request. If no Together key is configured it posts to the proxy URL directly;
# otherwise it uses the Together client. Both paths are normalized into the same
# {"role": ..., "content": ...} dict, with total_tokens added when present.
def generate_with_single_input(
    prompt: str,
    role: str = "user",
    top_p: float = None,
    temperature: float = None,
    max_tokens: int = 500,
    model: str = "meta-llama/Llama-3.2-3B-Instruct-Turbo",
    together_api_key=None,
    **kwargs,
):
    # Build the request payload with the single prompt as the only message.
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

    if (not together_api_key) and ("TOGETHER_API_KEY" not in os.environ):
        # Proxy path: requests.post sends JSON and parses the response body
        # manually; a non-OK status becomes an exception with the response text.
        url = os.path.join(get_proxy_url(), "v1/chat/completions")
        response = requests.post(
            url, json=payload, headers=get_proxy_headers(), verify=False
        )
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        json_dict = json.loads(response.text)
    else:
        # Together SDK path: chat.completions.create returns a response object;
        # model_dump() converts it into a plain dict matching the proxy shape.
        if together_api_key is None:
            together_api_key = os.environ["TOGETHER_API_KEY"]
        client = Together(api_key=together_api_key)
        json_dict = client.chat.completions.create(**payload).model_dump()
        role_value = json_dict["choices"][-1]["message"]["role"]
        json_dict["choices"][-1]["message"]["role"] = getattr(
            role_value, "name", role_value
        ).lower()

    # Pull the last choice's message out of the response and return the compact
    # role/content dict that callers like llm_call consume via ["content"].
    try:
        message = json_dict["choices"][-1]["message"]
        output_dict = {"role": message["role"], "content": message["content"]}
        if "usage" in json_dict:
            output_dict["total_tokens"] = json_dict["usage"]["total_tokens"]
        return output_dict
    except Exception as e:
        raise Exception(
            f"Failed to get correct output dict. Please try again. Error: {e}"
        )


# print_object_properties pretty-prints one properties dict or every dict in a
# list. Keys are sorted and long fields (article_content, main_vector, chunk)
# are cut to keep demo output readable.
def print_object_properties(obj: Union[dict, list]) -> None:
    t = ""
    if isinstance(obj, dict):
        keys = list(obj.keys())
        keys.sort()
        for x in keys:
            y = obj[x]
            if x == "article_content":
                t += f"{x}: {y[:100]}...(truncated)\n"
            elif x == "main_vector":
                t += f"{x}: {y[:30]}...(truncated)\n"
            elif x == "chunk":
                t += f"{x}: {y[:100]}...(truncated)\n"
            else:
                t += f"{x}: {y}\n"
    else:
        for item in obj:
            print_object_properties(item)
    print(t)


# print_properties serializes a Weaviate object's .properties as sorted,
# indented JSON for debug output.
def print_properties(item):
    print(json.dumps(item.properties, indent=2, sort_keys=True, default=str))


# suppress_subprocess_output is a context manager that redirects process-level
# stdout/stderr to /dev/null while its body runs, silencing child processes
# (like the embedded Weaviate server) that Flask/Python redirection alone would
# not catch. It restores the original file descriptors in finally.
@contextmanager
def suppress_subprocess_output():
    """Silence stdout/stderr, including the embedded Weaviate child process."""
    sys.stdout.flush()
    sys.stderr.flush()
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    stdout_fd = os.dup(1)
    stderr_fd = os.dup(2)
    try:
        os.dup2(devnull_fd, 1)
        os.dup2(devnull_fd, 2)
        with open(os.devnull, "w") as devnull_stream:
            with redirect_stdout(devnull_stream), redirect_stderr(devnull_stream):
                yield
    finally:
        os.dup2(stdout_fd, 1)
        os.dup2(stderr_fd, 2)
        os.close(stdout_fd)
        os.close(stderr_fd)
        os.close(devnull_fd)


# extract_ports inspects a Weaviate startup error and returns (http_port,
# grpc_port), using labeled matches first and falling back to the first two
# "port N" numbers. Unfound values are returned as None so callers can apply
# their own defaults.
def extract_ports(error_message: str):
    """Best-effort extraction of HTTP and gRPC ports from a Weaviate error."""
    message = str(error_message)
    port_matches = re.findall(r"\bport\b[^\d]{0,10}(\d{2,5})", message, re.IGNORECASE)
    grpc_match = re.search(r"grpc[^\d]{0,20}(\d{2,5})", message, re.IGNORECASE)
    http_match = re.search(r"(?:http|rest)[^\d]{0,20}(\d{2,5})", message, re.IGNORECASE)

    http_port = int(http_match.group(1)) if http_match else None
    grpc_port = int(grpc_match.group(1)) if grpc_match else None

    if http_port is None and port_matches:
        http_port = int(port_matches[0])
    if grpc_port is None and len(port_matches) > 1:
        grpc_port = int(port_matches[1])

    return http_port, grpc_port


# ipywidgets and IPython are imported here (after the helpers) because this UI
# is only used in a notebook kernel, not by the grading tests.
import ipywidgets as widgets
from IPython.display import Markdown, display


# display_widget builds an ipywidgets form that runs llm_call against all five
# retrieval variants for one query. The button handler clears the output areas,
# calls llm_call for each variant with the right retriever and rerank settings,
# and displays the returned Markdown in the corresponding panel.
def display_widget(
    llm_call_func,
    semantic_search_retrieve,
    bm25_retrieve,
    hybrid_retrieve,
    semantic_search_with_reranking,
):
    def on_button_click(b):
        query = query_input.value
        top_k = slider.value
        rerank_property = rerank_property_dropdown.value
        for output in [output1, output2, output3, output4, output5]:
            output.clear_output()
        status_output.clear_output()
        status_output.append_stdout("Generating...\n")
        # Each tuple pairs an output pane with its llm_call arguments. The
        # extra values select reranking for the fourth pane; the fifth sets
        # use_rag=False so the model answers without retrieved context.
        retrievals = [
            (output1, llm_call_func, query, semantic_search_retrieve, True),
            (output4, llm_call_func, query, semantic_search_with_reranking, True, True, rerank_property),
            (output2, llm_call_func, query, bm25_retrieve, True),
            (output3, llm_call_func, query, hybrid_retrieve, True),
            (output5, llm_call_func, query, None, False),
        ]
        for output, func, query, retriever, use_rag, *extra_info in retrievals:
            use_rerank = extra_info[0] if len(extra_info) > 0 else False
            rr_property = extra_info[1] if use_rerank else None
            response = func(
                query=query,
                top_k=top_k,
                use_rag=use_rag,
                retrieve_function=retriever,
                use_rerank=use_rerank,
                rerank_property=rr_property,
            )
            with output:
                display(Markdown(response))
        status_output.clear_output()

    # Build the input controls: editable query text, top-k slider, and the
    # rerank property dropdown (the same property names stored in Weaviate).
    query_input = widgets.Text(
        description="",
        value=(
            "Tell me about United States and Brazil's relationship over the "
            "course of 2024. Provide links for the resources you use in the answer."
        ),
        placeholder="Type your query here",
        layout=widgets.Layout(width="70%"),
    )
    query_label = widgets.Label(
        value="Query:", layout=widgets.Layout(width="10%", align="center")
    )
    query_box = widgets.HBox(
        [query_label, query_input], layout=widgets.Layout(align_items="center")
    )
    slider = widgets.IntSlider(
        value=5,
        min=1,
        max=20,
        step=1,
        description="Top K:",
        style={"description_width": "initial"},
    )
    rerank_property_dropdown = widgets.Dropdown(
        options=["title", "chunk"],
        value="title",
        description="Rerank Property:",
        style={"description_width": "initial"},
    )
    # One output widget per variant plus a shared status area, styled as boxes.
    output_style = {"border": "1px solid #ccc", "width": "100%"}
    output1 = widgets.Output(layout=output_style)
    output2 = widgets.Output(layout=output_style)
    output3 = widgets.Output(layout=output_style)
    output4 = widgets.Output(layout=output_style)
    output5 = widgets.Output(layout=output_style)
    status_output = widgets.Output()
    submit_button = widgets.Button(
        description="Get Responses",
        style={"button_color": "#eee", "font_color": "black"},
    )
    submit_button.on_click(on_button_click)
    # Labels name each panel, and the VBox/HBox layout groups the five results
    # into two rows beneath the controls.
    label1 = widgets.Label(value="Semantic Search")
    label2 = widgets.Label(value="BM25 Search")
    label3 = widgets.Label(value="Hybrid Search")
    label4 = widgets.Label(value="Semantic Search with Reranking")
    label5 = widgets.Label(value="Without RAG")
    display(query_box, slider, rerank_property_dropdown, submit_button, status_output)
    vbox1 = widgets.VBox([label1, output1], layout={"width": "30%"})
    vbox2 = widgets.VBox([label2, output2], layout={"width": "30%"})
    vbox3 = widgets.VBox([label3, output3], layout={"width": "30%"})
    vbox4 = widgets.VBox([label4, output4], layout={"width": "30%"})
    vbox5 = widgets.VBox([label5, output5], layout={"width": "30%"})
    hbox_outputs1 = widgets.HBox(
        [vbox1, vbox4, vbox2], layout={"justify_content": "space-between"}
    )
    hbox_outputs2 = widgets.HBox(
        [vbox3, vbox5], layout={"justify_content": "space-between"}
    )
    # Give every output box a fixed scrollable height, then render both rows.
    for output in (output1, output2, output3, output4, output5):
        output.layout.margin = "5px"
        output.layout.height = "300px"
        output.layout.padding = "10px"
        output.layout.overflow = "auto"
    display(hbox_outputs1)
    display(hbox_outputs2)
