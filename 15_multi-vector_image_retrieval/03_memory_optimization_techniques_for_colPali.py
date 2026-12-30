# L3 - Memory Optimization Techniques for ColPali

import os
from pathlib import Path

# Local adaptation: run relative to this script so the tutorial's
# ro_shared_data/... paths resolve when running from the repo root.
os.chdir(Path(__file__).resolve().parent)

import plotly.io as pio

# Local adaptation: the notebook uses the "notebook" renderer, which does not
# work in a standalone Python script. "browser" opens the plot in a browser tab.
pio.renderers.default = "browser"

LOAD_PRECOMPUTED = True


# ---------------------------------------------------------------------------
# Local adaptation: the course's ro_shared_data/pdfs dataset is not included
# in this repo. This builds the same precomputed parquet files expected by
# helper.py from the locally generated attention-is-all-you-need embeddings
# (created in lesson 2), so the tutorial code below can run unchanged.
# ---------------------------------------------------------------------------
# _ensure_local_course_data builds the parquet caches the tutorial expects from
# the local attention paper embeddings if they are missing. It pads each page's
# patch vectors into the full token layout, precomputes the pooling variants
# with HierarchicalTokenPooler, and writes deterministic stand-in query vectors.
def _ensure_local_course_data(processor):
    import numpy as np
    import pandas as pd
    import torch
    from colpali_engine.compression.token_pooling import HierarchicalTokenPooler
    from PIL import Image

    pdfs_dir = Path("ro_shared_data/pdfs")
    optimized_dir = pdfs_dir / "optimized"
    original_file = pdfs_dir / "colpali-embeddings-chunk-001.parquet"
    optimized_file = optimized_dir / "colpali-embeddings-optimized-chunk-001.parquet"
    query_file = pdfs_dir / "query-embeddings.parquet"

    if original_file.exists() and optimized_file.exists() and query_file.exists():
        return

    source_file = Path(
        "ro_shared_data/attention-is-all-you-need/attention-embeddings-colsmol.parquet"
    )
    if not source_file.exists():
        raise FileNotFoundError(
            f"Local sample data not found at {source_file}. "
            "Run 02_multi-vector_image_retrieval_colPali.py first to generate it."
        )

    pdfs_dir.mkdir(parents=True, exist_ok=True)
    optimized_dir.mkdir(parents=True, exist_ok=True)

    source_df = pd.read_parquet(source_file, engine="pyarrow")
    first_image = Image.open(source_df["file_path"].iloc[0])
    batch_images = processor.process_images([first_image])
    image_mask = processor.get_image_mask(batch_images)[0]
    image_mask = (
        image_mask.numpy() if hasattr(image_mask, "numpy") else np.asarray(image_mask)
    )

    # Tutorial embeddings contain 1031 tokens per page: 1024 image patch tokens
    # (32x32 grid) plus special tokens. Pad the 1024 local patch embeddings with
    # zero vectors for the special tokens so the mask/grid logic matches.
    total_tokens = len(image_mask)
    originals = []
    for emb in source_df["image_embedding"]:
        patches = np.stack(emb).astype(np.float32)
        full = np.zeros((total_tokens, patches.shape[1]), dtype=np.float32)
        full[image_mask] = patches
        originals.append(full)

    original_df = pd.DataFrame(
        {
            "image_path": source_df["file_path"].tolist(),
            "image_embedding": [emb.tolist() for emb in originals],
        }
    )
    original_df.to_parquet(original_file, engine="pyarrow")

    pooler = HierarchicalTokenPooler()

    # Same pooling helper as the tutorial below, used here to fill the cache's
    # hierarchical_2x/4x columns by clustering the page's token vectors.
    def hierarchical_token_pooling(arr, pool_factor):
        arr_tensor = torch.from_numpy(arr[np.newaxis, :, :])
        pooled = pooler.pool_embeddings(arr_tensor, pool_factor=pool_factor)
        return pooled.cpu().detach().numpy()[0]

    optimized_rows = []
    for image_path, emb in zip(source_df["file_path"].tolist(), originals):
        grid = emb[image_mask].reshape((32, 32, 128))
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
    pd.DataFrame(optimized_rows).to_parquet(optimized_file, engine="pyarrow")

    # Deterministic stand-in query embeddings with the tutorial's three queries.
    rng = np.random.default_rng(42)
    query_texts = [
        "coffee mug",
        "size vs performance tradeoff",
        "one learning algorithm",
    ]
    query_vectors = rng.normal(0, 0.05, size=(len(query_texts), 32, 128)).astype(
        np.float32
    )
    pd.DataFrame(
        {
            "query": query_texts,
            "query_embedding": [q.tolist() for q in query_vectors],
        }
    ).to_parquet(query_file, engine="pyarrow")


# ---------------------------------------------------------------------------
# Tutorial code
# ---------------------------------------------------------------------------

#### Loading ColPali

# The processor handles image preprocessing, tokenization, and the image-token
# mask. Only the processor is loaded here because embeddings are precomputed;
# the model is not needed to run the optimizations demo.
from colpali_engine.models import ColPaliProcessor

model_name = "vidore/colpali-v1.3"
processor = ColPaliProcessor.from_pretrained(model_name)

# Local adaptation: build local precomputed data if it does not exist yet.
_ensure_local_course_data(processor)

#### Loading Image Embedding Vectors

from helper import load_sample_image_embeddings

# Load or compute image embeddings using helper function
# that only loads a sample of data
# images_df has one row per page with image_path and the full per-token
# image_embedding; later optimizations all derive from this column.
images_df = load_sample_image_embeddings(
    load_precomputed=LOAD_PRECOMPUTED,
)

# Display some random entries
# Fixed random_state picks the same three pages every run so the plots below
# stay comparable.
sample_df = images_df.sample(n=3, random_state=42)
print(sample_df)

#### Displaying Sample Images from the Collection and their Embedding Vectors

import matplotlib.pyplot as plt
from PIL import Image

# Show the three sampled pages so the embeddings can be tied back to real
# document images.
fig, axarr = plt.subplots(3, 1, figsize=(9, 16))
for i, (_, row) in enumerate(sample_df.iterrows()):
    image = Image.open(row["image_path"])
    axarr[i].imshow(image.convert("RGB"))
# Local adaptation: show the matplotlib figure in a plain Python script.
plt.tight_layout()
plt.show()

images_df["original_shape"] = images_df["image_embedding"].apply(
    lambda x: x.shape
)
print(images_df.sample(n=5))

#### Performing Vector Quantization

# Two small demonstrations of what the Qdrant quantization options do under the
# hood: scalar quantization maps floats into a fixed number of buckets, and
# binary quantization keeps only the sign of each component.
import numpy as np

# Perform bucketing
# 256 bin edges span the value range; argmin finds the nearest bucket to 0.2.
min_value, max_value = -0.8, 1.2
value_space = np.linspace(min_value, max_value, 256)

# Find which bucket index the target value belongs to
target_value = 0.2
bucket_index = np.argmin(np.abs(value_space - target_value))
print(bucket_index)

# Binary quantization: each component becomes 0 or 1 depending on its sign.
simple_vector = 2 * np.random.random(16) - 1.0
binary_vector = (simple_vector > 0).astype(int)
print(simple_vector, "->", binary_vector)

#### Displaying a Sample Image's Tokens and Embedding Vectors

# Process one page to get its image mask, then select the stored embeddings for
# only the image-patch tokens; those 1024 rows reshape into a 32x32x128 grid.
image = Image.open(images_df["image_path"][0])
batch_images = processor.process_images([image])
print(processor.decode(batch_images.input_ids[0]))

image_mask = processor.get_image_mask(batch_images)[0]
print(images_df["image_embedding"][0][image_mask])

patch_size = 32  # the default Colpali patch size
model_dim = 128  # the default Colpali embedding size


# embeddings_grid reshapes the flat list of patch vectors into (row, column,
# dim) so pooling can average along the page's rows or columns.
def embeddings_grid(image_embeddings: np.ndarray):
    """
    Reshape the image embeddings so we have a grid of patches
    and their corresponding embeddings.
    """
    return image_embeddings.reshape((patch_size, patch_size, model_dim))


grid = embeddings_grid(images_df["image_embedding"][0][image_mask])
print(grid)

#### Performing Row and Column Pooling

# Simple pooling cuts the token count by averaging vectors: row_mean_pooling
# averages each row of patches down to 32 vectors, column_mean_pooling averages
# each column, trading spatial detail for much less memory.
def row_mean_pooling(grid_embeddings: np.ndarray) -> np.ndarray:
    return grid_embeddings.mean(axis=1)


def column_mean_pooling(grid_embeddings: np.ndarray) -> np.ndarray:
    return grid_embeddings.mean(axis=0)


print(row_mean_pooling(grid))

print(column_mean_pooling(grid))

#### Performing Hierarchical Pooling

# HierarchicalTokenPooler clusters similar token vectors and replaces each
# cluster with one representative vector. pool_factor=2 or 4 means roughly that
# much reduction in token count, preserving visual structure better than a
# plain mean.
from colpali_engine.compression.token_pooling import (
    HierarchicalTokenPooler,
)

import numpy as np
import torch

pooler = HierarchicalTokenPooler()


def hierarchical_token_pooling(
    arr: np.ndarray, pool_factor: int = 2
) -> np.ndarray:
    """
    Apply hierarchical clustering to a single document embedding.
    """
    # Convert the array to 3D torch tensor
    arr_tensor = torch.from_numpy(arr[np.newaxis, :, :])

    # Apply hierarchical pooling
    pooled = pooler.pool_embeddings(arr_tensor, pool_factor=pool_factor)
    return pooled.cpu().detach().numpy()[0]


# Demonstrate on a single example
# Compare the token count before and after pooling; the reduced array is what
# gets stored under the hierarchical_2x vector name below.
example_embedding = images_df["image_embedding"][0]
print(f"Original shape: {example_embedding.shape}")

# Apply hierarchical token pooling with pool_factor=2
pooled_embedding = hierarchical_token_pooling(
    example_embedding, pool_factor=2
)
print(f"Pooled shape: {pooled_embedding.shape}")

#### Creating Qdrant Collection and Adding Vectors

from qdrant_client import QdrantClient, models

collection_name = "colpali-optimizations"

# One collection with a named vector space per optimization. Each has the same
# 128-dim max-sim setup; the names must match the upsert keys and the
# vector_names list used later to compare methods.
# Connect to Qdrant
# Local adaptation: the tutorial uses QdrantClient("http://localhost:6333", timeout=120).
# ":memory:" runs Qdrant locally without needing a running server.
client = QdrantClient(":memory:", timeout=120)

# Delete collection if it exists
if client.collection_exists(collection_name):
    client.delete_collection(collection_name)

# create_collection only defines the spaces; data arrives in the upsert loop.
# scalar_quantized and binary_quantized store the same original vectors but ask
# Qdrant to compress them on disk, while the pooled spaces store fewer vectors.
print(
    client.create_collection(
        collection_name,
        vectors_config={
            "original": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                on_disk=True,
            ),
            "scalar_quantized": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                # Enable Scalar Quantization for a single named vector
                # and not the entire collection
                quantization_config=models.ScalarQuantization(
                    scalar=models.ScalarQuantizationConfig(
                        type=models.ScalarType.INT8,
                    ),
                ),
                on_disk=True,
            ),
            "binary_quantized": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                # Enable Binary Quantization for a single named vector
                # and not the entire collection
                quantization_config=models.BinaryQuantization(
                    binary=models.BinaryQuantizationConfig(
                        always_ram=True,
                    ),
                ),
                on_disk=True,
            ),
            "hierarchical_2x": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                on_disk=True,
            ),
            "hierarchical_4x": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                on_disk=True,
            ),
            "row_pooled": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                on_disk=True,
            ),
            "column_pooled": models.VectorParams(
                size=128,
                distance=models.Distance.DOT,
                multivector_config=models.MultiVectorConfig(
                    comparator=models.MultiVectorComparator.MAX_SIM,
                ),
                hnsw_config=models.HnswConfigDiff(m=0),
                on_disk=True,
            ),
        },
    )
)

from helper import yield_optimized_embeddings
from tqdm import tqdm

# Local adaptation: filter to the local attention-is-all-you-need sample docs.
allowed_docs = ("attention-is-all-you-need",)

# Use the generator to load optimized embeddings efficiently
# Set load_precomputed=False the first time to compute and save optimizations
# Set load_precomputed=True to load from saved files (much faster!)
# Each yielded pair is one page path plus a dict holding every vector variant
# (original, quantized sources, pooled), all produced from the same embeddings.
for i, (image_path, vectors) in enumerate(
    tqdm(
        yield_optimized_embeddings(load_precomputed=LOAD_PRECOMPUTED, 
                                   allowed_docs=allowed_docs),
        desc="Upserting embeddings"
    )
):
    # Insert each embedding with all optimization variants
    client.upsert(
        collection_name,
        points=[
            models.PointStruct(
                id=i,
                vector={
                    "original": vectors["original"],
                    # Scalar and Binary Quantization are handled internally
                    # by Qdrant engine, so we send original vector
                    "scalar_quantized": vectors["original"],
                    "binary_quantized": vectors["original"],
                    "hierarchical_2x": vectors["hierarchical_2x"],
                    "hierarchical_4x": vectors["hierarchical_4x"],
                    "row_pooled": vectors["row_pooled"],
                    "column_pooled": vectors["column_pooled"],
                },
                payload={
                    "image_path": image_path,
                },
            )
        ],
    )

#### Loading Sample Query Vectors

from helper import load_or_compute_query_embeddings

# Load or compute query embeddings using helper function
# One query multivector per query string; these are the inputs the comparison
# function sends against every named vector space.
queries_df = load_or_compute_query_embeddings(
    load_precomputed=LOAD_PRECOMPUTED,
)
# Local adaptation: pandas loads nested parquet lists as object arrays of
# per-token arrays; stack them back into (tokens, dim) arrays for Qdrant.
queries_df["query_embedding"] = queries_df["query_embedding"].apply(np.stack)

# Extract queries and query embeddings for later use
queries = queries_df["query"].tolist()
query_embeddings = queries_df["query_embedding"].tolist()

# Display the queries
print(queries_df)

# Define all optimization methods to compare
# Order is the display order in the comparison figure; the first entry is the
# unoptimized baseline every other method is judged against.
vector_names = [
    "original",  # Always first (baseline)
    "scalar_quantized",
    "binary_quantized",
    "row_pooled",
    "column_pooled",
    "hierarchical_2x",
    "hierarchical_4x",
]

#### Comparing Different Optimization Methods

from helper import compare_optimization_methods

# Query 1: Coffee mug
# compare_optimization_methods queries every vector name with the same
# query_embedding and returns a figure showing which pages each method ranks,
# so the three calls below exercise different query types.
fig = compare_optimization_methods(
    query=queries[0],
    query_embedding=query_embeddings[0],
    client=client,
    collection_name=collection_name,
    vector_names=vector_names,
    limit=3,
)
fig.show()

# Query 2: Size vs performance tradeoff
fig = compare_optimization_methods(
    query=queries[1],
    query_embedding=query_embeddings[1],
    client=client,
    collection_name=collection_name,
    vector_names=vector_names,
    limit=3,
)
fig.show()

# Query 3: One learning algorithm
fig = compare_optimization_methods(
    query=queries[2],
    query_embedding=query_embeddings[2],
    client=client,
    collection_name=collection_name,
    vector_names=vector_names,
    limit=3,
)
fig.show()
