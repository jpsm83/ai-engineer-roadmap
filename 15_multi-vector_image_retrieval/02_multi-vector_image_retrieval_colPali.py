# L2 - Multi-vector Image Retrieval: ColPali

import os
from pathlib import Path

# Local adaptation: run relative to this script so the tutorial's
# ro_shared_data/... paths resolve when running from the repo root.
os.chdir(Path(__file__).resolve().parent)

# Local adaptation: helpers for showing notebook output from a plain script.
import tempfile
import webbrowser

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from IPython.display import HTML
from PIL import Image


# show_html writes an IPython HTML object to a temp file and opens it in the
# browser, standing in for notebook display when run as a plain script.
def show_html(html: HTML) -> None:
    """Show an IPython HTML object when running as a plain Python script."""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(html.data)
        path = f.name
    webbrowser.open(f"file://{path}")


# ---------------------------------------------------------------------------
# Helper functions from helper.py (needed for local execution)
# ---------------------------------------------------------------------------

# visualize_image_patches overlays ColPali's patch grid on an image. It asks the
# processor how many patches the image becomes, then draws grid lines so you can
# see which region each token embedding corresponds to.
def visualize_image_patches(
    image: Image.Image,
    processor,
    patch_size: int = 0,
    line_color: str = "red",
    line_width: int = 3,
) -> go.Figure:
    """
    Visualize how an image is divided into patches by ColPali processor.

    Displays the image with grid lines overlaid to show patch boundaries.
    Much faster than creating individual subplots for each patch.

    Args:
        image: PIL Image to visualize
        processor: ColPali processor (BaseVisualRetrieverProcessor subclass)
        patch_size: Patch size for the model (0 for colSmol, specific value for ColPali)
        line_color: Color of the grid lines (default: white)
        line_width: Width of the grid lines in pixels (default: 2)

    Returns:
        Plotly Figure object showing the image with patch grid overlay

    Example:
        >>> from PIL import Image
        >>> image = Image.open("document.png")
        >>> fig = visualize_image_patches(image, processor, patch_size=16)
        >>> fig.show()
    """
    # Resize image to max 600px width while maintaining aspect ratio
    max_width = 600
    if image.width > max_width:
        aspect_ratio = image.height / image.width
        new_width = max_width
        new_height = int(new_width * aspect_ratio)
        image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

    # Get number of patches in each dimension
    n_patches_height, n_patches_width = processor.get_n_patches(
        image_size=image.size, patch_size=patch_size
    )

    # Convert image to numpy array after ensuring RGB format
    img_array = np.array(image.convert("RGB"))
    original_height, original_width = img_array.shape[:2]

    # Calculate patch dimensions
    patch_height = original_height // n_patches_height
    patch_width = original_width // n_patches_width

    # Crop image to show only evenly-divisible patches
    cropped_height = n_patches_height * patch_height
    cropped_width = n_patches_width * patch_width
    img_array = img_array[:cropped_height, :cropped_width]

    # Create figure with the cropped image
    fig = go.Figure(go.Image(z=img_array))

    # Create grid lines as shapes
    shapes = []

    # Vertical lines (including edges at 0 and width)
    for j in range(n_patches_width + 1):
        x_pos = j * patch_width
        shapes.append(
            dict(
                type="line",
                x0=x_pos,
                y0=0,
                x1=x_pos,
                y1=cropped_height,
                line=dict(color=line_color, width=line_width),
            )
        )

    # Horizontal lines (including edges at 0 and height)
    for i in range(n_patches_height + 1):
        y_pos = i * patch_height
        shapes.append(
            dict(
                type="line",
                x0=0,
                y0=y_pos,
                x1=cropped_width,
                y1=y_pos,
                line=dict(color=line_color, width=line_width),
            )
        )

    # Calculate appropriate figure dimensions
    aspect_ratio = cropped_height / cropped_width
    fig_width = image.width
    fig_height = int(fig_width * aspect_ratio) + 100

    # Update layout
    fig.update_layout(
        title=dict(
            text=f"Image Divided into {n_patches_height}×{n_patches_width} Patches",
            x=0.5,
            xanchor="center",
        ),
        xaxis=dict(
            showticklabels=False,
            showgrid=False,
            range=[0, cropped_width],
        ),
        yaxis=dict(
            showticklabels=False,
            showgrid=False,
            range=[cropped_height, 0],
        ),
        width=fig_width,
        height=fig_height,
        shapes=shapes,
        showlegend=False,
        margin=dict(l=10, r=10, t=80, b=10),
    )

    return fig

# display_search_results turns Qdrant search points into an HTML page of images.
# Each point's payload supplies the page image path, and its score is shown as a
# caption; images are inlined as base64 so the browser can render them directly.
def display_search_results(
    results: list,
    layout: str = "vertical",
    max_width: int = 400,
    show_scores: bool = True,
    height_per_image: int = 500,
) -> HTML:
    """
    Display search results with properly scaled images.

    Takes a list of search results containing image paths and displays them
    in a readable format with optional similarity scores. Uses IPython HTML
    display for crisp image rendering without blurring.

    Args:
        results: List of search result objects with .payload["file_path"] and optional .score
        layout: "vertical" for stacked layout (default), "horizontal" for side-by-side
        max_width: Maximum width in pixels for each image (maintains aspect ratio)
        show_scores: If True, display similarity scores as subtitles
        height_per_image: Height allocation per image in vertical layout (unused, kept for compatibility)

    Returns:
        IPython HTML display object with the image display

    Example:
        >>> from qdrant_client import QdrantClient
        >>> client = QdrantClient("http://localhost:6333")
        >>> search_results = client.query_points("collection", query=[0.1]*128)
        >>> display_html = display_search_results(search_results.points, show_scores=True)
        >>> display(display_html)
    """
    n_results = len(results)

    # Extract file paths and scores
    file_paths = [point.payload["file_path"] for point in results]
    scores = [point.score if hasattr(point, "score") else None for point in results]

    # Build HTML based on layout
    if layout == "vertical":
        html_content = '<div style="font-family: sans-serif;">'

        for i, (file_path, score) in enumerate(zip(file_paths, scores)):
            # Load and resize image
            img = Image.open(file_path)
            aspect_ratio = img.height / img.width
            new_width = min(max_width, img.width)
            new_height = int(new_width * aspect_ratio)
            img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # Convert to base64
            img_base64 = pil_image_to_base64(img_resized, format="PNG")

            # Build item HTML
            score_text = (
                f"<h4 style='margin: 10px 0 5px 0;'>Score: {score:.4f}</h4>"
                if score is not None and show_scores
                else ""
            )

            html_content += f"""
            <div style="margin-bottom: 20px;">
                {score_text}
                <img src="data:image/png;base64,{img_base64}" style="max-width: {max_width}px; border: 1px solid #ddd; border-radius: 4px;">
            </div>
            """

        html_content += "</div>"

    else:  # horizontal layout
        html_content = '<div style="display: flex; gap: 15px; font-family: sans-serif; overflow-x: auto;">'

        for i, (file_path, score) in enumerate(zip(file_paths, scores)):
            # Load and resize image
            img = Image.open(file_path)
            aspect_ratio = img.height / img.width
            new_width = min(max_width, img.width)
            new_height = int(new_width * aspect_ratio)
            img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # Convert to base64
            img_base64 = pil_image_to_base64(img_resized, format="PNG")

            # Build item HTML
            score_text = (
                f"<h4 style='margin: 0 0 8px 0; text-align: center;'>Score: {score:.4f}</h4>"
                if score is not None and show_scores
                else ""
            )

            html_content += f"""
            <div style="flex-shrink: 0;">
                {score_text}
                <img src="data:image/png;base64,{img_base64}" style="max-width: {max_width}px; border: 1px solid #ddd; border-radius: 4px;">
            </div>
            """

        html_content += "</div>"

    return HTML(html_content)

# load_or_compute_attention_embeddings returns a DataFrame of page paths and
# their [n_patches, dim] image-token embeddings. With load_precomputed=True it
# reads the cached parquet file; otherwise it runs the model over every PNG in
# the paper folder, keeps only the image-token rows via get_image_mask, and
# writes the cache for later runs.
def load_or_compute_attention_embeddings(
    load_precomputed: bool = True,
    model_name: str = None,
    parquet_path: str = None,
):
    """
    Load or compute embeddings for the "Attention is All You Need" paper images.

    Either loads pre-computed embeddings from a parquet file or computes them
    using ColPali/ColSMOL models. This function is designed for the 10-page
    attention-is-all-you-need paper in ro_shared_data. Returns a pandas DataFrame
    with file paths and embeddings as numpy arrays.

    The function supports two models:
    - vidore/colSmol-256M (CPU-friendly, default)
    - vidore/colpali-v1.3 (GPU, more powerful)

    Cache files are automatically named based on the model:
    - attention-embeddings-colsmol.parquet (for colSmol)
    - attention-embeddings-colpali.parquet (for colpali)

    Args:
        load_precomputed: If True, load from parquet_path; if False, compute embeddings
        model_name: Model name to use (auto-detects CUDA if None)
        parquet_path: Path to parquet file (auto-determined from model_name if None)

    Returns:
        pandas DataFrame with columns: 'file_path' and 'image_embedding' (as numpy arrays)

    Raises:
        FileNotFoundError: If load_precomputed=True but parquet file doesn't exist

    Example:
        >>> # Load precomputed embeddings (auto-detects model)
        >>> df = load_or_compute_attention_embeddings(load_precomputed=True)
        >>> # Compute embeddings for specific model
        >>> df = load_or_compute_attention_embeddings(
        ...     load_precomputed=False,
        ...     model_name="vidore/colpali-v1.3"
        ... )
    """
    import pandas as pd
    import numpy as np
    from pathlib import Path

    # Auto-detect model name if not provided
    if model_name is None:
        # Auto-detect based on CUDA availability
        import torch
        if torch.cuda.is_available():
            model_name = "vidore/colpali-v1.3"
        else:
            model_name = "vidore/colSmol-256M"

    # Auto-determine cache file path based on model
    if parquet_path is None:
        if "colSmol" in model_name or "colsmol" in model_name.lower():
            cache_name = "attention-embeddings-colsmol.parquet"
        elif "colpali" in model_name.lower():
            cache_name = "attention-embeddings-colpali.parquet"
        else:
            cache_name = "attention-embeddings.parquet"
        parquet_path = f"ro_shared_data/attention-is-all-you-need/{cache_name}"

    if not load_precomputed:
        import torch
        from glob import glob
        from tqdm import tqdm
        from PIL import Image

        # Load model and processor
        if "colSmol" in model_name or "colsmol" in model_name.lower():
            from colpali_engine.models import ColIdefics3Processor, ColIdefics3
            processor = ColIdefics3Processor.from_pretrained(model_name)
            model = ColIdefics3.from_pretrained(
                model_name,
                torch_dtype=torch.bfloat16,
                attn_implementation="eager",
                device_map="cpu",
            )
        else:
            from colpali_engine.models import ColPaliProcessor, ColPali
            processor = ColPaliProcessor.from_pretrained(model_name)
            model = ColPali.from_pretrained(
                model_name,
                torch_dtype=torch.bfloat16,
                attn_implementation="eager",
                device_map="cuda" if torch.cuda.is_available() else "cpu",
            )

        # Get all PNG files from attention paper directory
        image_paths = sorted(glob("ro_shared_data/attention-is-all-you-need/*.png"))

        file_paths = []
        embeddings = []

        # Generate embeddings for each image
        for file_path in tqdm(image_paths, desc="Generating attention paper embeddings"):
            # Load image
            image = Image.open(file_path)

            # Process through ColPali/ColSMOL
            batch_images = processor.process_images([image]).to(model.device)
            with torch.no_grad():
                image_embeddings = model(**batch_images).to(dtype=torch.float32)

            # Extract image-only embeddings using mask
            image_mask = processor.get_image_mask(batch_images)
            masked_image_embeddings = image_embeddings[image_mask]

            # Store results (convert to list for parquet compatibility)
            file_paths.append(file_path)
            embeddings.append(masked_image_embeddings.cpu().numpy().tolist())

            # Clean up
            image.close()

        # Create DataFrame
        embeddings_df = pd.DataFrame({
            "file_path": file_paths,
            "image_embedding": embeddings,
        })

        # Save to parquet
        Path(parquet_path).parent.mkdir(parents=True, exist_ok=True)
        embeddings_df.to_parquet(parquet_path, engine="pyarrow")

    else:
        # Load precomputed embeddings
        try:
            embeddings_df = pd.read_parquet(parquet_path, engine="pyarrow")
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Precomputed embeddings file not found at: {parquet_path}\n"
                f"Run with load_precomputed=False to generate the cache."
            )

    # Convert embeddings to numpy arrays if needed
    # When loaded from parquet, embeddings are object arrays containing individual vectors
    # We need to stack them into proper 2D arrays [num_patches, 128]
    first_emb = embeddings_df["image_embedding"].iloc[0]
    if isinstance(first_emb, np.ndarray) and first_emb.dtype == object:
        embeddings_df["image_embedding"] = embeddings_df["image_embedding"].apply(np.stack)
    elif not isinstance(first_emb, np.ndarray):
        embeddings_df["image_embedding"] = embeddings_df["image_embedding"].apply(np.array)

    return embeddings_df

# pil_image_to_base64 encodes a PIL image to a base64 string in memory so
# display_search_results can embed it in an <img> tag without temp files.
def pil_image_to_base64(image: Image.Image, format: str = "PNG") -> str:
    """
    Convert a PIL Image to base64-encoded string.

    Takes a PIL Image object and encodes it as a base64 string
    suitable for use with OpenAI's vision API. The image is saved
    to an in-memory buffer and encoded without creating temporary files.

    Args:
        image: PIL Image object to convert
        format: Image format for encoding (default: "PNG")

    Returns:
        Base64-encoded string representation of the image

    Example:
        >>> from PIL import Image
        >>> img = Image.open("document.png")
        >>> base64_str = pil_image_to_base64(img)
        >>> # Use with OpenAI vision API
        >>> data_url = f"data:image/png;base64,{base64_str}"
    """
    buffer = BytesIO()
    image.save(buffer, format=format)
    buffer.seek(0)
    img_bytes = buffer.read()
    base64_encoded = base64.b64encode(img_bytes)
    return base64_encoded.decode("ascii")


# ---------------------------------------------------------------------------
# Notebook code
# ---------------------------------------------------------------------------

# The following cell is not in the video and just ensures output later in this notebook will render properly.
# Local adaptation: the notebook uses the "notebook" renderer, which does not
# work in a standalone Python script. "browser" opens the plot in a browser tab.
pio.renderers.default = "browser"

#### Loading the ColPali Model

# Expect this cell may take several minutes to finish
# Load whichever ColPali family model fits the machine: full ColPali on CUDA,
# CPU-friendly ColSMOL otherwise. The processor turns images/queries into model
# inputs; the model maps them to per-patch/per-token vectors (the output of
# model(...) is the multivector, and model.dim is the width of each vector).
import torch

is_cuda_available = torch.cuda.is_available()
if is_cuda_available:
    from colpali_engine.models import ColPaliProcessor, ColPali

    model_name = "vidore/colpali-v1.3"
    processor = ColPaliProcessor.from_pretrained(model_name)
    model = ColPali.from_pretrained(
        model_name,
        torch_dtype=torch.bfloat16,
        attn_implementation="eager",
    )
else:
    from colpali_engine.models import ColIdefics3Processor, ColIdefics3

    model_name = "vidore/colSmol-256M"
    processor = ColIdefics3Processor.from_pretrained(model_name)
    model = ColIdefics3.from_pretrained(
        model_name,
        torch_dtype=torch.bfloat16,
        attn_implementation="eager",
    )

print(model_name)

#### Loading a Sample Image and Splitting It Into Patches

# Open one page image to work with. The notebook inline image is followed by a
# browser fallback for plain-script execution.
from IPython.display import Image as JupyterImage

JupyterImage(
    filename="ro_shared_data/attention-is-all-you-need/page-2.png",
    width=480,
)
# Local adaptation: open the sample image in the browser as the notebook would display it.
show_html(
    HTML(
        f'<img src="file://{Path("ro_shared_data/attention-is-all-you-need/page-2.png").resolve()}" width="480">'
    )
)

from PIL import Image

image = Image.open(
    "ro_shared_data/attention-is-all-you-need/page-2.png"
)
print(image.size)

# Local adaptation: visualize_image_patches is defined above (from helper.py)
# Overlay the patch grid on the page so you can see what the model treats as
# one visual token region.
fig = visualize_image_patches(
    image,
    processor,
    patch_size=getattr(model, "patch_size", 0),
    line_color="blue",
)
fig.show()

#### Exploring ColPali Tokenization

# process_images pads and normalizes the image into model inputs. The tokenized
# sequence mixes text tokens and image patch tokens; decode it to see the shape.
batch_images = processor.process_images([image]).to(model.device)
print(batch_images.data.keys())

print("Number of tokens:", len(batch_images.input_ids[0]))

decoded_tokens = processor.decode(batch_images.input_ids[0])
print(decoded_tokens[:50], "...", decoded_tokens[:-50])

#### Exploring Dimensionality of ColPali Document Vectors

# Run the model on the page to get one vector per input token. The mask below
# selects only the image-patch rows, which are the document vectors we store.
with torch.no_grad():
    image_embeddings = model(**batch_images)

print(image_embeddings.shape)

image_mask = processor.get_image_mask(batch_images)
masked_image_embeddings = image_embeddings[image_mask]
print(masked_image_embeddings.shape)

#### Exploring Dimensionality of ColPali Query Vectors

# Encode a query the same way: process_queries adds the query template/marker,
# and the model returns one vector per query token for MaxSim against patches.
query = "How does a single transformer layer look like?"

batch_queries = processor.process_queries([query]).to(model.device)
with torch.no_grad():
    query_embeddings = model(**batch_queries)
print(query_embeddings.shape)

# Remove the padding tokens and the query augmentation tokens
# ColPali pads/augments queries, so strip those before retokenizing to get the
# clean word-like tokens whose indices match the query embeddings.
query_content = processor.decode(batch_queries.input_ids[0])

query_content = query_content.replace(processor.tokenizer.pad_token, "")

query_content = query_content.replace(
    processor.query_augmentation_token, ""
).strip()

# Retokenize the cleaned query
query_tokens = processor.tokenizer.tokenize(query_content)

# Use this cell output to choose a token using its index
print({idx: val for idx, val in enumerate(query_tokens)})

# Number of patches on an image of given size
n_patches = processor.get_n_patches(
    image_size=image.size,
    # The patch_size property is only available for Colpali,
    # but it's not required for Colsmol. So, we extract it
    # with getattr to avoid error.
    patch_size=getattr(model, "patch_size", 0),
)

# Extract just the image tokens from the processed images
image_mask = processor.get_image_mask(batch_images)

#### Generating a Similarity Map for Document Page and a Query Token

# get_similarity_maps_from_embeddings scores every query token against the image
# patches and reshapes each token's scores back onto the page grid. n_patches
# tells it the grid shape; image_mask removes non-image rows from the embeddings.
from colpali_engine.interpretability import (
    get_similarity_maps_from_embeddings,
)

similarity_maps = get_similarity_maps_from_embeddings(
    image_embeddings=image_embeddings,
    query_embeddings=query_embeddings,
    n_patches=n_patches,
    image_mask=image_mask,
)

# Get the similarity map for the "layer" token
# The first index (0) is an image index, while the second (target_token_idx)
# is the index of the selected token
target_token_idx = next(
    idx for idx, val in enumerate(query_tokens) if "layer" in val
)

# Pick the map for that single query token on the first (only) image.
layer_similarity_mask = similarity_maps[0][target_token_idx]

# plot_similarity_map overlays the token-to-patch scores as a heatmap on the
# page, showing which regions the model matched for "layer".
from colpali_engine.interpretability import plot_similarity_map

# Local adaptation: save the plot and open it, since a plain script has no
# notebook inline figure display.
similarity_fig, _ = plot_similarity_map(
    image=image,
    similarity_map=layer_similarity_mask,
    figsize=(8, 8),
    show_colorbar=False,
)
similarity_fig.savefig("similarity_map.png")
webbrowser.open(f"file://{Path('similarity_map.png').resolve()}")

#### Creating the Qdrant Collection and Adding Vectors

from qdrant_client import QdrantClient, models

# Keep the collection and vector name for easy reference
collection_name = "colpali-experiments"
vector_name = "colpali"

# Connect to Qdrant and create a collection
# Local adaptation: the tutorial uses QdrantClient("http://localhost:6333").
# ":memory:" runs Qdrant locally without needing a running server.
client = QdrantClient(":memory:")

# Make sure the collection is empty
if client.collection_exists(collection_name):
    client.delete_collection(collection_name)

# Create it with the target configuration
# One named multivector space stores all page patch embeddings. DOT distance
# with MAX_SIM runs the same per-query-token max-then-sum scoring as ColBERT;
# model.dim is the width of each patch vector.
client.create_collection(
    collection_name,
    vectors_config={
        vector_name: models.VectorParams(
            # Size of an individual token vector
            size=model.dim,
            # Distance function to be used for similarity
            distance=models.Distance.DOT,
            multivector_config=models.MultiVectorConfig(
                # Enable MaxSim comparison for the multivectors
                comparator=models.MultiVectorComparator.MAX_SIM,
            ),
            # Disable HNSW as it won't be used anyway
            hnsw_config=models.HnswConfigDiff(m=0),
        )
    },
)

# Local adaptation: load_or_compute_attention_embeddings is defined above (from helper.py)
from tqdm import tqdm
import uuid

# Load or compute embeddings for all pages
# Set load_precomputed=True to use cached embeddings (fast)
# Set load_precomputed=False to regenerate from model (slow, 2+ min)
embeddings_df = load_or_compute_attention_embeddings(
    load_precomputed=True,
    model_name=model_name,
)

# Upsert embeddings to Qdrant
# Each row becomes one point: id is a fresh UUID, vector is the page's array of
# patch embeddings, and payload keeps the file path used for display later.
for _, row in tqdm(embeddings_df.iterrows()):
    client.upsert(
        collection_name,
        points=[
            models.PointStruct(
                # ID has to be either integer or UUID-like string
                id=uuid.uuid4().hex,
                vector={
                    vector_name: row["image_embedding"],
                },
                payload={
                    "file_path": row["file_path"],
                },
            )
        ],
    )

#### Performing Search with ColPali Vectors

# search embeds a text query into query-token vectors and asks Qdrant to rank
# pages by MAX_SIM. It returns the scored points (with payload) so callers can
# show the pages and their scores.
def search(query: str, limit: int = 3) -> list[models.ScoredPoint]:
    # Process the query
    batch_queries = processor.process_queries([query]).to(model.device)
    with torch.no_grad():
        query_embeddings = model(**batch_queries).to(dtype=torch.float32)
    return client.query_points(
        collection_name,
        query=query_embeddings[0].cpu().numpy(),
        using=vector_name,
        limit=limit,
        with_payload=True,
    ).points

# Local adaptation: display_search_results is defined above (from helper.py)
# display_search_results returns IPython HTML, so show it
# in the browser when running as a script.
# Three demo searches exercise different parts of the paper: the model overview
# diagram, the attention formula, and the results tables.
results = search("model architecture")
show_html(display_search_results(results, layout="horizontal"))

results = search("scaled dot-product attention")
show_html(display_search_results(results, layout="horizontal"))

results = search("experiment results")
show_html(display_search_results(results, layout="horizontal"))
