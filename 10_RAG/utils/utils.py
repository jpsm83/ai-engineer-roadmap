# Shared helpers imported by the RAG lessons. requests/json/os/re handle the
# HTTP client and local configuration; contextlib redirects output; Together is
# the official client used when a real API key is present. threading guards the
# lazily loaded embedding model and the reranker helper in flask_app.
import requests
import json
import os
import re
import threading
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from typing import Any, Dict, List
from together import Together

# Endpoint and credential lookups. The lessons use TOGETHER_BASE_URL for the
# course proxy or Together endpoint, TOGETHER_API_KEY for the key, and the
# header helper when building an httpx client directly.
def get_proxy_url():
    """
    Get the proxy URL from environment variable or fall back to Together.ai endpoint.
    Uses TOGETHER_BASE_URL environment variable set in Dockerfile.
    Defaults to https://api.together.xyz/ if not set.
    """
    return os.environ.get('TOGETHER_BASE_URL', 'https://api.together.xyz/')

def get_proxy_headers():
    """
    Get the appropriate headers for API calls based on the platform.
    Returns Authorization header with Together API key if available.
    """
    return {"Authorization": os.environ.get("TOGETHER_API_KEY", "")}

def get_together_key():
    """
    Get the Together API key from environment variables.
    """
    return os.environ.get("TOGETHER_API_KEY", "")


# make_url prints the Phoenix web UI address rather than returning it. In a
# course workspace it prints the Coursera URL derived from WORKSPACE_ID; in this
# study copy it prints the local Phoenix address. The print includes ANSI bold
# codes so the link stands out in a notebook or terminal.
def make_url():
    """
    Print the URL of the Phoenix tracing UI.

    The course lab prints its Coursera workspace URL when WORKSPACE_ID is set;
    this study copy falls back to the local Phoenix UI.
    """
    lab_id = os.environ.get("WORKSPACE_ID")
    if lab_id:
        url = f"http://{lab_id}.labs.coursera.org"
    else:
        url = "http://localhost:6006/"
    bold = "\033[1m"
    reset = "\033[0m"
    print(f"{bold}FOLLOW THIS URL TO OPEN THE UI: {url}{reset}")


# The notebook labs call restart_kernel() to clear OpenTelemetry global state
# between tracing sections. A standalone script cannot restart itself, so this
# study helper exits the process; 09_tracing_rag_system.py omits the calls and
# registers a new tracer instead. Returns never.
def restart_kernel():
    """
    Exit the current process so Jupyter can start a fresh kernel.

    The tracing lab calls this between sections so Jupyter builds a new
    TracerProvider. A Python script cannot restart itself, so
    `09_tracing_rag_system.py` omits the call and registers the next tracer.
    """
    os._exit(0)

# Build the kwargs dictionary that callers spread into generate_with_single_input
# or generate_with_multiple_input. This helper does not make a network request;
# despite the docstring wording, it only returns the dict of prompt/role/model
# and sampling settings. None temperature/top_p values are later left out of
# the API payload by the call helpers.
def generate_params_dict(
    prompt: str,
    temperature: float = None,
    role = 'user',
    top_p: float = None,
    max_tokens: int = 500,
    model: str = "Qwen/Qwen3.5-9B"
):
    """
    Call an LLM with different sampling parameters to observe their effects.

    Args:
        prompt: The text prompt to send to the model
        temperature: Controls randomness (lower = more deterministic)
        top_p: Controls diversity via nucleus sampling
        max_tokens: Maximum number of tokens to generate
        model: The model to use

    Returns:
        The LLM response
    """

    # Create the dictionary with the necessary parameters
    kwargs = {"prompt": prompt, 'role':role, "temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, 'model': model}


    return kwargs

# Send one prompt as a single user/role message and return the assistant reply
# as {'role', 'content'}.
# - top_p/temperature are omitted from payload when None.
# - **kwargs are merged into payload, letting lessons add top_k,
#   repetition_penalty, response_format, etc.
# - If TOGETHER_API_KEY is absent, POST the payload to <base>/v1/chat/completions
#   through the course proxy with TLS verification off.
# - If a key exists (or one is passed), use the Together client and convert the
#   response object with model_dump(), normalizing the role enum to lowercase.
# The local json_dict always comes from the same choices[-1].message shape, so
# callers receive one consistent dict.
def generate_with_single_input(prompt: str,
                               role: str = 'user',
                               top_p: float = None,
                               temperature: float = None,
                               max_tokens: int = 500,
                               model: str ="Qwen/Qwen3.5-9B",
                               together_api_key = None,
                              **kwargs):

    # Remove None parameters for Together API - don't set to string 'none'
    if top_p is None:
        payload_top_p = None
    else:
        payload_top_p = top_p
    if temperature is None:
        payload_temperature = None
    else:
        payload_temperature = temperature

    payload = {
        "model": model,
        "messages": [{'role': role, 'content': prompt}],
        "max_tokens": max_tokens,
        "reasoning": {"enabled": False},
        **kwargs
    }
    # Only add temperature and top_p if they're not None
    if payload_temperature is not None:
        payload["temperature"] = payload_temperature
    if payload_top_p is not None:
        payload["top_p"] = payload_top_p

    if (not together_api_key) and ('TOGETHER_API_KEY' not in os.environ):
        url = os.path.join(get_proxy_url(), 'v1/chat/completions')
        response = requests.post(url, json = payload, verify=False)
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        try:
            json_dict = json.loads(response.text)
        except Exception as e:
            raise Exception(f"Failed to get correct output from LLM call.\nException: {e}\nResponse: {response.text}")
    else:
        if together_api_key is None:
            together_api_key = os.environ['TOGETHER_API_KEY']
        client = Together(api_key =  together_api_key)
        json_dict = client.chat.completions.create(**payload).model_dump()
        json_dict['choices'][-1]['message']['role'] = json_dict['choices'][-1]['message']['role'].name.lower()
    try:
        output_dict = {'role': json_dict['choices'][-1]['message']['role'], 'content': json_dict['choices'][-1]['message']['content']}
    except Exception as e:
        raise Exception(f"Failed to get correct output dict. Please try again. Error: {e}")
    return output_dict


# Lazy embedding model shared by flask_app's /vectors route. The module-level
# None plus lock means the first caller loads the model and concurrent callers
# wait for that one instance. EMBEDDING_MODEL_PATH, <MODELS>/<model>,
# MODEL_M3/MODELS cache folders, and the default cache are tried in that order.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5"
)

_embedding_model = None
_embedding_model_lock = threading.Lock()


def get_embedding_model():
    """
    Load (once) the sentence-transformers model used by the course labs.

    Resolution order:
    1. EMBEDDING_MODEL_PATH, if set.
    2. <MODELS>/BAAI/bge-base-en-v1.5, if that local directory exists.
    3. MODEL_M3 (or MODELS) as a Hugging Face cache folder.
    4. The default Hugging Face cache.
    """
    global _embedding_model
    with _embedding_model_lock:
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


# Embed one string with the shared model and return a plain Python list of
# floats (normalized so dot-product search behaves like cosine similarity).
# This is the function flask_app calls for every /vectors request.
def generate_embedding(text: str):
    """Embed a single string and return it as a plain list of floats."""
    vector = get_embedding_model().encode(text, normalize_embeddings=True)
    return vector.tolist()


# Context manager that silences both Python-level writes and file-descriptor
# output while a block runs. It flushes streams, saves stdout/stderr file
# descriptors, points both at os.devnull, and also redirects sys.stdout/sys.stderr
# so Python-level prints vanish. finally restores the original descriptors even
# if the block raises. Used around embedded Weaviate startup.
@contextmanager
def suppress_subprocess_output():
    """
    Silence stdout and stderr, including output written directly to the file
    descriptors by child processes (e.g. the embedded Weaviate server).
    """
    import sys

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


# Print one Weaviate object's properties as key: value lines, truncating any
# long value to max_chars characters plus "...". Returns None.
def print_object_properties(properties: Dict, max_chars: int = 300):
    """Print a Weaviate object's properties, truncating long values."""
    for key, value in properties.items():
        text = str(value)
        if max_chars and len(text) > max_chars:
            text = text[:max_chars] + "..."
        print(f"{key}: {text}")


# Inspect an embedded-Weaviate startup exception for the HTTP/REST and gRPC
# ports it mentions. Returns (http_port, grpc_port) with None for any port not
# found. 05_chunking and weaviate_server use this to reconnect to an existing
# local instance when embedded startup fails on a busy port.
def extract_ports(error_message: str):
    """
    Best-effort extraction of the HTTP and gRPC ports from an embedded
    Weaviate startup error. Returns (http_port, grpc_port); either may be None.
    """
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


# Same endpoint call as generate_with_single_input, but messages is a full
# conversation list of {'role', 'content'} dicts (system, user, assistant, ...).
# The payload construction, proxy-vs-Together branch, and returned
# {'role', 'content'} dict are otherwise identical, so multi-turn history flows
# through the same code path as a single prompt.
def generate_with_multiple_input(messages: List[Dict],
                               top_p: float = None,
                               temperature: float = None,
                               max_tokens: int = 500,
                               model: str ="Qwen/Qwen3.5-9B",
                                together_api_key = None,
                                **kwargs):
    # Remove None parameters for Together API
    if top_p is None:
        payload_top_p = None
    else:
        payload_top_p = top_p
    if temperature is None:
        payload_temperature = None
    else:
        payload_temperature = temperature

    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "reasoning": {"enabled": False},
        **kwargs
    }
    # Only add temperature and top_p if they're not None
    if payload_temperature is not None:
        payload["temperature"] = payload_temperature
    if payload_top_p is not None:
        payload["top_p"] = payload_top_p

    if (not together_api_key) and ('TOGETHER_API_KEY' not in os.environ):
        url = os.path.join(get_proxy_url(), 'v1/chat/completions')
        response = requests.post(url, json = payload, verify=False)
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        try:
            json_dict = json.loads(response.text)
        except Exception as e:
            raise Exception(f"Failed to get correct output from LLM call.\nException: {e}\nResponse: {response.text}")
    else:
        if together_api_key is None:
            together_api_key = os.environ['TOGETHER_API_KEY']
        client = Together(api_key =  together_api_key)
        json_dict = client.chat.completions.create(**payload).model_dump()
        json_dict['choices'][-1]['message']['role'] = json_dict['choices'][-1]['message']['role'].name.lower()
    try:
        output_dict = {'role': json_dict['choices'][-1]['message']['role'], 'content': json_dict['choices'][-1]['message']['content']}
    except Exception as e:
        raise Exception(f"Failed to get correct output dict. Please try again. Error: {e}")
    return output_dict


# Append one user (or chosen role) message to the in-place conversation list,
# call the multiple-input helper with any sampling kwargs, append the returned
# assistant message, and return that response dict. The caller keeps passing
# the same list to preserve memory of earlier turns.
def call_llm_with_context(prompt: str, context: list, role: str = 'user', **kwargs):
    """
    Calls a language model with the given prompt and context to generate a response.
    Parameters:
    - prompt (str): The input text prompt provided by the user.
    - role (str): The role of the participant in the conversation, e.g., "user" or "assistant".
    - context (list): A list representing the conversation history, to which the new input is added.
    - **kwargs: Additional keyword arguments for configuring the language model call (e.g., top_k, temperature).
    Returns:
    - response (str): The generated response from the language model based on the provided prompt and context.
    """
    context.append({'role': role, 'content': prompt})
    response = generate_with_multiple_input(context, **kwargs)
    context.append(response)
    return response


# Pretty-print a Weaviate object's properties as sorted, indented JSON.
# default=str handles dates and other non-JSON values; returns None.
def print_properties(item):
    print(
        json.dumps(
            item.properties,
            indent=2, sort_keys=True, default=str
        )
    )


# Terminal/first chatbot used by the module 4 assignment. generator_function
# supplies per-prompt generation settings (usually a prompt/kwargs dict), while
# self.conversation holds the system instruction, an initial assistant greeting,
# and the turns kept within context_window. ChatBot.chat returns the assistant's
# {'role', 'content'} dict and updates the stored conversation.
class ChatBot:
    """
    A simple chatbot class for handling user interactions using an LLM.

    This class maintains a conversation context and interfaces with a language model API
    to generate responses related to a clothing store.
    """
    def __init__(self, generator_function, model: str = "Qwen/Qwen3.5-9B", context_window: int = 20):
        # Initialize system and greeting messages
        self.system_prompt = {
            'role': 'system',
            'content': "You are a friendly assistant from Fashion Forward Hub. It is a cloth store selling a variety of items. Your job is to answer questions related to FAQ or Products."
        }
        self.initial_message = {
            'role': 'assistant',
            'content': "Hi! How can I help you?"
        }
        self.generator_function = generator_function
        # Initialize conversation with system and assistant message
        self.conversation: List[Dict[str, str]] = [self.system_prompt, self.initial_message]
        self.context_window = context_window  # Limit of past messages to consider
        self.model = model  # Model name to use for inference

    # Direct Together client call used by the module 4 chatbot. The course lab
    # keeps a global together_client; here it is built per call from
    # TOGETHER_API_KEY. Returns the SDK response dumped to a dict (with choices,
    # message, usage, etc.), or {"error": ...} on failure. chat() below does not
    # use this method directly; it routes through call_llm_with_context.
    def call_llm(self, messages: List[Dict[str, str]], temperature: float = 1.0, top_p: float = 1.0, max_tokens: int = 500) -> Dict[str, Any]:
        """
        Calls the language model API with the provided messages and parameters.
        """
        # The course file calls a global together_client created by the lab
        # environment. Build it here from TOGETHER_API_KEY.
        together_client = Together(api_key=os.environ.get("TOGETHER_API_KEY", ""))
        try:
            response = together_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens
            )
            return response.model_dump()
        except Exception as e:
            print(f"[Error] LLM API call failed: {e}")
            return {"error": str(e)}

    # Build the generator kwargs for this prompt, force the chatbot's model,
    # and send the recent window plus that prompt through the shared helper.
    # recent_context is a slice copy, so the helper's own appends affect only
    # that slice; the two appends below then add the user turn and the latest
    # assistant reply to the persistent self.conversation.
    def chat(self, prompt: str, role: str = 'user') -> Dict[str, str]:
        """
        Handles a single round of user interaction and updates the conversation context.
        """
        recent_context = self.conversation[-self.context_window:]  # Get recent messages
        params_dict = self.generator_function(prompt)
        # The course hardcodes meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo.
        # This study copy uses the same model as the other local labs.
        params_dict['model'] = self.model
        content = call_llm_with_context(context=recent_context, **params_dict)  # Get response from model
        self.conversation.append({"role": "user", 'content': prompt})  # Append user message
        self.conversation.append(recent_context[-1])  # Append latest assistant message
        return content

    def format_message(self, message: Dict[str, str]) -> str:
        """Format one conversation turn for the terminal chatbot."""
        return f"{message['role'].capitalize()}: {message['content']}"

    # Print the greeting, then read lines until the user types
    # "end conversation" (case-insensitive). Each line becomes a chat turn and
    # the formatted assistant response is printed.
    def start_conversation(self) -> None:
        """
        Starts a terminal-based conversation loop with the user.
        """
        print(self.format_message(self.initial_message))
        while True:
            prompt = input("You: ")
            if prompt.lower() == 'end conversation':
                break
            print(f"User: {prompt}")
            response = self.chat(prompt)
            print(self.format_message(response))

    # Reset the stored history to the original system prompt and greeting.
    def clear_conversation(self) -> None:
        """
        Resets the conversation to its initial state.
        """
        self.conversation = [self.system_prompt, self.initial_message]


# Jupyter notebook front-end for ChatBot, also provided by the module 4
# assignment. It creates ipywidgets controls (lazy imports keep non-notebook
# lessons working), displays conversation HTML, and loads product images when a
# response mentions an ID. Terminal scripts use ChatBot instead.
class ChatWidget:
    """
    A widget-based UI for interacting with the ChatBot using ipywidgets.

    Displays messages, handles user input, and dynamically loads related images.
    """
    def __init__(self, generator_function):
        # Imported here so the other labs can use utils without Jupyter.
        import ipywidgets as widgets
        from IPython.display import display
        import markdown

        self._widgets = widgets
        self._display = display
        self._markdown = markdown
        self.chat_bot = ChatBot(generator_function)  # Initialize chatbot
        self.output_area = widgets.HTML()  # Area to show conversation text
        self.image_area = widgets.HBox()  # Area to display images
        self.text_input = widgets.Text(placeholder='Type your message...', layout=widgets.Layout(width='90%'))
        self.send_button = widgets.Button(description='Send', layout=widgets.Layout(width='10%'))
        # Attach click event to send button
        self.send_button.on_click(self.send_message)
        self.unique_ids = set()  # Track which image IDs were already shown
        self.display()  # Display the UI
        self.refresh_messages()  # Show initial messages

    # A button click is handled on the UI thread: show the user's text, clear
    # the input, show a temporary "Thinking..." block, and run the slower LLM
    # call in a background thread so the notebook remains responsive.
    def send_message(self, _):
        """
        Handles sending a user message from the text input field.
        """
        user_message = self.text_input.value
        if user_message.strip() == "":
            return
        self.display_user_message(user_message)  # Show user message
        self.show_thinking()  # Show 'thinking...' message
        self.text_input.value = ''  # Clear input box
        self.image_area.children = ()  # Reset image display
        # Handle bot response in a separate thread
        threading.Thread(target=self.process_bot_response, args=(user_message,)).start()

    # Background worker: get the assistant's reply text, look for any product
    # IDs it mentions, then rebuild the conversation HTML (which replaces the
    # "Thinking..." placeholder with the full history).
    def process_bot_response(self, user_message):
        """
        Gets the response from the bot and updates the UI accordingly.
        """
        response = self.chat_bot.chat(user_message)
        response_content = response['content']
        self.extract_and_process_ids(response_content)  # Process any mentioned IDs
        self.refresh_messages()  # Refresh message display

    # The model text may contain "ID: 123" or "ID: 1, 2, 3". Extract all such
    # numbers and load each image once; unique_ids prevents duplicate images
    # from appearing across messages.
    def extract_and_process_ids(self, message: str):
        """
        Finds and processes any 'ID: <number>' entries in the message to load images.
        """
        pattern = re.compile(r'ID:\s*(\d+(?:,\s*\d+)*)', re.IGNORECASE)
        matches = pattern.findall(message)
        found_ids = [id.strip() for match in matches for id in match.split(',')]
        for id in found_ids:
            if id not in self.unique_ids:
                self.unique_ids.add(id)
                self.load_image(id)

    # Look for <repo>/10_RAG/dataset/images/<id>.jpg relative to this utils
    # package (the assignment folders have their own utils with their own
    # dataset path). If the file exists, append an image widget and label to
    # the image area; missing images are silently skipped.
    def load_image(self, id: str):
        """
        Loads an image associated with the given ID and displays it in the image area.
        """
        # The course lab reads /home/jovyan/data/collections/collections_assignment_4/images/{id}.jpg.
        image_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "dataset",
            "images",
            f"{id}.jpg",
        )
        if os.path.exists(image_path):
            widgets = self._widgets
            with open(image_path, "rb") as f:
                img_data = f.read()
            img_widget = widgets.Image(value=img_data, format='jpg',
                                       layout=widgets.Layout(width='150px', height='auto', margin='5px'))
            id_label = widgets.Label(value=f"ID: {id}", layout=widgets.Layout(width='150px'))
            vbox = widgets.VBox([img_widget, id_label])
            self.image_area.children += (vbox,)

    # Append one user message bubble to the output area's HTML. markdown()
    # converts the message text to HTML; the bubble is styled grey.
    def display_user_message(self, message: str):
        """
        Displays the user's message in the output HTML area.
        """
        escaped_message = self._markdown.markdown(message)
        html_content = self.output_area.value
        html_content += (f"<div style='background-color: #f1f1f1; padding: 10px; margin: 5px 0; "
                         f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>User:</strong>"
                         f"<div style='margin: 0; white-space: normal; color: black !important;'>{escaped_message}</div></div>")
        self.output_area.value = html_content

    # Append a temporary yellow assistant bubble saying "Thinking..."; the
    # next refresh_messages call rebuilds the area from the real history.
    def show_thinking(self):
        """
        Temporarily shows a 'Thinking...' placeholder from the assistant.
        """
        html_content = self.output_area.value
        html_content += (f"<div style='background-color: #fff3cd; padding: 10px; margin: 5px 0; "
                         f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>Assistant:</strong>"
                         f"<div style='margin: 0; white-space: normal; color: black !important;'>Thinking...</div></div>")
        self.output_area.value = html_content

    # Rebuild the whole output area from self.chat_bot.conversation so the
    # displayed history always matches the stored turns. User bubbles are grey
    # and assistant bubbles green; markdown converts each message to HTML.
    def refresh_messages(self):
        """
        Re-renders the entire conversation history in the output area.
        """
        html_content = "<div style='font-family: Arial; max-width: 600px;'>"
        for message in self.chat_bot.conversation:
            if message['role'] == 'user':
                escaped_content = self._markdown.markdown(message['content'])
                html_content += (f"<div style='background-color: #f1f1f1; padding: 10px; margin: 5px 0; "
                                 f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>User:</strong>"
                                 f"<div style='margin: 0; white-space: normal; color: black !important;'>{escaped_content}</div></div>")
            elif message['role'] == 'assistant':
                formatted_message = message['content']
                escaped_content = self._markdown.markdown(formatted_message)
                html_content += (f"<div style='background-color: #e2f7d5; padding: 10px; margin: 5px 0; "
                                 f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>Assistant:</strong>"
                                 f"<div style='margin: 0; white-space: normal; color: black !important;'>{escaped_content}</div></div>")
        html_content += "</div>"
        self.output_area.value = html_content

    # Layout the widget: conversation output on top, image row in the middle,
    # and a text input plus send button at the bottom, then display it.
    def display(self):
        """
        Sets up and displays the chat widget user interface with images aligned at the bottom right.
        """
        widgets = self._widgets
        # Set up the input area with text input and send button.
        input_area = widgets.HBox([self.text_input, self.send_button])
        chat_ui = widgets.VBox([self.output_area, self.image_area, input_area],
                               layout=widgets.Layout(margin='10px'))
        self._display(chat_ui)
