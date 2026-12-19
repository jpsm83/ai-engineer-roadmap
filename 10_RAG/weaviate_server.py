# Importing this module starts the embedded Weaviate instance used by section 4
# of the tracing lab. utils.extract_ports parses a startup error when the
# embedded process cannot bind its ports, and suppress_subprocess_output hides
# the server's console noise.
import weaviate
from utils import extract_ports, suppress_subprocess_output

# Used by section 4 of the tracing lab. Assignment folders 04 and 05 have
# their own local copies with their own data paths.
# The course lab stores the embedded database at
# /home/jovyan/data/collections/collections_assignment_4/.
# This relative path keeps it inside the local module folder.
# The embedded instance is configured with the transformers vectorizer module
# pointed at the Flask inference server on port 5000. If startup fails, the
# exception text is searched for the HTTP/gRPC ports it wanted, and the client
# connects to an already-running local instance on those ports (falling back
# to 8079/50050). The resulting `client` is what the lesson imports later.
with suppress_subprocess_output():
    try:
        client = weaviate.connect_to_embedded(
            persistence_data_path="./.collections/08_chatbot",
            #version="1.28.3",
            environment_variables={
                "ENABLE_API_BASED_MODULES": "true",
                "ENABLE_MODULES": "text2vec-transformers",
                "TRANSFORMERS_INFERENCE_API": "http://127.0.0.1:5000/",
            },
        )
    except Exception as e:
        http_port, grpc_port = extract_ports(str(e))
        client = weaviate.connect_to_local(
            port=http_port or 8079,
            grpc_port=grpc_port or 50050,
        )
