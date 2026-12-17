import weaviate
from utils import extract_ports, suppress_subprocess_output

# Module 3 assignment uses semantic search, BM25, hybrid search and reranking.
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
        http_port, grpc_port = extract_ports(str(e))
        client = weaviate.connect_to_local(
            port=http_port or 8079,
            grpc_port=grpc_port or 50050,
        )
