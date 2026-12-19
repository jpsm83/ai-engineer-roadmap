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

# Shared state and environment configuration for the study-copy helpers.
# FOLDER anchors dataset paths; _embedding_model caches the lazily loaded model.
FOLDER = Path(__file__).resolve().parent
EMBEDDING_MODEL_NAME = os.environ.get("EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5")
_embedding_model = None


# Together-compatible proxy settings: base URL and auth header come from env
# vars. The LLM helpers use this HTTP path when no Together API key is set.
def get_proxy_url():
    return os.environ.get("TOGETHER_BASE_URL", "https://api.together.xyz/")


# Authorization header for the proxy HTTP path.
def get_proxy_headers():
    return {"Authorization": os.environ.get("TOGETHER_API_KEY", "")}


# Convenience accessor for the Together API key from the environment.
def get_together_key():
    return os.environ.get("TOGETHER_API_KEY", "")


# Lazily load and cache the sentence-transformer used by flask_app's /vectors
# endpoint, so importing utils does not download a model.
def get_embedding_model():
    """Load the BGE inference model once, honouring local cache paths."""
    global _embedding_model
    if _embedding_model is not None:
        return _embedding_model

    # Imported inside the function to keep module import lightweight.
    from sentence_transformers import SentenceTransformer

    # Resolve an explicit model path, a MODELS checkout, or a cache folder
    # from env vars before falling back to the model name.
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


# encode(..., normalize_embeddings=True) returns a unit-length vector;
# .tolist() converts it to plain floats so Flask can return it as JSON.
def generate_embedding(prompt: str):
    vector = get_embedding_model().encode(prompt, normalize_embeddings=True)
    return vector.tolist()


# Print the Phoenix UI link for whichever host environment is active.
# path lets callers open a Phoenix subpage such as "/settings/models".
def make_url(path=None):
    """Print the Phoenix UI URL for Coursera, the learning platform, or local."""
    bold = "\033[1m"
    reset = "\033[0m"
    if path is None:
        path = "/"

    # Detect the hosted lab/reverse-proxy environment; otherwise assume localhost.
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


# Same host detection as make_url, returning the OTLP traces endpoint that
# phoenix.register uses to receive spans.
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


# Print one standard-vs-simplified comparison row for a routing query.
# Labels and token counts are colored green when correct/under budget and red
# otherwise, so the experiment output highlights pass/fail at a glance.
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


# Call the chat-completions endpoint with one prompt and return the full
# OpenAI-compatible response dict. Callers read choices[0].message.content for
# text and usage.{prompt,completion,total}_tokens for cost tracking.
# If TOGETHER_API_KEY/together_api_key is absent it posts to the proxy URL;
# otherwise it uses the Together SDK.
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
    # The prompt becomes a single chat message; reasoning is turned off for
    # these small instruct models. Extra kwargs are merged into the payload.
    payload = {
        "model": model,
        "messages": [{"role": role, "content": prompt}],
        "max_tokens": max_tokens,
        "reasoning": {"enabled": False},
        **kwargs,
    }
    # Only add sampling parameters that were explicitly supplied.
    if top_p is not None:
        payload["top_p"] = top_p
    if temperature is not None:
        payload["temperature"] = temperature

    # Proxy path: raw HTTP POST to the Together-compatible endpoint.
    if (not together_api_key) and ("TOGETHER_API_KEY" not in os.environ):
        url = os.path.join(get_proxy_url(), "v1/chat/completions")
        response = requests.post(
            url, json=payload, headers=get_proxy_headers(), verify=False
        )
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        json_dict = json.loads(response.text)
    # SDK path: Together returns a pydantic object; .model_dump() makes it a
    # plain dict with the same keys so callers can index it uniformly.
    else:
        if together_api_key is None:
            together_api_key = os.environ["TOGETHER_API_KEY"]
        client = Together(api_key=together_api_key)
        json_dict = client.chat.completions.create(**payload).model_dump()
        # Some SDK responses wrap role in an enum; normalize it to a string.
        role_value = json_dict["choices"][-1]["message"]["role"]
        json_dict["choices"][-1]["message"]["role"] = getattr(
            role_value, "name", role_value
        ).lower()
    return json_dict


# Same call, but takes a full conversation message list (system, user,
# assistant turns) so multi-turn chat history can be sent to the model.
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
    # Same two backends as generate_with_single_input: proxy HTTP or Together SDK.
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


# Build the keyword-argument dictionary consumed by generate_with_single_input.
# The keys match that function's parameter names; callers spread it with **kwargs.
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


# Append the new user prompt to the shared context list, call the chat model
# with the whole history, then append the assistant's reply to that same list.
# Mutates context in place and returns the full response dict for token stats.
def call_llm_with_context(prompt: str, context: list, role: str = "user", **kwargs):
    context.append({"role": role, "content": prompt})
    response = generate_with_multiple_input(context, **kwargs)
    content = response["choices"][0]["message"]["content"]
    context.append({"role": "assistant", "content": content})
    return response


# Pretty-print one Weaviate object's stored properties (the lesson's FAQ or
# product fields). default=str keeps non-JSON values printable.
def print_properties(item):
    print(json.dumps(item.properties, indent=2, sort_keys=True, default=str))


# Debug printer for a dict or list of dicts, shortening long text/vector fields
# so early-lesson inspection output stays small.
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


# Conversation wrapper used by the Fashion Forward Hub chatbot.
# It keeps the running message history, trims context to context_window
# messages, asks generator_function for per-turn LLM kwargs, calls the model,
# and optionally records each exchange through logging_function.
class ChatBot:
    """Conversation wrapper used by the Fashion Forward Hub chatbot."""

    # Set up the system prompt, greeting, conversation state, token-log
    # DataFrame, and the per-turn generator callback.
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
        # Column names must match the keys generate_log writes later.
        columns = ["query", "result", "total_tokens", "kwargs"]
        self.logging_dataset = pd.DataFrame(columns=columns)
        self.conversation: List[Dict[str, str]] = [
            self.system_prompt,
            self.initial_message,
        ]
        self.context_window = context_window
        self.model = model
        # Debug history of kwargs dicts produced for each user turn.
        self.kwargs_list = []

    # Wrapper around the multi-message LLM call; API errors become an
    # {"error": ...} dict instead of raising into the widget.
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

    # One chatbot turn: route/retrieve with generator_function, call the LLM
    # with the recent conversation slice, append the new user and assistant
    # messages to history, and optionally log the exchange.
    def chat(self, prompt: str, role: str = "user", return_stats=False):
        with self.tracer.start_as_current_span(
            "agent_call", openinference_span_kind="agent"
        ) as span:
            span.set_input({"prompt": prompt, "role": role})
            start_time = time.time()
            # Only the last context_window messages are sent as context.
            recent_context = self.conversation[-self.context_window :]
            span.set_attribute("agent.recent_context", str(recent_context))
            # generator_function returns the kwargs for the final answer call
            # plus tokens spent in routing/retrieval.
            params_dict, total_tokens = self.generator_function(prompt)
            self.kwargs_list.append(params_dict)
            with self.tracer.start_as_current_span(
                "llm_call", openinference_span_kind="llm"
            ) as llm_span:
                try:
                    # call_llm_with_context mutates recent_context by adding
                    # the user prompt and assistant reply.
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
                    # Mirror token/model metadata onto the LLM span.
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

                # Append the turn to the stored history after a successful call.
                self.conversation.append({"role": "user", "content": prompt})
                self.conversation.append(
                    {"role": "assistant", "content": content}
                )
                # Optional callback (generate_log) persists this turn.
                if self.logging_function is not None:
                    self.logging_function(
                        prompt,
                        params_dict,
                        total_tokens,
                        {"content": content, "total_tokens": call_tokens},
                        self.logging_dataset,
                    )
                total_time = time.time() - start_time
                # return_stats gives notebooks content, call tokens, and latency.
                if return_stats:
                    return content, call_tokens, total_time
                span.set_output(
                    {"content": content, "total_tokens": call_tokens}
                )
                span.set_status(StatusCode.OK)
                return {"content": content, "role": role}

    # Render one message dict as "Role: content" for console printing.
    def format_message(self, message: Dict[str, str]) -> str:
        return f"{message['role'].capitalize()}: {message['content']}"

    # Simple terminal loop; exits when the user types "end conversation".
    def start_conversation(self) -> None:
        print(self.format_message(self.initial_message))
        while True:
            prompt = input("You: ")
            if prompt.lower() == "end conversation":
                break
            print(f"User: {prompt}")
            response = self.chat(prompt)
            print(self.format_message(response))

    # Reset history to just the system prompt and initial greeting.
    def clear_conversation(self) -> None:
        self.conversation = [self.system_prompt, self.initial_message]


# Jupyter widget UI around ChatBot: a text input, send button, HTML transcript,
# and a row of product image cards for IDs mentioned in assistant replies.
class ChatWidget:
    """Jupyter widget UI for the chatbot, including image ID cards."""

    # Build the widget tree, wrap ChatBot, wire the send button, and show the
    # initial conversation. ipywidgets/IPython are imported here so importing
    # utils outside a notebook does not require a display.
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
        # Track shown product IDs so repeated mentions do not duplicate cards.
        self.unique_ids = set()
        self.display()
        self.refresh_messages()

    # Button click handler: echo the user message, show a thinking bubble,
    # clear the input, and run the chatbot call off the UI thread.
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

    # Worker-thread body: ask the bot, load any product images referenced by
    # "ID: ..." text, and re-render the transcript.
    def process_bot_response(self, user_message):
        response = self.chat_bot.chat(user_message)
        response_content = response["content"]
        self.extract_and_process_ids(response_content)
        self.refresh_messages()

    # Find patterns like "ID: 123" or "ID: 123, 456" in the reply and load each
    # product image once.
    def extract_and_process_ids(self, message: str):
        pattern = re.compile(r"ID:\s*(\d+(?:,\s*\d+)*)", re.IGNORECASE)
        matches = pattern.findall(message)
        found_ids = [id.strip() for match in matches for id in match.split(",")]
        for id in found_ids:
            if id not in self.unique_ids:
                self.unique_ids.add(id)
                self.load_image(id)

    # If dataset/images/<id>.jpg exists, create an Image + ID label VBox and
    # append it to the horizontal image card row.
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

    # Append the user's markdown-rendered message as an HTML bubble.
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

    # Append a temporary "Thinking..." assistant bubble while the request runs.
    def show_thinking(self):
        html_content = self.output_area.value
        html_content += (
            f"<div style='background-color: #fff3cd; padding: 10px; margin: 5px 0; "
            f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>Assistant:</strong>"
            f"<div style='margin: 0; white-space: normal; color: black !important;'>Thinking...</div></div>"
        )
        self.output_area.value = html_content

    # Rebuild the full transcript HTML from chat_bot.conversation, giving user
    # and assistant messages different background colors.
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

    # Stack transcript, image cards, and input row vertically and display them.
    def display(self):
        widgets = self._widgets
        input_area = widgets.HBox([self.text_input, self.send_button])
        chat_ui = widgets.VBox(
            [self.output_area, self.image_area, input_area],
            layout=widgets.Layout(margin="10px"),
        )
        self._display(chat_ui)


# Clean common LLM JSON formatting quirks (line breaks, single quotes, doubled
# braces) and parse the result. Returns a dict, or None if parsing still fails.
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


# Turn the LLM metadata dict into Weaviate Filter objects for the products
# query. Text keys become contains_any(list) filters; price becomes a
# greater_than(min)/less_than(max) pair, skipping the 0/"inf" sentinel that
# means "no bound". Returns None when there is no metadata to filter on.
def get_filter_by_metadata(json_output: dict | None = None):
    if json_output is None:
        return None
    from weaviate.classes.query import Filter

    # Only these product schema fields are allowed as filter targets.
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
            # 0 / "inf" are placeholders for an open-ended range, so skip them.
            if min_price <= 0 or max_price == "inf":
                continue
            filters.append(Filter.by_property(key).greater_than(min_price))
            filters.append(Filter.by_property(key).less_than(max_price))
        else:
            filters.append(Filter.by_property(key).contains_any(value))
    return filters


# Build lookup sets of every value observed per catalogue feature. These sets
# are injected into the metadata prompt so the LLM chooses only real values.
# Identifier/display/price/subCategory/year fields are skipped.
products_data = joblib.load(FOLDER / "dataset" / "clothes_json.joblib")
values = {}
for d in products_data:
    for key, val in d.items():
        if key in ("product_id", "price", "productDisplayName", "subCategory", "year"):
            continue
        values.setdefault(key, set()).add(val)


# Ask the LLM for JSON metadata describing filters for the query. Temperature 0
# and up to 1500 tokens keep it deterministic and long enough for the JSON.
# Returns the raw content string (parsed later) and total tokens used.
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
    # Run the metadata call and pull the content and token usage out of the
    # OpenAI-compatible response shape.
    response = generate_with_single_input(PROMPT, temperature=0, max_tokens=1500)
    content = response["choices"][0]["message"]["content"]
    total_tokens = response["usage"]["total_tokens"]
    return content, total_tokens


# Chain the three metadata steps: generate the JSON text, parse it to a dict,
# and convert it to Weaviate filters. Returns (filters, tokens spent on the LLM).
def generate_filters_from_query(query):
    json_string, total_tokens = generate_metadata_from_query(query)
    json_output = parse_json_output(json_string)
    filters = get_filter_by_metadata(json_output)
    return filters, total_tokens
