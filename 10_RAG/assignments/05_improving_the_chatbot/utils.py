# Study-copy helpers for Assignment 5: Improving the ChatBot.
# Adapted from the course notebook helpers for this local repo:
# - Together calls use TOGETHER_BASE_URL (default https://api.together.xyz/)
# - embeddings use the local BGE model for the local flask_app inference server
# - the embedding model is loaded lazily so importing this file causes no download

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Union

import joblib
import pandas as pd
import requests
from opentelemetry.trace import Status, StatusCode
from together import Together

FOLDER = Path(__file__).resolve().parent
EMBEDDING_MODEL_NAME = os.environ.get("EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5")
_embedding_model = None


def get_proxy_url():
    return os.environ.get("TOGETHER_BASE_URL", "https://api.together.xyz/")


def get_proxy_headers():
    return {"Authorization": os.environ.get("TOGETHER_API_KEY", "")}


def get_together_key():
    return os.environ.get("TOGETHER_API_KEY", "")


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


def generate_embedding(prompt: str):
    vector = get_embedding_model().encode(prompt, normalize_embeddings=True)
    return vector.tolist()


def make_url(path=None):
    """Print the Phoenix UI URL for Coursera, the learning platform, or local."""
    bold = "\033[1m"
    reset = "\033[0m"
    if path is None:
        path = "/"

    if "WORKSPACE_ID" in os.environ:
        lab_id = os.environ["WORKSPACE_ID"]
        url = f"http://{lab_id}.labs.coursera.org{path}"
    elif "HOSTNAME" in os.environ and "REV_PROXY_BASE_DOMAIN" in os.environ:
        ip = os.environ["HOSTNAME"].split(".")[0][3:]
        port = 6006
        url = os.environ["REV_PROXY_BASE_DOMAIN"].format(ip=ip, port=port) + path
    else:
        url = "http://localhost:6006" + path
        print(f"{bold}Running on local machine - using localhost{reset}")

    print(f"{bold}FOLLOW THIS URL TO OPEN THE UI: {url}{reset}")


def get_phoenix_endpoint():
    """Return the Phoenix collector endpoint used by Phoenix/OpenTelemetry."""
    if "WORKSPACE_ID" in os.environ:
        lab_id = os.environ["WORKSPACE_ID"]
        return f"http://{lab_id}.labs.coursera.org/v1/traces"
    if "HOSTNAME" in os.environ and "REV_PROXY_BASE_DOMAIN" in os.environ:
        ip = os.environ["HOSTNAME"].split(".")[0][3:]
        return (
            os.environ["REV_PROXY_BASE_DOMAIN"].format(ip=ip, port=6006)
            + "/v1/traces"
        )
    return "http://localhost:6006/v1/traces"


def process_and_print_query(
    query, correct_label, response_std, tokens_std, response_simp, tokens_simp
):
    max_tokens = 180
    label_std_colored = (
        "\033[32m" + response_std + "\033[0m"
        if response_std == correct_label
        else "\033[31m" + response_std + "\033[0m"
    )
    tokens_std_colored = (
        "\033[32m" + str(tokens_std) + "\033[0m"
        if tokens_std <= 130
        else "\033[31m" + str(tokens_std) + "\033[0m"
    )
    label_simp_colored = (
        "\033[32m" + response_simp + "\033[0m"
        if response_simp == correct_label
        else "\033[31m" + response_simp + "\033[0m"
    )
    tokens_simp_colored = (
        "\033[32m" + str(tokens_simp) + "\033[0m"
        if tokens_simp <= max_tokens
        else "\033[31m" + str(tokens_simp) + "\033[0m"
    )
    print(f"Query: {query}")
    print(f"  Standard    → Label: {label_std_colored} | Tokens: {tokens_std_colored}")
    print(
        f"  Simplified  → Label: {label_simp_colored} | Tokens: {tokens_simp_colored}\n"
    )


def generate_with_single_input(
    prompt: str,
    role: str = "user",
    top_p: float = None,
    temperature: float = None,
    max_tokens: int = 500,
    model: str = "Qwen/Qwen3.5-9B",
    together_api_key=None,
    **kwargs,
):
    """Call the LLM and return the full OpenAI-compatible response dict."""
    payload = {
        "model": model,
        "messages": [{"role": role, "content": prompt}],
        "max_tokens": max_tokens,
        "reasoning": {"enabled": False},
        **kwargs,
    }
    if top_p is not None:
        payload["top_p"] = top_p
    if temperature is not None:
        payload["temperature"] = temperature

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
    return json_dict


def generate_with_multiple_input(
    messages: List[Dict],
    top_p: float = 1,
    temperature: float = 1,
    max_tokens: int = 500,
    model: str = "Qwen/Qwen3.5-9B",
    together_api_key=None,
    **kwargs,
):
    payload = {
        "model": model,
        "messages": messages,
        "top_p": top_p,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning": {"enabled": False},
        **kwargs,
    }
    if (not together_api_key) and ("TOGETHER_API_KEY" not in os.environ):
        url = os.path.join(get_proxy_url(), "v1/chat/completions")
        response = requests.post(
            url, json=payload, headers=get_proxy_headers(), verify=False
        )
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        return json.loads(response.text)

    if together_api_key is None:
        together_api_key = os.environ["TOGETHER_API_KEY"]
    client = Together(api_key=together_api_key)
    json_dict = client.chat.completions.create(**payload).model_dump()
    role_value = json_dict["choices"][-1]["message"]["role"]
    json_dict["choices"][-1]["message"]["role"] = getattr(
        role_value, "name", role_value
    ).lower()
    return json_dict


def generate_params_dict(
    prompt: str,
    temperature: float = 1.0,
    role: str = "user",
    top_p: float = 1.0,
    max_tokens: int = 500,
    model: str = "Qwen/Qwen3.5-9B",
) -> dict:
    return {
        "prompt": prompt,
        "role": role,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "model": model,
    }


def call_llm_with_context(prompt: str, context: list, role: str = "user", **kwargs):
    context.append({"role": role, "content": prompt})
    response = generate_with_multiple_input(context, **kwargs)
    content = response["choices"][0]["message"]["content"]
    context.append({"role": "assistant", "content": content})
    return response


def print_properties(item):
    print(json.dumps(item.properties, indent=2, sort_keys=True, default=str))


def print_object_properties(obj: Union[dict, list]) -> None:
    t = ""
    if isinstance(obj, dict):
        for x, y in obj.items():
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
            for x, y in item.items():
                if x == "article_content":
                    t += f"{x}: {y[:100]}...(truncated)\n"
                elif x == "main_vector":
                    t += f"{x}: {y[:30]}...(truncated)\n"
                elif x == "chunk":
                    t += f"{x}: {y[:100]}...(truncated)\n"
                else:
                    t += f"{x}: {y}\n"
            t += "\n\n"
    print(t)


class ChatBot:
    """Conversation wrapper used by the Fashion Forward Hub chatbot."""

    def __init__(
        self,
        generator_function,
        tracer,
        model: str = "Qwen/Qwen3.5-9B",
        context_window: int = 20,
        logging_function=None,
    ):
        self.system_prompt = {
            "role": "system",
            "content": (
                "You are a friendly assistant from Fashion Forward Hub. It is a "
                "cloth store selling a variety of items. Your job is to answer "
                "questions related to FAQ or Products."
            ),
        }
        self.initial_message = {"role": "assistant", "content": "Hi! How can I help you?"}
        self.generator_function = generator_function
        self.tracer = tracer
        self.logging_function = logging_function
        columns = ["query", "result", "total_tokens", "kwargs"]
        self.logging_dataset = pd.DataFrame(columns=columns)
        self.conversation: List[Dict[str, str]] = [
            self.system_prompt,
            self.initial_message,
        ]
        self.context_window = context_window
        self.model = model
        self.kwargs_list = []

    def call_llm(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 1.0,
        top_p: float = 1.0,
        max_tokens: int = 500,
    ) -> Dict[str, Any]:
        try:
            return generate_with_multiple_input(
                messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                model=self.model,
            )
        except Exception as e:
            print(f"[Error] LLM API call failed: {e}")
            return {"error": str(e)}

    def chat(self, prompt: str, role: str = "user", return_stats=False):
        with self.tracer.start_as_current_span(
            "agent_call", openinference_span_kind="agent"
        ) as span:
            span.set_input({"prompt": prompt, "role": role})
            start_time = time.time()
            recent_context = self.conversation[-self.context_window :]
            span.set_attribute("agent.recent_context", str(recent_context))
            params_dict, total_tokens = self.generator_function(prompt)
            self.kwargs_list.append(params_dict)
            with self.tracer.start_as_current_span(
                "llm_call", openinference_span_kind="llm"
            ) as llm_span:
                try:
                    response = call_llm_with_context(
                        context=recent_context, **params_dict
                    )
                    llm_span.set_input({"messages": recent_context, **params_dict})
                    content = response["choices"][0]["message"]["content"]
                    call_tokens = response["usage"]["total_tokens"]
                except Exception as error:
                    llm_span.record_exception(error)
                    llm_span.set_status(StatusCode.ERROR)
                    raise
                else:
                    llm_span.set_attribute(
                        "llm.token_count.prompt", response["usage"]["prompt_tokens"]
                    )
                    llm_span.set_attribute(
                        "llm.token_count.completion",
                        response["usage"]["completion_tokens"],
                    )
                    llm_span.set_attribute(
                        "llm.token_count.total",
                        response["usage"]["total_tokens"],
                    )
                    llm_span.set_attribute("llm.model_name", response["model"])
                    llm_span.set_attribute("llm.provider", "together.ai")
                    llm_span.set_output(response)
                    llm_span.set_status(StatusCode.OK)

                self.conversation.append({"role": "user", "content": prompt})
                self.conversation.append(
                    {"role": "assistant", "content": content}
                )
                if self.logging_function is not None:
                    self.logging_function(
                        prompt,
                        params_dict,
                        total_tokens,
                        {"content": content, "total_tokens": call_tokens},
                        self.logging_dataset,
                    )
                total_time = time.time() - start_time
                if return_stats:
                    return content, call_tokens, total_time
                span.set_output(
                    {"content": content, "total_tokens": call_tokens}
                )
                span.set_status(StatusCode.OK)
                return {"content": content, "role": role}

    def format_message(self, message: Dict[str, str]) -> str:
        return f"{message['role'].capitalize()}: {message['content']}"

    def start_conversation(self) -> None:
        print(self.format_message(self.initial_message))
        while True:
            prompt = input("You: ")
            if prompt.lower() == "end conversation":
                break
            print(f"User: {prompt}")
            response = self.chat(prompt)
            print(self.format_message(response))

    def clear_conversation(self) -> None:
        self.conversation = [self.system_prompt, self.initial_message]


class ChatWidget:
    """Jupyter widget UI for the chatbot, including image ID cards."""

    def __init__(self, generator_function, tracer, logging_function=None):
        import ipywidgets as widgets
        from IPython.display import display

        self._widgets = widgets
        self._display = display
        self.chat_bot = ChatBot(
            generator_function, tracer, logging_function=logging_function
        )
        self.output_area = widgets.HTML()
        self.image_area = widgets.HBox()
        self.text_input = widgets.Text(
            placeholder="Type your message...", layout=widgets.Layout(width="90%")
        )
        self.send_button = widgets.Button(
            description="Send", layout=widgets.Layout(width="10%")
        )
        self.send_button.on_click(self.send_message)
        self.unique_ids = set()
        self.display()
        self.refresh_messages()

    def send_message(self, _):
        user_message = self.text_input.value
        if user_message.strip() == "":
            return
        self.display_user_message(user_message)
        self.show_thinking()
        self.text_input.value = ""
        self.image_area.children = ()
        threading.Thread(
            target=self.process_bot_response, args=(user_message,)
        ).start()

    def process_bot_response(self, user_message):
        response = self.chat_bot.chat(user_message)
        response_content = response["content"]
        self.extract_and_process_ids(response_content)
        self.refresh_messages()

    def extract_and_process_ids(self, message: str):
        pattern = re.compile(r"ID:\s*(\d+(?:,\s*\d+)*)", re.IGNORECASE)
        matches = pattern.findall(message)
        found_ids = [id.strip() for match in matches for id in match.split(",")]
        for id in found_ids:
            if id not in self.unique_ids:
                self.unique_ids.add(id)
                self.load_image(id)

    def load_image(self, id: str):
        image_path = FOLDER / "dataset" / "images" / f"{id}.jpg"
        if os.path.exists(image_path):
            widgets = self._widgets
            with open(image_path, "rb") as f:
                img_data = f.read()
            img_widget = widgets.Image(
                value=img_data,
                format="jpg",
                layout=widgets.Layout(width="150px", height="auto", margin="5px"),
            )
            id_label = widgets.Label(
                value=f"ID: {id}", layout=widgets.Layout(width="150px")
            )
            vbox = widgets.VBox([img_widget, id_label])
            self.image_area.children += (vbox,)

    def display_user_message(self, message: str):
        import markdown

        escaped_message = markdown.markdown(message)
        html_content = self.output_area.value
        html_content += (
            f"<div style='background-color: #f1f1f1; padding: 10px; margin: 5px 0; "
            f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>User:</strong>"
            f"<div style='margin: 0; white-space: normal; color: black !important;'>{escaped_message}</div></div>"
        )
        self.output_area.value = html_content

    def show_thinking(self):
        html_content = self.output_area.value
        html_content += (
            f"<div style='background-color: #fff3cd; padding: 10px; margin: 5px 0; "
            f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>Assistant:</strong>"
            f"<div style='margin: 0; white-space: normal; color: black !important;'>Thinking...</div></div>"
        )
        self.output_area.value = html_content

    def refresh_messages(self):
        import markdown

        html_content = "<div style='font-family: Arial; max-width: 600px;'>"
        for message in self.chat_bot.conversation:
            if message["role"] == "user":
                escaped_content = markdown.markdown(message["content"])
                html_content += (
                    f"<div style='background-color: #f1f1f1; padding: 10px; margin: 5px 0; "
                    f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>User:</strong>"
                    f"<div style='margin: 0; white-space: normal; color: black !important;'>{escaped_content}</div></div>"
                )
            elif message["role"] == "assistant":
                escaped_content = markdown.markdown(message["content"])
                html_content += (
                    f"<div style='background-color: #e2f7d5; padding: 10px; margin: 5px 0; "
                    f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>Assistant:</strong>"
                    f"<div style='margin: 0; white-space: normal; color: black !important;'>{escaped_content}</div></div>"
                )
        html_content += "</div>"
        self.output_area.value = html_content

    def display(self):
        widgets = self._widgets
        input_area = widgets.HBox([self.text_input, self.send_button])
        chat_ui = widgets.VBox(
            [self.output_area, self.image_area, input_area],
            layout=widgets.Layout(margin="10px"),
        )
        self._display(chat_ui)


def parse_json_output(llm_output):
    try:
        llm_output = (
            llm_output.replace("\n", "")
            .replace("'", "")
            .replace("}}", "}")
            .replace("{{", "{")
        )
        return json.loads(llm_output)
    except json.JSONDecodeError as e:
        print(f"JSON parsing failed: {e}")
        return None


def get_filter_by_metadata(json_output: dict | None = None):
    if json_output is None:
        return None
    from weaviate.classes.query import Filter

    valid_keys = (
        "gender",
        "masterCategory",
        "articleType",
        "baseColour",
        "price",
        "usage",
        "season",
    )
    filters = []
    for key, value in json_output.items():
        if key not in valid_keys:
            continue
        if key == "price":
            if not isinstance(value, dict):
                continue
            min_price = value.get("min")
            max_price = value.get("max")
            if min_price is None or max_price is None:
                continue
            if min_price <= 0 or max_price == "inf":
                continue
            filters.append(Filter.by_property(key).greater_than(min_price))
            filters.append(Filter.by_property(key).less_than(max_price))
        else:
            filters.append(Filter.by_property(key).contains_any(value))
    return filters


products_data = joblib.load(FOLDER / "dataset" / "clothes_json.joblib")
values = {}
for d in products_data:
    for key, val in d.items():
        if key in ("product_id", "price", "productDisplayName", "subCategory", "year"):
            continue
        values.setdefault(key, set()).add(val)


def generate_metadata_from_query(query):
    PROMPT = f"""
    One query will be provided. For the given query, there will be a call on vector database to query relevant clothing items.
    Generate a JSON with useful metadata to filter the products in the query. Possible values for each feature is in the following json: {values}

    Provide a JSON with the features that best fit in the query (can be more than one, write in a list). Also, if present, add a price key, saying if there is a price range (between values, greater than or smaller than some value).
    Only return the JSON, nothing more. price key must be a JSON with "min" and "max" values (0 if no lower bound and inf if no upper bound).
    Always include gender, masterCategory, articleType, baseColour, price, usage and season as keys. All values must be within lists.
    If there is no price set, add min = 0 and max = inf.
    Only include values that are given in the json above.

    Example of expected JSON:

    {{
    "gender": ["Women"],
    "masterCategory": ["Apparel"],
    "articleType": ["Dresses"],
    "baseColour": ["Blue"],
    "price": {{"min": 0, "max": "inf"}},
    "usage": ["Formal"],
    "season": ["All seasons"]
    }}

    Query: {query}
    """
    response = generate_with_single_input(PROMPT, temperature=0, max_tokens=1500)
    content = response["choices"][0]["message"]["content"]
    total_tokens = response["usage"]["total_tokens"]
    return content, total_tokens


def generate_filters_from_query(query):
    json_string, total_tokens = generate_metadata_from_query(query)
    json_output = parse_json_output(json_string)
    filters = get_filter_by_metadata(json_output)
    return filters, total_tokens
