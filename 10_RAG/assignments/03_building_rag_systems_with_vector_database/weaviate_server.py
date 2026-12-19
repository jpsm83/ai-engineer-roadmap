import weaviate
from utils import extract_ports, suppress_subprocess_output

# Module 3 assignment uses semantic search, BM25, hybrid search and reranking.
# suppress_subprocess_output silences stdout/stderr while the embedded Weaviate
# binary starts, keeping the lesson's own output clean.
# connect_to_embedded starts a local Weaviate server with its schema persisted
# under ./.collections/03_vector_database. The environment_variables point the
# text2vec and reranker modules at the local inference server on port 5000.
with suppress_subprocess_output():
    try:
        client = weaviate.connect_to_embedded(
            persistence_data_path="./.collections/03_vector_database",
            #version="1.28.3",
            environment_variables={
                "ENABLE_API_BASED_MODULES": "true",
                "ENABLE_MODULES": "text2vec-transformers,reranker-transformers",
                "TRANSFORMERS_INFERENCE_API": "http://127.0.0.1:5000/",
                "RERANKER_INFERENCE_API": "http://127.0.0.1:5000/",
            },
        )
    except Exception as e:
        # If embedded startup fails, extract_ports parses HTTP and gRPC ports
        # from the error text and connect_to_local attaches to an already
        # running Weaviate, falling back to 8079 and 50050.
        http_port, grpc_port = extract_ports(str(e))
        client = weaviate.connect_to_local(
            port=http_port or 8079,
            grpc_port=grpc_port or 50050,
        )
