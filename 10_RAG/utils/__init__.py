# The utils package re-exports everything the lessons import as
# `from utils import ...`. The functions and chatbot classes live in
# utils/utils.py; this file makes them available at the package level so the
# lesson files do not need to know the inner module name.
from utils.utils import (
    ChatBot,
    ChatWidget,
    call_llm_with_context,
    extract_ports,
    generate_embedding,
    generate_params_dict,
    generate_with_multiple_input,
    generate_with_single_input,
    get_embedding_model,
    get_proxy_headers,
    get_proxy_url,
    get_together_key,
    make_url,
    print_object_properties,
    print_properties,
    restart_kernel,
    suppress_subprocess_output,
)

# __all__ lists the public names exported by `from utils import *` and documents
# the shared helper surface used across the RAG lessons.
__all__ = [
    "ChatBot",
    "ChatWidget",
    "call_llm_with_context",
    "extract_ports",
    "generate_embedding",
    "generate_params_dict",
    "generate_with_multiple_input",
    "generate_with_single_input",
    "get_embedding_model",
    "get_proxy_headers",
    "get_proxy_url",
    "get_together_key",
    "make_url",
    "print_object_properties",
    "print_properties",
    "restart_kernel",
    "suppress_subprocess_output",
]
