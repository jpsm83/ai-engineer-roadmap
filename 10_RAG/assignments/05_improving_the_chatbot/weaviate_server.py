# Try to start an embedded Weaviate on the given persistence path, with the
# text2vec-transformers module pointed at the local inference server.
# This module returns the connected client for the lesson script.
import weaviate
from utils import extract_ports, suppress_subprocess_output

# The course lab stores the embedded database at
# /home/jovyan/data/collections/collections_assignment_4/.
# This relative path keeps it inside the local assignment folder.
# suppress_subprocess_output hides the subprocess startup chatter.
with suppress_subprocess_output():
    try:
        client = weaviate.connect_to_embedded(
            persistence_data_path="./.collections/05_chatbot",
            #version="1.28.3",
            environment_variables={
                "ENABLE_API_BASED_MODULES": "true",
                "ENABLE_MODULES": "text2vec-transformers",
                "TRANSFORMERS_INFERENCE_API": "http://127.0.0.1:5000/",
            },
        )
    # If the embedded instance cannot start (for example, its ports are taken),
    # extract the port numbers from the error and connect to a running local one.
    except Exception as e:
        http_port, grpc_port = extract_ports(str(e))
        client = weaviate.connect_to_local(
            port=http_port or 8079,
            grpc_port=grpc_port or 50050,
        )
