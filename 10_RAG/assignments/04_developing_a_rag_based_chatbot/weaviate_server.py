# Import the Weaviate client plus helpers that silence embedded-server subprocess output and
# best-effort parse ports from startup errors.
import weaviate
from utils import extract_ports, suppress_subprocess_output

# The course lab stores the embedded database at
# /home/jovyan/data/collections/collections_assignment_4/.
# This relative path keeps it inside the local assignment folder.
# Try starting Weaviate embedded in this process. connect_to_embedded launches the server binary,
# stores its data under persistence_data_path, and reads environment_variables to enable the
# text2vec-transformers module pointed at the Flask inference server on 127.0.0.1:5000.
# suppress_subprocess_output hides the server's native startup logging from notebook output.
with suppress_subprocess_output():
    try:
        # version is commented out so the installed client uses its default embedded version.
        client = weaviate.connect_to_embedded(
            persistence_data_path="./.collections/04_chatbot",
            #version="1.28.3",
            environment_variables={
                "ENABLE_API_BASED_MODULES": "true",
                "ENABLE_MODULES": "text2vec-transformers",
                "TRANSFORMERS_INFERENCE_API": "http://127.0.0.1:5000/",
            },
        )
    # If embedded startup fails (such as a port conflict), extract HTTP/gRPC ports mentioned in
    # the error and connect to an already-running local server with those ports or the defaults.
    # The resulting module-level `client` is the handle the lesson imports.
    except Exception as e:
        http_port, grpc_port = extract_ports(str(e))
        client = weaviate.connect_to_local(
            port=http_port or 8079,
            grpc_port=grpc_port or 50050,
        )
