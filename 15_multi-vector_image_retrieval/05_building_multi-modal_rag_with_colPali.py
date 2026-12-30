# L5 - Building Multi-modal RAG with ColPali

import os
from pathlib import Path

# Local adaptation: run relative to this script so the tutorial's
# ro_shared_data/... paths resolve when running from the repo root.
os.chdir(Path(__file__).resolve().parent)

import plotly.io as pio

# Local adaptation: the notebook uses the "notebook" renderer, which does not
# work in a standalone Python script. "browser" opens the plot in a browser tab.
pio.renderers.default = "browser"


# ---------------------------------------------------------------------------
# Local adaptation: ensure the local sample parquet files expected by helper.py
# exist, so the tutorial code below can run without the course dataset.
# ---------------------------------------------------------------------------
# _ensure_local_rag_data creates the parquet inputs the helper calls expect if
# they are missing: the original embeddings, the pooled optimization variants,
# and deterministic stand-in RAG query embeddings. Only local files are written.
def _ensure_local_rag_data():
    import numpy as np
    import pandas as pd

    pdfs_dir = Path("ro_shared_data/pdfs")
    original_file = pdfs_dir / "colpali-embeddings-chunk-001.parquet"
    optimized_file = pdfs_dir / "optimized" / "colpali-embeddings-optimized-chunk-001.parquet"
    rag_query_file = pdfs_dir / "rag-query-embeddings.parquet"

    if not original_file.exists():
        source_file = Path(
            "ro_shared_data/attention-is-all-you-need/attention-embeddings-colsmol.parquet"
        )
        if not source_file.exists():
            raise FileNotFoundError(
                f"Local sample embeddings not found at {source_file}. "
                "Run 02_multi-vector_image_retrieval_colPali.py first to generate them."
            )
        source_df = pd.read_parquet(source_file, engine="pyarrow")
        original_df = pd.DataFrame(
            {
                "image_path": source_df["file_path"].tolist(),
                "image_embedding": [
                    np.stack(emb).tolist() for emb in source_df["image_embedding"]
                ],
            }
        )
        pdfs_dir.mkdir(parents=True, exist_ok=True)
        original_df.to_parquet(original_file, engine="pyarrow")

    if not optimized_file.exists():
        import torch
        from colpali_engine.compression.token_pooling import HierarchicalTokenPooler

        original_df = pd.read_parquet(original_file, engine="pyarrow")
        embeddings = [
            np.stack(emb)
            if isinstance(emb, np.ndarray) and emb.dtype == object
            else np.asarray(emb)
            for emb in original_df["image_embedding"]
        ]

        pooler = HierarchicalTokenPooler()

        def hierarchical_token_pooling(arr, pool_factor):
            arr_tensor = torch.from_numpy(arr[np.newaxis, :, :])
            pooled = pooler.pool_embeddings(arr_tensor, pool_factor=pool_factor)
            return pooled.cpu().detach().numpy()[0]

        optimized_rows = []
        for image_path, emb in zip(original_df["image_path"].tolist(), embeddings):
            emb = np.ascontiguousarray(emb, dtype=np.float32)
            if emb.shape[0] == 1024:
                image_part = emb
            else:
                mask = np.any(emb != 0, axis=1)
                if mask.sum() != 1024:
                    raise ValueError(
                        f"Expected 1024 image patch tokens in {image_path}, "
                        f"found shape {emb.shape}."
                    )
                image_part = emb[mask]

            grid = image_part.reshape((32, 32, 128))
            optimized_rows.append(
                {
                    "image_path": image_path,
                    "original": emb.tolist(),
                    "hierarchical_2x": hierarchical_token_pooling(emb, 2).tolist(),
                    "hierarchical_4x": hierarchical_token_pooling(emb, 4).tolist(),
                    "row_pooled": grid.mean(axis=1).tolist(),
                    "column_pooled": grid.mean(axis=0).tolist(),
                }
            )

        optimized_file.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(optimized_rows).to_parquet(optimized_file, engine="pyarrow")

    if not rag_query_file.exists():
        rag_queries = [
            "Describe the concept of the 'one learning algorithm'",
            "Explain the size vs performance tradeoff",
            "What was the coffee mug example used to present?",
            "How does the human brain work?",
        ]
        rng = np.random.default_rng(42)
        query_vectors = rng.normal(
            0, 0.05, size=(len(rag_queries), 32, 128)
        ).astype(np.float32)
        pd.DataFrame(
            {
                "query": rag_queries,
                "query_embedding": [q.tolist() for q in query_vectors],
            }
        ).to_parquet(rag_query_file, engine="pyarrow")


# ---------------------------------------------------------------------------
# Tutorial code
# ---------------------------------------------------------------------------

from IPython.display import Markdown, display
from dotenv import load_dotenv
from openai import OpenAI
import os

load_dotenv()

# Local adaptation: allow retrieval and visualizations to run without an API key.
# The OpenAI client is only built when a key exists; generate_answer below
# returns a notice instead of calling the API when this is None.
openai_api_key = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=openai_api_key) if openai_api_key else None

#### Loading MUVERA

from fastembed.postprocess.muvera import Muvera

# Create MUVERA instance with same config from Lesson 4
# Its output width is 64 clusters x 16 projected dims x 20 reps = 20480, which
# must match the muvera_fde vector size in the collection below.
muvera = Muvera(
    dim=128,  # ColPali embedding dimensionality
    k_sim=6,  # 64 clusters (2^6)
    dim_proj=16,  # Compress to 16 dimensions per cluster
    r_reps=20,  # 20 repetitions
    random_seed=42,
)

#### Creating Qdrant Collection

# Expect this cell may take several minutes to finish
from qdrant_client import QdrantClient, models
from helper import recreate_colpali_optimizations_collection

# Collection from Lesson 3 + MUVERA
collection_name = "colpali-optimizations"

# Local adaptation: create any missing local sample parquet data.
_ensure_local_rag_data()

# Connect to Qdrant
# Local adaptation: the tutorial uses QdrantClient("http://localhost:6333").
# ":memory:" runs Qdrant locally without needing a running server.
qdrant = QdrantClient(":memory:")

# Recreate the collection with all optimizations including MUVERA
# The helper upserts each page under every named vector space (original,
# quantized, pooled, muvera_fde), so later retrievers select one by name.
# Local adaptation: filter to the local attention-is-all-you-need sample docs.
recreate_colpali_optimizations_collection(
    qdrant,
    collection_name,
    muvera=muvera,
    allowed_docs=("attention-is-all-you-need",),
)

#### Loading Precomputed Embeddings of Sample Queries

from helper import load_or_compute_rag_query_embeddings
import numpy as np

# Load precomputed RAG query embeddings
rag_queries_df = load_or_compute_rag_query_embeddings(load_precomputed=True)


# embed_query returns a precomputed ColPali query-token array for one of the
# known RAG queries, matching on exact query text and raising if it is not in the
# table. This stands in for running the ColPali model on arbitrary text.
def embed_query(query_text: str) -> np.ndarray:
    """
    Convert a text query to ColPali embedding using precomputed vectors.
    
    Only supports the precomputed RAG queries. Raises an error for unknown queries.
    """
    # Look up query in the precomputed embeddings DataFrame
    matching_rows = rag_queries_df[rag_queries_df["query"] == query_text]
    
    if len(matching_rows) == 0:
        # Query not found in precomputed embeddings
        available_queries = rag_queries_df["query"].tolist()
        raise ValueError(
            f"Query not found in precomputed embeddings.\n"
            f"Query: '{query_text}'\n"
            f"Available queries:\n" + 
            "\n".join(f"  - {q}" for q in available_queries)
        )
    
    # Return the precomputed embedding as NumPy array
    return np.stack(matching_rows.iloc[0]["query_embedding"])


test_query = "Describe the concept of the 'one learning algorithm'"
test_embedding = embed_query(test_query)
print(test_embedding)

#### Creating Retrieval Helper Functions


# retrieve embeds the query and searches one named vector space. rescore=False
# skips recomputing with full-precision vectors for quantized spaces, keeping
# the benchmark focused on the compressed representation. Returns (path, score)
# pairs for the top_k hits.
def retrieve(
    query_text: str, using: str, top_k: int = 3
) -> list[tuple[str, float]]:
    """
    Retrieve documents using specified optimization method.
    """
    query_embedding = embed_query(query_text)
    results = qdrant.query_points(
        collection_name=collection_name,
        query=query_embedding,
        using=using,
        search_params=models.SearchParams(
            quantization=models.QuantizationSearchParams(rescore=False)
        ),
        limit=top_k,
    )
    return [
        (point.payload["image_path"], point.score)
        for point in results.points
    ]


# retrieve_with_two_stage first asks MUVERA for top_k * prefetch_multiplier
# candidate page ids, then reranks that pool using the named vector space
# (rerank_using). One Qdrant call does both stages via prefetch.
def retrieve_with_two_stage(
    query_text: str,
    top_k: int = 3,
    prefetch_multiplier: int = 5,
    rerank_using: str = "original",
) -> list[tuple[str, float]]:
    """
    Two-stage retrieval: MUVERA for fast candidates, flexible reranking.
    """
    # Embed query with both ColPali and MUVERA
    query_colpali = embed_query(query_text)
    query_muvera = muvera.process_query(query_colpali)

    # Single API call with two-stage retrieval
    results = qdrant.query_points(
        collection_name=collection_name,
        prefetch=[
            models.Prefetch(
                query=query_muvera,
                using="muvera_fde",
                limit=top_k * prefetch_multiplier,
            )
        ],
        query=query_colpali,
        using=rerank_using,
        limit=top_k,
    )

    return [
        (point.payload["image_path"], point.score)
        for point in results.points
    ]


from helper import display_retrieved_documents

# Test the original ColPali retriever
test_query = "How does the human brain work?"
results = retrieve(test_query, using="original", top_k=3)

# Display the retrieved images
fig = display_retrieved_documents(results)
fig.show()

#### RAG Pipeline Helper Function
# Performs retrieval and provides retrieved document pages to VLM to generate a response.
# generate_answer sends the question plus the retrieved page images to the
# OpenAI vision model as a chat message (text part + up to 10 image_url parts).
# It returns the model's Markdown answer, or a notice if no API key is set.

from PIL import Image
from helper import pil_image_to_base64


def generate_answer(
    query_text: str,
    image_paths: list[str],
    model: str = "gpt-4o",
    max_tokens: int = 500,
) -> str:
    """
    Generate answer using OpenAI vision model.
    """
    # Local adaptation: skip the API call when no key is configured.
    if openai_client is None:
        return (
            "OPENAI_API_KEY is not set. Retrieved documents are available above, "
            "but answer generation requires an OpenAI API key."
        )

    # Build the messages array
    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful assistant that "
                "answers questions based on the "
                "provided document images. "
                "Read the images carefully and "
                "provide accurate answers. "
                "Answer in Markdown and highlight "
                "the most important parts"
            ),
        },
    ]

    # Build user message with text and images
    user_content = [{"type": "text", "text": query_text}]

    # Add each image (up to OpenAI's limit of 10)
    for image_path in image_paths[:10]:
        # Load and encode image
        img = Image.open(image_path)
        base64_img = pil_image_to_base64(img)

        user_content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": (f"data:image/png;base64,{base64_img}"),
                },
            }
        )

    messages.append(
        {
            "role": "user",
            "content": user_content,
        }
    )

    # Call OpenAI API
    response = openai_client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
    )

    return response.choices[0].message.content


#### Demonstrating a Simple RAG Pipeline

# Take the pages retrieved for the brain question, pass their paths to the VLM,
# and print the generated answer.
image_paths = [path for path, _ in results]

print(f"Query: {test_query}\n")
answer = generate_answer(test_query, image_paths)
# Local adaptation: print Markdown answer in a plain Python script.
print(answer)

# Run the full retrieve -> generate -> visualize loop for three RAG queries on
# the baseline original ColPali retriever.
queries = [
    "Describe the concept of the 'one learning algorithm'",
    "Explain the size vs performance tradeoff",
    "What was the coffee mug example used to present?",
]

from helper import display_retrieved_documents

for query in queries:
    print("=" * 70)
    print(f"Query: {query}")
    print("=" * 70)

    # Retrieve documents using original ColPali
    results = retrieve(query, using="original", top_k=3)

    # Extract image paths
    image_paths = [path for path, _ in results]

    # Generate answer
    answer = generate_answer(query, image_paths)
    # Local adaptation: print Markdown answer in a plain Python script.
    print(answer)
    print()

    # Visualize the retrieved documents
    fig = display_retrieved_documents(results)
    fig.show()
    print()

#### Testing RAG Pipeline Using Different Optimizations

# Map optimization names to their vector names
# Each tuple is (display label, vector space name from the collection). The
# commented-out entries are other Lesson 3 variants you can re-enable to test.
retrievers = [
    ("Original ColPali", "original"),
    # ("Scalar Quantized", "scalar_quantized"),
    ("Binary Quantized", "binary_quantized"),
    ("Hierarchical 2x", "hierarchical_2x"),
    # ("Hierarchical 4x", "hierarchical_4x"),
    # ("Row Pooled", "row_pooled"),
    # ("Column Pooled", "column_pooled"),
]

for retriever_name, using in retrievers:
    print(f"\nRetriever: {retriever_name}")
    print("-" * 50)

    # Retrieve documents using specified optimization
    results = retrieve(test_query, using=using, top_k=3)

    # Extract image paths
    image_paths = [path for path, _ in results]

    # Generate answer
    answer = generate_answer(test_query, image_paths)
    # Local adaptation: print Markdown answer in a plain Python script.
    print(answer)

    fig = display_retrieved_documents(results)
    fig.show()
    print()

#### Comparing Two-Stage Retrieval with ColPali in the RAG Pipeline

# Compare two-stage retrieval with original ColPali
# Both retrievals run before the loop so the answer and page figures can be
# compared side by side for the same test_query.
comparison_retrievers = [
    (
        "Original ColPali",
        retrieve(test_query, using="original", top_k=3),
    ),
    (
        "Two-Stage (MUVERA + ColPali)",
        retrieve_with_two_stage(
            test_query, rerank_using="original", top_k=3
        ),
    ),
]

for retriever_name, results in comparison_retrievers:
    print(f"\nRetriever: {retriever_name}")
    print("=" * 60)

    # Extract image paths
    image_paths = [path for path, _ in results]

    # Generate answer
    answer = generate_answer(test_query, image_paths)
    # Local adaptation: print Markdown answer in a plain Python script.
    print(answer)
    print()

    # Visualize the results
    fig = display_retrieved_documents(results)
    fig.show()
    print()

#### Testing Different Reranking Strategies with the same MUVERA prefetch

# Test different reranking strategies with same MUVERA prefetch
# The candidate pool always comes from MUVERA; only the rerank space changes,
# showing how much answer quality survives compressed reranking.
reranking_strategies = [
    ("Original ColPali", "original"),
    ("Binary Quantized", "binary_quantized"),
    ("Hierarchical 2x", "hierarchical_2x"),
]

for strategy_name, rerank_using in reranking_strategies:
    print(f"\nMUVERA + {strategy_name}")
    print("=" * 60)

    # Retrieve documents with specified reranking strategy
    results = retrieve_with_two_stage(
        test_query, top_k=3, rerank_using=rerank_using
    )

    # Extract image paths
    image_paths = [path for path, _ in results]

    # Generate answer
    answer = generate_answer(test_query, image_paths)
    # Local adaptation: print Markdown answer in a plain Python script.
    print(answer)
    print()

    fig = display_retrieved_documents(results)
    fig.show()
    print()
