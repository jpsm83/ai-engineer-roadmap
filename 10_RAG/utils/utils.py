import requests
import json
import os
import re
import threading
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from typing import List, Dict
from together import Together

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


def generate_embedding(text: str):
    """Embed a single string and return it as a plain list of floats."""
    vector = get_embedding_model().encode(text, normalize_embeddings=True)
    return vector.tolist()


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


def print_object_properties(properties: Dict, max_chars: int = 300):
    """Print a Weaviate object's properties, truncating long values."""
    for key, value in properties.items():
        text = str(value)
        if max_chars and len(text) > max_chars:
            text = text[:max_chars] + "..."
        print(f"{key}: {text}")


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
