# L4 - MUVERA Embeddings

import os
from pathlib import Path

# Local adaptation: run relative to this script so the tutorial's
# ro_shared_data/... paths resolve when running from the repo root.
os.chdir(Path(__file__).resolve().parent)

from typing import Any, Iterable, Iterator

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from PIL import Image


# ---------------------------------------------------------------------------
# Helper functions from helper.py (needed for local execution)
# ---------------------------------------------------------------------------

# pdf_to_png_screenshots yields one PIL image per PDF page so the pages can be
# fed to a vision model like ColPali. Conversion happens lazily as pages are
# requested rather than rendering the whole PDF up front.
def pdf_to_png_screenshots(pdf_path: str) -> Iterator[Image.Image]:
    """
    Convert PDF pages to PNG screenshots.

    Takes a path to a PDF file and yields PIL Image objects for each page,
    suitable for use with vision models like ColPali.

    Args:
        pdf_path: Path to the PDF file to convert

    Yields:
        PIL Image objects, one for each page of the PDF

    Raises:
        FileNotFoundError: If the PDF file doesn't exist
        Exception: If the PDF cannot be processed
    """
    try:
        pages = convert_from_path(pdf_path, dpi=300, fmt="png")
        for page in pages:
            yield page
    except FileNotFoundError:
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")
    except Exception as e:
        raise Exception(f"Error processing PDF {pdf_path}: {str(e)}")

# batched groups an iterable into lists of at most n items (the final list may be
# shorter), used to embed images a few at a time without loading them all.
def batched(iterable: Iterable[Any], n: int) -> Iterable[Any]:
    """
    Batch data into lists of length n. The last batch may be shorter.

    Args:
        iterable: An iterable to batch
        n: Batch size

    Yields:
        Lists of up to n items from the iterable
    """
    batch = []
    for item in iterable:
        batch.append(item)
        if len(batch) == n:
            yield batch
            batch = []
    if batch:
        yield batch

# load_or_compute_query_embeddings returns a DataFrame of the three demo
# queries and their ColPali query-token embeddings. load_precomputed=True reads
# the cached parquet file; False runs the ColPali model and writes the cache.
def load_or_compute_query_embeddings(
    load_precomputed: bool = True,
    parquet_path: str = "ro_shared_data/pdfs/query-embeddings.parquet",
):
    """
    Load or compute query embeddings for ColPali.

    Either loads pre-computed query embeddings from a parquet file or computes
    them using the ColPali model. Returns a pandas DataFrame with query text
    and embeddings. The queries, model, and processor are defined internally.

    Args:
        load_precomputed: If True, load from parquet_path; if False, compute embeddings
        parquet_path: Path to parquet file with precomputed embeddings

    Returns:
        pandas DataFrame with columns: 'query' and 'query_embedding'

    Raises:
        FileNotFoundError: If load_precomputed=True but parquet file doesn't exist

    Example:
        >>> # Load precomputed embeddings
        >>> queries_df = load_or_compute_query_embeddings(
        ...     load_precomputed=True
        ... )
        >>> # Compute embeddings
        >>> queries_df = load_or_compute_query_embeddings(
        ...     load_precomputed=False
        ... )
    """
    import pandas as pd
    import torch

    # Define queries internally
    queries = [
        "coffee mug",
        "size vs performance tradeoff",
        "one learning algorithm",
    ]

    if not load_precomputed:
        from colpali_engine.models import ColPali, ColPaliProcessor

        # Load model and processor internally
        model_name = "vidore/colpali-v1.3"
        processor = ColPaliProcessor.from_pretrained(model_name)
        model = ColPali.from_pretrained(
            model_name,
            torch_dtype=torch.bfloat16,
            attn_implementation="eager",
            device_map="cuda" if torch.cuda.is_available() else "cpu",
        )

        # Process queries with the processor
        batch_queries = processor.process_queries(queries)

        # Generate embeddings using the model
        with torch.no_grad():
            query_embeddings = model(**batch_queries)

        # Convert to list format (double precision, CPU, numpy, then list)
        query_embeddings = [
            qe.double().cpu().numpy().tolist() for qe in query_embeddings
        ]

        # Create DataFrame
        queries_df = pd.DataFrame.from_dict(
            {
                "query": queries,
                "query_embedding": query_embeddings,
            }
        )

        # Save queries to the target path
        queries_df.to_parquet(parquet_path, engine="pyarrow")

    else:
        # Load precomputed embeddings
        try:
            queries_df = pd.read_parquet(parquet_path, engine="pyarrow")
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Precomputed embeddings file not found at: {parquet_path}"
            )

    return queries_df

# load_sample_image_embeddings returns up to 100 page paths and their [tokens,
# dim] ColPali embeddings. It prefers the cached first chunk file; otherwise it
# renders PDF pages, embeds them in small batches, and writes a sample parquet.
def load_sample_image_embeddings(
    load_precomputed: bool = True,
    parquet_path: str = "ro_shared_data/pdfs/colpali-embeddings.parquet",
):
    """
    Load or compute a SAMPLE of image embeddings (100 images) for ColPali from PDF documents.

    This is a memory-efficient version of load_or_compute_image_embeddings that loads
    only the first 100 images (~19MB instead of 330MB for all 1,737 images). Use this
    when you need to test or demonstrate functionality without loading the full dataset.

    Either loads pre-computed image embeddings from the first parquet chunk file or computes
    embeddings for the first 100 images by converting PDFs to screenshots and generating
    embeddings using ColPali. Returns a pandas DataFrame with image paths and embeddings
    as numpy arrays.

    When computing embeddings, the function checks if PNG screenshots already exist
    in ro_shared_data/pdfs/screenshots/. If found, PDF conversion is skipped to save
    time. Only the first 100 images are processed and saved as a single chunk.

    When loading, the function loads only the first chunk file (colpali-embeddings-chunk-001.parquet)
    instead of all 18 chunks.

    Args:
        load_precomputed: If True, load from first chunk file; if False, compute embeddings for first 100 images
        parquet_path: Base path for parquet files (used to derive chunk file names)

    Returns:
        pandas DataFrame with columns: 'image_path' and 'image_embedding' (as numpy arrays)
        Limited to 100 images maximum

    Raises:
        FileNotFoundError: If load_precomputed=True but first chunk file or single file don't exist

    Example:
        >>> # Load first 100 precomputed embeddings
        >>> images_df = load_sample_image_embeddings(
        ...     load_precomputed=True
        ... )
        >>> # Compute embeddings for first 100 images
        >>> images_df = load_sample_image_embeddings(
        ...     load_precomputed=False
        ... )
    """
    import pandas as pd
    import numpy as np

    SAMPLE_SIZE = 100  # Number of images to load/compute

    if not load_precomputed:
        import torch
        from pathlib import Path
        from PIL import Image
        from tqdm import tqdm
        from colpali_engine.models import ColPali, ColPaliProcessor

        # Convert PDFs to screenshots (if not already done)
        input_dir = Path("ro_shared_data/pdfs")
        output_dir = Path("ro_shared_data/pdfs/screenshots")
        output_dir.mkdir(parents=True, exist_ok=True)

        # Check if PNG screenshots already exist
        existing_pngs = sorted(output_dir.glob("*.png"))[:SAMPLE_SIZE]
        if existing_pngs:
            print(
                f"Found existing PNG screenshots, will process first {len(existing_pngs)} images."
            )
            image_paths = existing_pngs
        else:
            print("No existing PNG screenshots found, converting first PDFs...")
            pdf_files = sorted(input_dir.glob("*.pdf"))
            image_paths = []
            images_generated = 0

            for file_path in tqdm(pdf_files, desc="Converting PDFs"):
                if images_generated >= SAMPLE_SIZE:
                    break
                page_iterator = pdf_to_png_screenshots(file_path)
                for i, page_image in enumerate(page_iterator, start=1):
                    if images_generated >= SAMPLE_SIZE:
                        break
                    output_file = output_dir / f"{file_path.stem}-page-{i:05d}.png"
                    page_image.save(output_file)
                    image_paths.append(output_file)
                    images_generated += 1

        # Limit to SAMPLE_SIZE images
        image_paths = image_paths[:SAMPLE_SIZE]

        # Load ColPali model and processor
        model_name = "vidore/colpali-v1.3"
        processor = ColPaliProcessor.from_pretrained(model_name)
        model = ColPali.from_pretrained(
            model_name,
            torch_dtype=torch.bfloat16,
            attn_implementation="eager",
            device_map="cuda" if torch.cuda.is_available() else "cpu",
        )

        # Generate embeddings in batches
        import gc

        batch_size = 4
        all_image_paths = []
        all_embeddings = []

        # Prepare output path
        base_path = Path(parquet_path)
        chunk_dir = base_path.parent
        chunk_dir.mkdir(parents=True, exist_ok=True)

        num_batches = (len(image_paths) + batch_size - 1) // batch_size
        for batch_paths in tqdm(
            batched(image_paths, batch_size),
            desc="Generating embeddings (sample)",
            total=num_batches,
        ):
            # Load images just-in-time for this batch
            batch_images_list = [Image.open(path) for path in batch_paths]

            # Process batch
            batch_images = processor.process_images(batch_images_list).to(model.device)
            with torch.no_grad():
                batch_embeddings = model(**batch_images)

                # Accumulate embeddings
                all_embeddings += batch_embeddings.tolist()
                all_image_paths.extend(batch_paths)

            # Clean up to free memory
            for img in batch_images_list:
                img.close()
            del batch_images_list, batch_images, batch_embeddings
            gc.collect()

        # Save as single chunk
        chunk_df = pd.DataFrame.from_dict(
            {
                "image_path": list(map(str, all_image_paths)),
                "image_embedding": all_embeddings,
            }
        )
        chunk_file = chunk_dir / f"{base_path.stem}-sample-chunk-001.parquet"
        chunk_df.to_parquet(chunk_file, engine="pyarrow")

        images_df = chunk_df
        gc.collect()

    else:
        # Load precomputed embeddings from FIRST chunk file only
        from pathlib import Path

        base_path = Path(parquet_path)
        chunk_dir = base_path.parent

        # Try to load first chunk file
        first_chunk_file = chunk_dir / f"{base_path.stem}-chunk-001.parquet"

        if first_chunk_file.exists():
            # Load only the first chunk (100 images)
            images_df = pd.read_parquet(first_chunk_file, engine="pyarrow")
        else:
            # Fall back to loading first 100 rows from single file
            try:
                full_df = pd.read_parquet(parquet_path, engine="pyarrow")
                images_df = full_df.head(SAMPLE_SIZE)
            except FileNotFoundError:
                raise FileNotFoundError(
                    f"Precomputed embeddings not found. Expected either:\n"
                    f"  - First chunk file: {first_chunk_file}\n"
                    f"  - Single file: {parquet_path}\n"
                    f"(Will load first {SAMPLE_SIZE} images only)"
                )

    # Convert embeddings to numpy arrays
    images_df["image_embedding"] = images_df["image_embedding"].apply(np.stack)

    return images_df

# yield_muvera_embeddings streams each stored page and yields its original
# ColPali multivector alongside the MUVERA fixed-dimensional encoding (FDE)
# computed on the fly. Streaming keeps only one parquet chunk in memory at a
# time, which is how the upsert loop ingests many pages cheaply.
def yield_muvera_embeddings(
    muvera,
    load_precomputed: bool = True,
    embeddings_dir: str = "ro_shared_data/pdfs",
):
    """
    Generator that yields MUVERA-compressed ColPali embeddings for efficient Qdrant upsertion.

    This function streams ColPali embeddings chunk-by-chunk, computes MUVERA compression
    on-the-fly, and yields both original and MUVERA embeddings. Designed for memory-efficient
    processing of large datasets without loading all embeddings into memory.

    The function processes all 18 parquet chunks (1,737 images total) and yields each
    image with both its original ColPali multi-vector embeddings and the computed
    MUVERA fixed-dimensional encoding (FDE).

    Args:
        muvera: Muvera instance from fastembed.postprocess.muvera, pre-configured
               with desired parameters (k_sim, dim_proj, r_reps, etc.)
        load_precomputed: If True, load from precomputed ColPali embedding files;
                         if False, compute ColPali embeddings from scratch
                         (Note: MUVERA is always computed on-the-fly)
        embeddings_dir: Directory containing ColPali embedding parquet files
                       (expects colpali-embeddings-chunk-*.parquet files)

    Yields:
        Tuple of (image_path, vectors_dict) where:
        - image_path: str, path to the image file
        - vectors_dict: dict with keys:
            - "colpali_original": numpy array of shape (n_tokens, 128), original multi-vector embeddings
            - "muvera_fde": numpy array of shape (20480,), MUVERA fixed-dimensional encoding

    Example:
        >>> from fastembed.postprocess.muvera import Muvera
        >>> muvera = Muvera(dim=128, k_sim=6, dim_proj=16, r_reps=20, random_seed=42)
        >>>
        >>> for i, (image_path, vectors) in enumerate(yield_muvera_embeddings(muvera)):
        ...     client.upsert(collection, points=[
        ...         models.PointStruct(
        ...             id=i,
        ...             vector={
        ...                 "colpali_original": vectors["colpali_original"],
        ...                 "muvera_fde": vectors["muvera_fde"],
        ...             },
        ...             payload={"image_path": image_path}
        ...         )
        ...     ])
    """
    from pathlib import Path
    import pandas as pd

    embeddings_path = Path(embeddings_dir)

    if load_precomputed:
        # Load mode: read from precomputed ColPali embeddings and compute MUVERA on-the-fly
        chunk_files = sorted(embeddings_path.glob("colpali-embeddings-chunk-*.parquet"))

        if not chunk_files:
            raise FileNotFoundError(
                f"No ColPali embedding files found in {embeddings_path}/\n"
                f"Expected files like: colpali-embeddings-chunk-001.parquet\n"
                f"Run with load_precomputed=False to generate them."
            )

        # Yield from each chunk file
        for chunk_file in chunk_files:
            chunk_df = pd.read_parquet(chunk_file, engine="pyarrow")

            # Convert embeddings to numpy arrays
            chunk_df["image_embedding"] = chunk_df["image_embedding"].apply(np.stack)

            # Process each image in the chunk
            for _, row in chunk_df.iterrows():
                colpali_original = row["image_embedding"]

                # Compute MUVERA FDE on-the-fly
                muvera_fde = muvera.process_document(colpali_original)

                vectors_dict = {
                    "colpali_original": colpali_original,
                    "muvera_fde": muvera_fde,
                }

                yield row["image_path"], vectors_dict

    else:
        # Compute mode: generate ColPali embeddings from scratch, then compute MUVERA
        # This would require loading images and running the ColPali model
        # For now, delegate to existing load_sample_image_embeddings logic
        raise NotImplementedError(
            "Computing ColPali embeddings from scratch is not yet implemented in yield_muvera_embeddings.\n"
            "Please use load_precomputed=True to work with existing embeddings, or use the notebook's\n"
            "existing ColPali embedding generation code."
        )

# display_retrieved_documents stacks the retrieved page images vertically in a
# Plotly figure, each titled with its retrieval score, so a reader can check
# what a search actually returned.
def display_retrieved_documents(
    results: list[tuple[str, float]],
    max_width: int = 350,
    height_per_image: int = 500,
) -> go.Figure:
    """
    Display retrieved document images with similarity scores.

    Creates a vertical stack of document images with their retrieval
    scores displayed as titles. Useful for visualizing RAG retrieval
    results before sending to a generation model.

    Args:
        results: List of (image_path, score) tuples from retrieval
        max_width: Maximum width in pixels for each image (maintains aspect ratio)
        height_per_image: Height allocation per image

    Returns:
        Plotly Figure object with the visualization

    Example:
        >>> results = retrieve_documents("What is AI?", top_k=3)
        >>> fig = display_retrieved_documents(results)
        >>> fig.show()
    """
    from plotly.subplots import make_subplots

    n_results = len(results)

    # Load and resize images
    resized_images = []
    for image_path, _ in results:
        img = Image.open(image_path)
        aspect_ratio = img.height / img.width
        new_width = min(max_width, img.width)
        new_height = int(new_width * aspect_ratio)
        img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        resized_images.append(np.array(img_resized.convert("RGB")))

    # Generate subplot titles with scores
    subplot_titles = [f"Score: {score:.4f}" for _, score in results]

    # Create subplots in vertical layout
    fig = make_subplots(
        rows=n_results,
        cols=1,
        subplot_titles=subplot_titles,
        vertical_spacing=0.02,
    )

    # Add image traces
    for i, img_array in enumerate(resized_images):
        fig.add_trace(go.Image(z=img_array), row=i + 1, col=1)

    # Update layout
    fig.update_xaxes(showticklabels=False, showgrid=False)
    fig.update_yaxes(showticklabels=False, showgrid=False)
    fig.update_layout(
        width=max_width + 100,
        height=height_per_image * n_results,
        showlegend=False,
        margin=dict(l=10, r=10, t=50, b=10),
    )

    return fig

# compare_search_methods runs two search callables n_runs times each, reports
# timing, speedup, and result-ID overlap (precision@limit), and shows both
# result sets. Both callables must return (points, seconds), matching the
# search_* helpers defined later in this script.
def compare_search_methods(
    baseline_search_fn,
    comparison_search_fn,
    baseline_name,
    comparison_name,
    query_text,
    limit=5,
    n_runs=10,
):
    """Compare two search methods by running queries N times.

    Executes baseline and comparison search functions multiple times to calculate
    performance metrics including timing statistics, precision, and speedup. Useful
    for benchmarking different retrieval approaches like ColPali vs MUVERA.

    Args:
        baseline_search_fn: Function that performs baseline search
            Must return tuple of (results, search_time)
        comparison_search_fn: Function that performs comparison search
            Must return tuple of (results, search_time)
        baseline_name: Display name for baseline method (e.g., "ColPali")
        comparison_name: Display name for comparison method (e.g., "MUVERA")
        query_text: The query text for display
        limit: Number of results to return
        n_runs: Number of times to run each query (default: 10)

    Returns:
        Dictionary with comparison metrics:
        - baseline_avg_time, baseline_median_time
        - comparison_avg_time, comparison_median_time
        - avg_speedup, median_speedup
        - precision (overlap ratio)
        - baseline_results, comparison_results

    Example:
        >>> result = compare_search_methods(
        ...     baseline_search_fn=lambda: search_colpali(query_emb, limit=5),
        ...     comparison_search_fn=lambda: search_muvera(query_emb, limit=5),
        ...     baseline_name="ColPali",
        ...     comparison_name="MUVERA",
        ...     query_text="coffee mug",
        ...     limit=5,
        ...     n_runs=10
        ... )
    """
    # Run baseline search N times
    baseline_times = []
    baseline_results = None
    for _ in range(n_runs):
        results, search_time = baseline_search_fn()
        baseline_times.append(search_time)
        baseline_results = results

    # Run comparison search N times
    comparison_times = []
    comparison_results = None
    for _ in range(n_runs):
        results, search_time = comparison_search_fn()
        comparison_times.append(search_time)
        comparison_results = results

    # Calculate timing statistics
    baseline_avg_time = np.mean(baseline_times)
    baseline_median_time = np.median(baseline_times)
    comparison_avg_time = np.mean(comparison_times)
    comparison_median_time = np.median(comparison_times)

    # Extract result IDs
    baseline_ids = [r.id for r in baseline_results[:limit]]
    comparison_ids = [r.id for r in comparison_results[:limit]]

    # Calculate metrics
    overlap = len(set(baseline_ids) & set(comparison_ids))
    precision = overlap / limit
    avg_speedup = (
        baseline_avg_time / comparison_avg_time if comparison_avg_time > 0 else 0
    )
    median_speedup = (
        baseline_median_time / comparison_median_time
        if comparison_median_time > 0
        else 0
    )

    # Print comparison
    print(f"\nQuery: '{query_text}' (ran {n_runs} times)")
    print(
        f"  {baseline_name} avg time: {baseline_avg_time * 1000:.2f}ms "
        f"(median: {baseline_median_time * 1000:.2f}ms)"
    )
    print(
        f"  {comparison_name} avg time:  {comparison_avg_time * 1000:.2f}ms "
        f"(median: {comparison_median_time * 1000:.2f}ms)"
    )
    print(f"  Speedup (avg): {avg_speedup:.1f}x faster")
    print(f"  Speedup (median): {median_speedup:.1f}x faster")
    print(f"  Precision@{limit}: {precision:.1%} ({overlap}/{limit} overlap)")

    # Visualize results if payload with image_path is available
    if (
        baseline_results
        and len(baseline_results) > 0
        and baseline_results[0].payload
        and "image_path" in baseline_results[0].payload
    ):
        # Extract image paths and scores for visualization
        baseline_vis = [
            (point.payload["image_path"], point.score)
            for point in baseline_results[:limit]
        ]
        comparison_vis = [
            (point.payload["image_path"], point.score)
            for point in comparison_results[:limit]
        ]

        # Display baseline results
        print(f"\n{baseline_name} retrieved:")
        fig = display_retrieved_documents(baseline_vis)
        fig.show()

        # Display comparison results
        print(f"\n{comparison_name} retrieved:")
        fig = display_retrieved_documents(comparison_vis)
        fig.show()

    return {
        "baseline_avg_time": baseline_avg_time,
        "baseline_median_time": baseline_median_time,
        "comparison_avg_time": comparison_avg_time,
        "comparison_median_time": comparison_median_time,
        "avg_speedup": avg_speedup,
        "median_speedup": median_speedup,
        "precision": precision,
        "baseline_results": baseline_results,
        "comparison_results": comparison_results,
    }


# ---------------------------------------------------------------------------
# Notebook code
# ---------------------------------------------------------------------------

# The following cell is not in the video and just ensures output later in this notebook will render properly.
# Local adaptation: the notebook uses the "notebook" renderer, which does not
# work in a standalone Python script. "browser" opens the plot in a browser tab.
pio.renderers.default = "browser"

#### Loading MUVERA

# Muvera compresses a variable-length multivector into one fixed-size vector
# (FDE) so a normal HNSW index can approximate MaxSim. k_sim controls clustering,
# dim_proj/number of projections control each projection's size, and r_reps
# repeats the projection and concatenates. The output width is the product of
# the projection settings, here 20480 for a 128-dim token space.
from fastembed.postprocess.muvera import Muvera

muvera = Muvera(
    # Colpali individual token embedding dimensionality
    dim=128,
    # 64 clusters
    k_sim=6,
    # Reduce the dimensionality with Random Projection
    dim_proj=16,
    # Repeat the process 20 times and concat
    # the individual results
    r_reps=20,
    # Random seed to make sure the results
    # are reproducible (default: 42)
    random_seed=42,
)

LOAD_PRECOMPUTED = True

#### Loading Sample Image Embeddings

# Local adaptation: load_sample_image_embeddings is defined above (from helper.py)
# Load or compute image embeddings using helper function
# that only loads a sample of data
images_df = load_sample_image_embeddings(
    load_precomputed=LOAD_PRECOMPUTED,
)

# images_df holds the original ColPali token arrays; the next section derives
# the compressed MUVERA vector for each page from them.
print(f"Loaded {len(images_df)} document pages")
print(images_df.head(3))

#### Generating MUVERA Embeddings

from tqdm import tqdm

# Process all documents with MUVERA
# process_document maps an (n_tokens, 128) array to one 1-D FDE vector, so the
# per-page "muvera_embedding" column becomes a normal single dense vector.
muvera_embeddings = []

for _, row in tqdm(
    images_df.iterrows(), total=len(images_df), desc="MUVERA embeddings"
):
    # Apply MUVERA compression
    muvera_fde = muvera.process_document(row["image_embedding"])
    muvera_embeddings.append(muvera_fde)

# Add to dataframe
images_df["muvera_embedding"] = muvera_embeddings

print(f"\nOriginal shape: {images_df['image_embedding'][0].shape}")
print(f"MUVERA FDE shape: {images_df['muvera_embedding'][0].shape}")

#### Generating Query Embeddings

# Local adaptation: load_or_compute_query_embeddings is defined above (from helper.py)
# Load or compute query embeddings using helper function
queries_df = load_or_compute_query_embeddings(
    load_precomputed=LOAD_PRECOMPUTED,
)

# Extract queries and query embeddings for later use
queries = queries_df["query"].tolist()
query_embeddings = queries_df["query_embedding"].tolist()

print(queries)

import numpy as np

# Process queries with MUVERA
# process_query encodes a query's token vectors into the same FDE space as
# process_document, so a DOT-product search compares query and pages directly.
muvera_query_embeddings = []

for qe in query_embeddings:
    qe_array = np.stack(qe)
    muvera_qe = muvera.process_query(qe_array)
    muvera_query_embeddings.append(muvera_qe)

print(f"Original query shape: {np.stack(query_embeddings[0]).shape}")
print(f"MUVERA query FDE shape: {muvera_query_embeddings[0].shape}")

#### Creating Qdrant Collection and Adding Vectors

from qdrant_client import QdrantClient, models

collection_name = "colpali-optimizations"

# Connect to Qdrant
# Local adaptation: the tutorial uses QdrantClient("http://localhost:6333").
# ":memory:" runs Qdrant locally without needing a running server.
client = QdrantClient(":memory:")

# Delete if exists
if client.collection_exists(collection_name):
    client.delete_collection(collection_name)

# Create collection with dual vectors
# Each point stores both representations: the original per-token multivector
# (exact MAX_SIM) and the single 20480-dim MUVERA FDE (fast HNSW search).
# size 20480 is the MUVERA config's projection output width, not a token dim.
client.create_collection(
    collection_name,
    vectors_config={
        # Original ColPali multivectors
        "colpali_original": models.VectorParams(
            size=128,
            distance=models.Distance.DOT,
            multivector_config=models.MultiVectorConfig(
                comparator=models.MultiVectorComparator.MAX_SIM,
            ),
            hnsw_config=models.HnswConfigDiff(m=0),
            on_disk=True,
        ),
        # MUVERA fixed-dimensional encodings
        "muvera_fde": models.VectorParams(
            size=20480,  # 64 × 16 × 20
            distance=models.Distance.DOT,
            on_disk=True,
            # No multivector config - single vector with HNSW
        ),
    },
)

# Expect this cell may take several minutes to finish
from tqdm import tqdm

# Local adaptation: yield_muvera_embeddings is defined above (from helper.py)
# Stream through embeddings and upsert into Qdrant collection
for i, (image_path, vectors) in enumerate(
    tqdm(
        yield_muvera_embeddings(
            muvera=muvera,
            load_precomputed=LOAD_PRECOMPUTED,
        ),
        desc="Processing and inserting documents",
    )
):
    # Upsert
    client.upsert(
        collection_name,
        points=[
            models.PointStruct(
                # ID
                id=i,
                # Both the original multivector and the MUVERA vector
                vector={
                    "colpali_original": vectors["colpali_original"],
                    "muvera_fde": vectors["muvera_fde"],
                },
                # Store the image path in the payload
                payload={
                    "image_path": image_path,
                },
            )
        ],
    )

# Wait for Qdrant to finish background indexing before timing searches.
print(f"\nInserted {i+1} documents into {collection_name}")

from time import sleep

sleep(5.0)
while True:
    collection_info = client.get_collection(collection_name)
    if collection_info.status == models.CollectionStatus.GREEN:
        break
    sleep(5.0)

print(f"Collection has indexed all the data points")

#### Creating ColPali and MUVERA Search Helper Functions

import time


# Both search helpers return (points, elapsed_seconds) so compare_search_methods
# can time them. search_colpali uses the multivector space, search_muvera uses
# the single-vector FDE space.
def search_colpali(query_embedding, limit=5):
    """Search using original ColPali multivectors"""
    start = time.time()
    results = client.query_points(
        collection_name=collection_name,
        query=query_embedding,
        using="colpali_original",
        limit=limit,
        with_payload=True,
    )
    search_time = time.time() - start
    return results.points, search_time


def search_muvera(query_embedding, limit=5):
    """Search using MUVERA compressed vectors"""
    start = time.time()
    results = client.query_points(
        collection_name=collection_name,
        query=query_embedding,
        using="muvera_fde",
        limit=limit,
        with_payload=True,
    )
    search_time = time.time() - start
    return results.points, search_time


#### Comparing ColPali and MUVERA Search Peformance

# Local adaptation: compare_search_methods is defined above (from helper.py)
# Run the same three queries through exact ColPali and MUVERA search; each call
# prints timing and precision@5 and shows the retrieved page images.
# Query 1: "coffee mug"
query_idx = 0

# Compare results (runs searches 10 times internally)
result_q1 = compare_search_methods(
    baseline_search_fn=lambda: search_colpali(
        query_embeddings[query_idx], limit=5
    ),
    comparison_search_fn=lambda: search_muvera(
        muvera_query_embeddings[query_idx], limit=5
    ),
    baseline_name="ColPali",
    comparison_name="MUVERA",
    query_text=queries[query_idx],
    limit=5,
    n_runs=10,
)

# Query 2: "size vs performance tradeoff"
query_idx = 1

# Compare results (runs searches 10 times internally)
result_q2 = compare_search_methods(
    baseline_search_fn=lambda: search_colpali(
        query_embeddings[query_idx], limit=5
    ),
    comparison_search_fn=lambda: search_muvera(
        muvera_query_embeddings[query_idx], limit=5
    ),
    baseline_name="ColPali",
    comparison_name="MUVERA",
    query_text=queries[query_idx],
    limit=5,
    n_runs=10,
)

# Query 3: "one learning algorithm"
query_idx = 2

# Compare results (runs searches 10 times internally)
result_q3 = compare_search_methods(
    baseline_search_fn=lambda: search_colpali(
        query_embeddings[query_idx], limit=5
    ),
    comparison_search_fn=lambda: search_muvera(
        muvera_query_embeddings[query_idx], limit=5
    ),
    baseline_name="ColPali",
    comparison_name="MUVERA",
    query_text=queries[query_idx],
    limit=5,
    n_runs=10,
)

# Collect all results
results = [result_q1, result_q2, result_q3]

# Calculate averages
avg_speedup = np.mean([r["avg_speedup"] for r in results])
median_speedup = np.mean([r["median_speedup"] for r in results])
avg_precision = np.mean([r["precision"] for r in results])

print("\n" + "=" * 50)
print("AVERAGE PERFORMANCE (across 3 queries)")
print("=" * 50)
print(f"Average speedup (mean): {avg_speedup:.1f}x faster")
print(f"Average speedup (median): {median_speedup:.1f}x faster")
print(f"Average precision@5: {avg_precision:.1%}")

#### Comparing Two-Stage Retrieval and ColPali


# two_stage_retrieval combines both vector spaces in one Qdrant request: the
# inner prefetch uses fast MUVERA to gather a candidate pool, then the outer
# query rescores those candidates with exact ColPali MAX_SIM. It targets high
# recall at near-Dense speed instead of trading accuracy for speed.
def two_stage_retrieval(query_colpali, query_muvera, limit=5):
    """
    Two-stage retrieval using prefetch:
    1. Fast MUVERA search for candidates
    2. Rerank with ColPali for accuracy

    Returns tuple of (results, search_time) like other search functions.
    """

    start = time.time()

    # Single API call with prefetch mechanism
    final_results = client.query_points(
        prefetch=[
            models.Prefetch(
                query=query_muvera,
                using="muvera_fde",
                limit=limit * 10,  # Ten times more
            )
        ],
        collection_name=collection_name,
        query=query_colpali,
        using="colpali_original",
        limit=limit,
        with_payload=True,
    )

    total_time = time.time() - start

    return final_results.points, total_time


# Test two-stage retrieval on first query
# Compare the two-stage pipeline against the exact ColPali baseline on each of
# the three queries, then average the precision results below.
query_idx = 0
print(f'Query: "{queries[query_idx]}"')
print("=" * 60)

# Use compare_search_methods to calculate precision vs ColPali
two_stage_result_q1 = compare_search_methods(
    baseline_search_fn=lambda: search_colpali(
        query_embeddings[query_idx], limit=5
    ),
    comparison_search_fn=lambda: two_stage_retrieval(
        query_embeddings[query_idx],
        muvera_query_embeddings[query_idx],
        limit=5,
    ),
    baseline_name="ColPali",
    comparison_name="Two-stage",
    query_text=queries[query_idx],
    limit=5,
    n_runs=10,
)

# Test two-stage retrieval on second query
query_idx = 1
print(f'Query: "{queries[query_idx]}"')
print("=" * 60)

# Use compare_search_methods to calculate precision vs ColPali
two_stage_result_q2 = compare_search_methods(
    baseline_search_fn=lambda: search_colpali(
        query_embeddings[query_idx], limit=5
    ),
    comparison_search_fn=lambda: two_stage_retrieval(
        query_embeddings[query_idx],
        muvera_query_embeddings[query_idx],
        limit=5,
    ),
    baseline_name="ColPali",
    comparison_name="Two-stage",
    query_text=queries[query_idx],
    limit=5,
    n_runs=10,
)

# Test two-stage retrieval on third query
query_idx = 2
print(f'Query: "{queries[query_idx]}"')
print("=" * 60)

# Use compare_search_methods to calculate precision vs ColPali
two_stage_result_q3 = compare_search_methods(
    baseline_search_fn=lambda: search_colpali(
        query_embeddings[query_idx], limit=5
    ),
    comparison_search_fn=lambda: two_stage_retrieval(
        query_embeddings[query_idx],
        muvera_query_embeddings[query_idx],
        limit=5,
    ),
    baseline_name="ColPali",
    comparison_name="Two-stage",
    query_text=queries[query_idx],
    limit=5,
    n_runs=10,
)

# Collect all two-stage results
# Summarize average latency and average overlap with the exact ColPali ranking.
two_stage_results = [
    two_stage_result_q1,
    two_stage_result_q2,
    two_stage_result_q3,
]

# Calculate averages
avg_two_stage_time = np.mean(
    [r["comparison_avg_time"] for r in two_stage_results]
)
avg_precision = np.mean([r["precision"] for r in two_stage_results])

print("\n" + "=" * 60)
print("TWO-STAGE RETRIEVAL SUMMARY")
print("=" * 60)
print(f"\nAverage two-stage time: {avg_two_stage_time * 1000:.2f}ms")
print(
    f"  Query 1: {two_stage_results[0]['comparison_avg_time'] * 1000:.2f}ms"
)
print(
    f"  Query 2: {two_stage_results[1]['comparison_avg_time'] * 1000:.2f}ms"
)
print(
    f"  Query 3: {two_stage_results[2]['comparison_avg_time'] * 1000:.2f}ms"
)
print(f"\nAverage precision@5 vs ColPali: {avg_precision:.1%}")
