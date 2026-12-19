# Study-copy helpers for Assignment 4: Developing a RAG-based Chatbot.
# Shared toolbox imported by the RAG labs: LLM request helpers, embedding/server utilities, and
# terminal/notebook chat front ends. It has no lesson script of its own; other files call these.
# requests/json/os/re handle HTTP, config, and parsing; Together is the direct API client when a key is set.
import requests
import json
import os
import re
import threading
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from typing import Any, Dict, List
from together import Together

# get_proxy_url returns TOGETHER_BASE_URL or Together's public URL; get_proxy_headers builds the
# Authorization header; get_together_key reads the raw TOGETHER_API_KEY. These small accessors
# describe the fallback HTTP path used when no Together SDK key is involved.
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


# make_url prints the Phoenix tracing UI URL: the Coursera workspace URL when WORKSPACE_ID is set,
# otherwise the local Phoenix UI. It only prints; it does not open a browser.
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


# restart_kernel calls os._exit(0) so Jupyter can start a fresh kernel. A plain Python script
# cannot restart itself, so script-based lessons avoid calling this.
def restart_kernel():
    """
    Exit the current process so Jupyter can start a fresh kernel.

    The tracing lab calls this between sections so Jupyter builds a new
    TracerProvider. A Python script cannot restart itself, so
    `09_tracing_rag_system.py` omits the call and registers the next tracer.
    """
    os._exit(0)

# generate_params_dict does not call a model: it packages prompt, role, temp/top_p/max_tokens, and
# model name into a kwargs dictionary. The None defaults mean "unset" and are omitted from the
# actual API payload by the request helpers below.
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


    # The returned dict is meant to be spread with ** into generate_with_single_input, so its keys
    # match that function's parameter names (prompt, role, temperature, top_p, max_tokens, model).
    return kwargs

# generate_with_single_input sends one chat message and always returns {'role', 'content'}.
# With no API key it POSTs directly to the proxy /v1/chat/completions; otherwise it uses the
# Together SDK, then normalizes either response to the last choice's role and content text.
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

    # Build an OpenAI-compatible request: one message from role+prompt, the token limit, reasoning
    # disabled, and any extra **kwargs merged in. temperature/top_p are added only if actually set.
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

    # No key available: POST the JSON payload to the proxy URL and decode the HTTP response body.
    if (not together_api_key) and ('TOGETHER_API_KEY' not in os.environ):
        url = os.path.join(get_proxy_url(), 'v1/chat/completions')
        response = requests.post(url, json = payload, verify=False)
        if not response.ok:
            raise Exception(f"Error while calling LLM: {response.text}")
        try:
            json_dict = json.loads(response.text)
        except Exception as e:
            raise Exception(f"Failed to get correct output from LLM call.\nException: {e}\nResponse: {response.text}")
    # Key available (passed in or from the environment): use Together's SDK and dump the response
    # object to a plain dict. Its role is an enum, so .name.lower() makes it match the proxy shape.
    else:
        if together_api_key is None:
            together_api_key = os.environ['TOGETHER_API_KEY']
        client = Together(api_key =  together_api_key)
        json_dict = client.chat.completions.create(**payload).model_dump()
        json_dict['choices'][-1]['message']['role'] = json_dict['choices'][-1]['message']['role'].name.lower()
    # Both paths leave json_dict with OpenAI-style choices; extract the last message into the
    # simple {'role','content'} dict returned to every lesson caller.
    try:
        output_dict = {'role': json_dict['choices'][-1]['message']['role'], 'content': json_dict['choices'][-1]['message']['content']}
    except Exception as e:
        raise Exception(f"Failed to get correct output dict. Please try again. Error: {e}")
    return output_dict


# Embedding config shared with the Flask server. The module-level model and lock implement lazy,
# thread-safe initialization: the first caller loads the model, later callers reuse it.
EMBEDDING_MODEL_NAME = os.environ.get(
    "EMBEDDING_MODEL_NAME", "BAAI/bge-base-en-v1.5"
)

_embedding_model = None
_embedding_model_lock = threading.Lock()


# get_embedding_model returns the shared SentenceTransformer, loading it on first use under a lock.
# It checks an explicit EMBEDDING_MODEL_PATH, a local <MODELS>/<model name> directory, a cache
# folder (MODEL_M3 or MODELS), then the default Hugging Face cache so offline caches work too.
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


# encode() turns one string into a numpy vector; normalize_embeddings=True scales it to unit
# length so dot products behave like cosine similarity, and tolist() makes it JSON-serializable.
def generate_embedding(text: str):
    """Embed a single string and return it as a plain list of floats."""
    vector = get_embedding_model().encode(text, normalize_embeddings=True)
    return vector.tolist()


# suppress_subprocess_output redirects stdout/stderr at both the Python and file-descriptor level
# so native child processes (such as embedded Weaviate) cannot spam notebook output. The finally
# block restores the original descriptors even if the wrapped code raises.
@contextmanager
def suppress_subprocess_output():
    """
    Silence stdout and stderr, including output written directly to the file
    descriptors by child processes (e.g. the embedded Weaviate server).
    """
    import sys

    # Flush Python streams, save the original fd 1/2, then point both descriptors at /dev/null.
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
    # Restore the original stdout/stderr and close the saved descriptors on exit.
    finally:
        os.dup2(stdout_fd, 1)
        os.dup2(stderr_fd, 2)
        os.close(stdout_fd)
        os.close(stderr_fd)
        os.close(devnull_fd)


# print_object_properties prints one Weaviate properties dict line by line, truncating each value
# to max_chars so long fields do not flood notebook output.
def print_object_properties(properties: Dict, max_chars: int = 300):
    """Print a Weaviate object's properties, truncating long values."""
    for key, value in properties.items():
        text = str(value)
        if max_chars and len(text) > max_chars:
            text = text[:max_chars] + "..."
        print(f"{key}: {text}")


# Best-effort parser for embedded Weaviate startup errors: regexes scan the message for numbers
# near "port", "grpc", or "http" and return (http_port, grpc_port), using None for missing ones.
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

    # Prefer labeled matches above; if absent, fall back to the first two generic "port" numbers.
    if http_port is None and port_matches:
        http_port = int(port_matches[0])
    if grpc_port is None and len(port_matches) > 1:
        grpc_port = int(port_matches[1])

    return http_port, grpc_port


# generate_with_multiple_input is the multi-turn version of the request helper: it accepts the
# full messages list directly so chat history can be sent. It duplicates the proxy/SDK branching
# and returns {'role','content'} for the newest assistant reply.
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

    # Build the OpenAI-compatible payload from the full messages list, token cap, reasoning
    # disabled, and any extra **kwargs; temperature/top_p are added only when set, as above.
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


# call_llm_with_context is the history-aware wrapper: it appends the user prompt to the shared
# context list, sends the whole history through generate_with_multiple_input, appends the
# assistant reply, and returns that reply. Mutating context preserves memory for the next turn.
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


# print_properties dumps one Weaviate object's properties dict as sorted, indented JSON for
# debugging retrieved objects.
def print_properties(item):
    print(
        json.dumps(
            item.properties,
            indent=2, sort_keys=True, default=str
        )
    )


# ChatBot owns conversation state and the terminal chat loop. It keeps the system prompt, greeting,
# messages list, and generator_function that converts each user prompt into LLM request kwargs.
class ChatBot:
    """
    A simple chatbot class for handling user interactions using an LLM.

    This class maintains a conversation context and interfaces with a language model API
    to generate responses related to a clothing store.
    """
    def __init__(self, generator_function, model: str = "Qwen/Qwen3.5-9B", context_window: int = 20):
        # Seed conversation with system instructions plus a greeting assistant message, cap how
        # many recent messages are sent as context, and remember the model name for each call.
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

    # Sends messages through the Together SDK with explicit sampling values and returns the
    # response dumped to a dict. Errors are caught and returned as {'error': ...} so chat survives.
    def call_llm(self, messages: List[Dict[str, str]], temperature: float = 1.0, top_p: float = 1.0, max_tokens: int = 500) -> Dict[str, Any]:
        """
        Calls the language model API with the provided messages and parameters.
        """
        # The course file calls a global together_client created by the lab
        # environment. Build it here from TOGETHER_API_KEY.
        together_client = Together(api_key=os.environ.get("TOGETHER_API_KEY", ""))
        # chat.completions.create returns a typed completion object; model_dump() turns it into the
        # plain nested dict the callers expect.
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

    # chat runs one turn: take the last context_window messages, turn the user prompt into LLM
    # request kwargs via generator_function, force the configured model, call the model with that
    # recent history, then append the user message and new assistant reply to the full conversation.
    def chat(self, prompt: str, role: str = 'user') -> Dict[str, str]:
        """
        Handles a single round of user interaction and updates the conversation context.
        """
        recent_context = self.conversation[-self.context_window:]  # Get recent messages
        params_dict = self.generator_function(prompt)
        # The course hardcodes meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo.
        # This study copy uses the same model as the other local labs.
        params_dict['model'] = self.model
        # recent_context is a slice copy; call_llm_with_context appends the prompt and reply to it,
        # so recent_context[-1] is the new assistant response to append to self.conversation.
        content = call_llm_with_context(context=recent_context, **params_dict)  # Get response from model
        self.conversation.append({"role": "user", 'content': prompt})  # Append user message
        self.conversation.append(recent_context[-1])  # Append latest assistant message
        return content

    # Format one message dict as "Role: content" for terminal printing.
    def format_message(self, message: Dict[str, str]) -> str:
        """Format one conversation turn for the terminal chatbot."""
        return f"{message['role'].capitalize()}: {message['content']}"

    # start_conversation prints the greeting and loops on input(), calling chat() for each line
    # until the user types "end conversation" (case-insensitive).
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

    # Reset history to the original system prompt plus greeting.
    def clear_conversation(self) -> None:
        """
        Resets the conversation to its initial state.
        """
        self.conversation = [self.system_prompt, self.initial_message]


# ChatWidget is the ipywidgets front end used inside Jupyter. It wraps a ChatBot and renders
# messages as HTML bubbles, including product images for IDs mentioned in assistant replies.
class ChatWidget:
    """
    A widget-based UI for interacting with the ChatBot using ipywidgets.

    Displays messages, handles user input, and dynamically loads related images.
    """
    def __init__(self, generator_function):
        # Imports are inside the constructor so non-Jupyter labs can import utils without
        # ipywidgets/IPython. The widget owns a ChatBot using the supplied generator_function.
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

    # Button click handler: ignore blank input, append the user bubble, show a temporary
    # "Thinking..." bubble, clear the input and image strip, then run the model call on a background
    # thread so the widget remains responsive.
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

    # Background worker: ask the ChatBot for the reply, pull its content text, load any mentioned
    # product images, and re-render the conversation once the answer arrives.
    def process_bot_response(self, user_message):
        """
        Gets the response from the bot and updates the UI accordingly.
        """
        response = self.chat_bot.chat(user_message)
        response_content = response['content']
        self.extract_and_process_ids(response_content)  # Process any mentioned IDs
        self.refresh_messages()  # Refresh message display

    # Finds patterns like "ID: 123" or "ID: 123, 456" in the assistant answer, splits comma lists,
    # deduplicates against unique_ids, and loads an image for each newly mentioned ID.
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

    # If the image file exists, build a small VBox card (image widget + ID label) and append it to
    # the horizontal image_area. Missing files are silently skipped.
    def load_image(self, id: str):
        """
        Loads an image associated with the given ID and displays it in the image area.
        """
        # The course lab reads /home/jovyan/data/collections/collections_assignment_4/images/{id}.jpg.
        image_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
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

    # Append the Markdown-rendered user message as a gray HTML bubble to output_area.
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

    # Append a yellow "Thinking..." assistant bubble while the model request is in flight.
    def show_thinking(self):
        """
        Temporarily shows a 'Thinking...' placeholder from the assistant.
        """
        html_content = self.output_area.value
        html_content += (f"<div style='background-color: #fff3cd; padding: 10px; margin: 5px 0; "
                         f"border-radius: 8px; max-width: 90%; color: black !important;'><strong>Assistant:</strong>"
                         f"<div style='margin: 0; white-space: normal; color: black !important;'>Thinking...</div></div>")
        self.output_area.value = html_content

    # Rebuild output_area from scratch from chat_bot.conversation after each reply: user bubbles
    # are gray, assistant bubbles are green, and both are rendered with Markdown. This replaces
    # the temporary thinking bubble with the full up-to-date history.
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

    # Compose the input row (text field + Send button) and main vertical layout (output area,
    # image strip, input row), then hand it to IPython's display function.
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
