# L1 - Multi-vector Text Retrieval: ColBERT

import hashlib
import re
import tempfile
import time
import webbrowser
from collections import Counter

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from fastembed import LateInteractionTextEmbedding
from IPython.display import HTML


# ---------------------------------------------------------------------------
# Helper functions from helper.py (needed for local execution)
# ---------------------------------------------------------------------------


# tokenize_late_interaction produces the token strings that line up row for row
# with the vectors ColBERT returns. It inserts ColBERT's document/query marker
# token after [CLS] and drops the model's skip-list tokens, so the printed token
# list has the same length and order as the embedding array.
def tokenize_late_interaction(
    model: LateInteractionTextEmbedding, text: str, is_doc: bool = True
) -> list[str]:
    """
    Tokenize text using the provided late interaction text model, such as Colbert.

    Args:
        model: The late interaction text embedding model
        text: The text to tokenize
        is_doc: Whether the text is a document (True) or a query (False)

    Returns:
        List of token strings including special tokens
    """
    # Colbert adds a special marker token at the beginning of the text, after [CLS]
    # This token is different for documents and queries
    marker_token_id = (
        model.model.DOCUMENT_MARKER_TOKEN_ID
        if is_doc
        else model.model.QUERY_MARKER_TOKEN_ID
    )

    # Tokenize the text using the model's tokenizer
    text_tokenization = model.model.tokenize([text], is_doc=is_doc)[0]

    # Insert the marker token after [CLS] (position 0)
    token_ids = [
        text_tokenization.ids[0],
        marker_token_id,
    ] + text_tokenization.ids[1:]

    # Filter out tokens in skip_list, but keep padding tokens
    filtered_ids = [
        tid
        for tid in token_ids
        if tid not in model.model.skip_list or tid == model.model.pad_token_id
    ]

    # Convert token IDs to token strings
    return [model.model.tokenizer.id_to_token(tid) for tid in filtered_ids]


# _filter_tokens_and_matrix removes display-only tokens (such as padding) from
# the matrix and from both token lists together, so rows and columns stay aligned.
def _filter_tokens_and_matrix(
    similarity_matrix: np.ndarray,
    query_tokens: list[str],
    document_tokens: list[str],
    ignore_tokens: list[str],
) -> tuple[list[str], list[str], np.ndarray]:
    """Filter tokens and similarity matrix by removing ignored tokens."""
    query_mask = np.array([tok not in ignore_tokens for tok in query_tokens])
    doc_mask = np.array([tok not in ignore_tokens for tok in document_tokens])

    filtered_query = [tok for tok in query_tokens if tok not in ignore_tokens]
    filtered_doc = [tok for tok in document_tokens if tok not in ignore_tokens]
    filtered_matrix = similarity_matrix[query_mask][:, doc_mask]

    return filtered_query, filtered_doc, filtered_matrix


# _make_labels_unique appends a position suffix to repeated tokens so the
# heatmap can show the same word several times without collapsing axis labels.
def _make_labels_unique(tokens: list[str]) -> list[str]:
    """Make token labels unique by appending position indices to duplicates.

    Args:
        tokens: List of token strings that may contain duplicates

    Returns:
        List of unique labels with position indices appended to duplicates

    Example:
        >>> _make_labels_unique(['a', 'b', 'a', 'c', 'a'])
        ['a [0]', 'b', 'a [2]', 'c', 'a [4]']
    """
    # Count occurrences of each token
    token_counts = Counter(tokens)

    # Track which occurrence number we're at for each duplicate token
    seen = {}
    unique_labels = []

    for i, token in enumerate(tokens):
        if token_counts[token] > 1:
            # This token appears multiple times - add position index
            unique_labels.append(f"{token} [{i}]")
        else:
            # Unique token - keep as is
            unique_labels.append(token)

    return unique_labels


# _create_maxsim_annotations builds the Plotly shapes (red boxes) and optional
# value labels marking the best document token for each query token.
def _create_maxsim_annotations(
    max_indices: np.ndarray, matrix_t: np.ndarray, show_values: bool
) -> tuple[list[dict], list[dict]]:
    """Create shapes and annotations for MaxSim highlighting.

    Args:
        max_indices: Index of best doc token for each query token
        matrix_t: Transposed similarity matrix (n_doc x n_query)
        show_values: Whether to show value annotations
    """
    shapes = []
    annotations = []

    for j in range(len(max_indices)):
        i = max_indices[j]  # Best doc token index for this query token

        # Add red border rectangle for this MaxSim cell
        shapes.append(
            dict(
                type="rect",
                x0=j - 0.5,
                y0=i - 0.5,
                x1=j + 0.5,
                y1=i + 0.5,
                line=dict(color="#8B0000", width=6),
            )
        )

        # Optionally add text annotation
        if show_values:
            annotations.append(
                dict(
                    x=j,
                    y=i,
                    text=f"<b>{matrix_t[i, j]:.3f}</b>",
                    showarrow=False,
                    font=dict(
                        color="black",
                        size=11,
                        family="Arial, sans-serif",
                    ),
                    bgcolor="rgba(255, 255, 255, 0.85)",
                    borderpad=3,
                    bordercolor="red",
                    borderwidth=1,
                )
            )

    return shapes, annotations


# visualize_maxsim_matrix draws the query-token x document-token similarity
# heatmap and outlines the per-query maxima. This is how the lesson makes late
# interaction visible after the token vectors are computed.
def visualize_maxsim_matrix(
    similarity_matrix: np.ndarray,
    query_tokens: list[str],
    document_tokens: list[str],
    width: int = 800,
    height: int = None,
    ignore_tokens: list[str] = None,
    show_values: bool = False,
) -> go.Figure:
    """
    Visualize a similarity matrix with MaxSim highlighting.

    Creates an interactive heatmap showing token-level similarities between
    query and document tokens. Highlights the maximum similarity values used
    in MaxSim scoring (best document token per query token) with thick red
    borders and optional bold value annotations.

    Args:
        similarity_matrix: Similarity scores of shape (n_query_tokens, n_doc_tokens)
        query_tokens: List of query token strings (displayed on x-axis)
        document_tokens: List of document token strings (displayed on y-axis)
        width: Figure width in pixels
        height: Figure height in pixels. If None, automatically calculated based on token count
        ignore_tokens: List of token strings to filter out (e.g., ["[MASK]", "[PAD]"]).
                      Defaults to ["[MASK]"] to ignore padding tokens.
                      Pass [] to disable filtering.
        show_values: If True, display bold similarity values on MaxSim cells with
                    semi-transparent background for enhanced visibility

    Returns:
        Plotly Figure object with the annotated heatmap

    Example:
        >>> maxsim_fig = visualize_maxsim_matrix(
        ...     similarity_matrix,
        ...     query_tokens,
        ...     document_tokens,
        ...     show_values=True
        ... )
        >>> maxsim_fig.show()
    """
    # Default to ignoring [MASK] tokens
    if ignore_tokens is None:
        ignore_tokens = ["[MASK]"]

    # Filter tokens and matrix
    filtered_query, filtered_doc, filtered_matrix = _filter_tokens_and_matrix(
        similarity_matrix,
        query_tokens,
        document_tokens,
        ignore_tokens,
    )

    # Make labels unique to handle duplicate tokens correctly
    unique_query_labels = _make_labels_unique(filtered_query)
    unique_doc_labels = _make_labels_unique(filtered_doc)

    # Compute MaxSim: for each query token, find max similarity across doc tokens
    max_indices = np.argmax(filtered_matrix, axis=1)  # Best doc token per query

    # Transpose for visualization (doc tokens on y-axis, query tokens on x-axis)
    matrix_t = filtered_matrix.T
    n_doc, n_query = matrix_t.shape

    # Calculate height if not provided
    if height is None:
        cell_height = min(30, width / n_query)
        height = int(cell_height * n_doc + 150)

    # Create heatmap with unique labels
    heatmap_fig = go.Figure(
        go.Heatmap(
            z=matrix_t,
            x=unique_query_labels,
            y=unique_doc_labels,
            colorscale="YlGnBu",
            showscale=True,
            hovertemplate=(
                "Query: %{x}<br>Document: %{y}<br>Similarity: %{z:.3f}<br><extra></extra>"
            ),
            colorbar=dict(title="Similarity"),
        )
    )

    # Add MaxSim highlighting
    shapes, annotations = _create_maxsim_annotations(max_indices, matrix_t, show_values)

    # Update layout
    heatmap_fig.update_layout(
        shapes=shapes,
        annotations=annotations,
        title=dict(
            text=(
                f"Similarity Matrix with MaxSim Highlighting<br>"
                f"Red borders indicate maximum similarity for each query token</sub>"
            ),
            x=0.5,
            xanchor="center",
            y=0.98,
            yanchor="top",
        ),
        xaxis=dict(title="Query Tokens", side="top", tickangle=-45),
        yaxis=dict(title="Document Tokens", autorange="reversed"),
        width=width,
        height=height,
        font=dict(size=11),
        margin=dict(t=150, l=100, r=100, b=80),
    )

    return heatmap_fig


# _get_document_identifier gives each result a stable id for coloring and
# duplicate detection, falling back to an MD5 hash of its text when no id exists.
def _get_document_identifier(result: dict, field: str) -> str:
    """Extract a unique identifier for a document from a result."""
    # Try to use ID if available, otherwise hash the content
    if hasattr(result, "id"):
        return str(result.id)
    elif isinstance(result, dict) and "id" in result:
        return str(result["id"])
    else:
        # Fall back to hashing the content
        content = (
            result.get(field, "")
            if isinstance(result, dict)
            else getattr(result, field, "")
        )
        return hashlib.md5(content.encode()).hexdigest()


# _assign_document_colors maps each unique result id to one pastel color so the
# same document gets the same background in both result columns.
def _assign_document_colors(all_results: list[dict], field: str) -> dict[str, str]:
    """Assign unique pastel colors to each unique document."""
    # Pastel color palette for good readability
    colors = [
        "#FFE5E5",  # Light pink
        "#E5F5FF",  # Light blue
        "#E5FFE5",  # Light green
        "#FFF5E5",  # Light orange
        "#F5E5FF",  # Light purple
        "#FFFFE5",  # Light yellow
        "#E5FFFF",  # Light cyan
        "#FFE5F5",  # Light magenta
        "#F5FFE5",  # Light lime
        "#FFE5CC",  # Light peach
        "#E5E5FF",  # Light lavender
        "#E5FFF5",  # Light mint
    ]

    unique_docs = {}
    color_index = 0

    for result in all_results:
        doc_id = _get_document_identifier(result, field)
        if doc_id not in unique_docs:
            unique_docs[doc_id] = colors[color_index % len(colors)]
            color_index += 1

    return unique_docs


# _highlight_query_words wraps query terms found in a result in a yellow <mark>
# tag (case-insensitive), so a reader can spot lexical matches.
def _highlight_query_words(text: str, query: str) -> str:
    """Highlight query words in text with case-insensitive matching."""
    if not query:
        return text

    # Split query into words, removing punctuation
    query_words = re.findall(r"\w+", query.lower())

    if not query_words:
        return text

    # Create pattern for all query words
    pattern = r"\b(" + "|".join(re.escape(word) for word in query_words) + r")\b"

    # Replace matches with highlighted version (case-insensitive)
    highlighted = re.sub(
        pattern,
        r'<mark style="background-color: #FFEB3B; padding: 2px 4px; border-radius: 3px;">\1</mark>',
        text,
        flags=re.IGNORECASE,
    )

    return highlighted


# display_results_side_by_side renders two ranked result lists side by side in
# HTML. It shares one color per document across columns and badges documents
# that appear on both sides, which is how the ColBERT vs dense ranking is read.
def display_results_side_by_side(
    left_results: list[dict],
    right_results: list[dict],
    left_title: str = "Results A",
    right_title: str = "Results B",
    field: str = "text",
    query: str = None,
) -> HTML:
    """
    Display two lists of search results side-by-side in a two-column layout.

    Args:
        left_results: List of result dictionaries for left column
        right_results: List of result dictionaries for right column
        left_title: Title for the left column
        right_title: Title for the right column
        field: Dictionary field to display from each result
        query: Optional query string to highlight matching words in results

    Returns:
        IPython HTML display object showing results in two columns with:
        - Unique background colors per document for duplicate detection
        - Highlighted query words (if query provided)
        - Duplicate badges for repeated documents
    """
    # Combine all results to assign consistent colors
    all_results = left_results + right_results
    doc_colors = _assign_document_colors(all_results, field)

    # Build position maps for cross-referencing duplicates
    left_positions = {}  # doc_id -> list of positions in left results
    right_positions = {}  # doc_id -> list of positions in right results

    for i, result in enumerate(left_results, start=1):
        doc_id = _get_document_identifier(result, field)
        if doc_id not in left_positions:
            left_positions[doc_id] = []
        left_positions[doc_id].append(i)

    for i, result in enumerate(right_results, start=1):
        doc_id = _get_document_identifier(result, field)
        if doc_id not in right_positions:
            right_positions[doc_id] = []
        right_positions[doc_id].append(i)

    def format_items(results, is_left_column):
        items_html = ""
        for i, result in enumerate(results, start=1):
            doc_id = _get_document_identifier(result, field)
            bg_color = doc_colors[doc_id]

            # Check for duplicates in the opposite column
            opposite_positions = (
                right_positions.get(doc_id, [])
                if is_left_column
                else left_positions.get(doc_id, [])
            )
            has_duplicate = len(opposite_positions) > 0

            # Get text and apply highlighting if query provided
            text = (
                result.get(field, "")
                if isinstance(result, dict)
                else getattr(result, field, "")
            )
            if query:
                text = _highlight_query_words(text, query)

            # Add position badge if document appears in opposite column
            position_badge = ""
            if has_duplicate:
                positions_str = ", ".join(f"#{pos}" for pos in opposite_positions)
                opposite_label = "right" if is_left_column else "left"
                position_badge = f'<span style="display: inline-block; background-color: #FF5722; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.75em; margin-left: 8px; font-weight: bold;">Also in {opposite_label}: {positions_str}</span>'

            items_html += f"""
            <li style='margin-bottom: 15px; background-color: {bg_color}; padding: 10px; border-radius: 5px; border-left: 4px solid {"#FF5722" if has_duplicate else "#ccc"};'>
                {text}{position_badge}
            </li>
            """
        return items_html

    html_content = f"""
    <div style="display: flex; gap: 20px; font-family: sans-serif;">
        <div style="flex: 1; min-width: 0;">
            <h3 style="margin-top: 0;">{left_title}</h3>
            <ol style="padding-left: 20px;">
                {format_items(left_results, is_left_column=True)}
            </ol>
        </div>
        <div style="flex: 1; min-width: 0;">
            <h3 style="margin-top: 0;">{right_title}</h3>
            <ol style="padding-left: 20px;">
                {format_items(right_results, is_left_column=False)}
            </ol>
        </div>
    </div>
    """
    return HTML(html_content)


# show_html writes an IPython HTML object to a temp file and opens it in the
# browser, standing in for notebook display when run as a plain script.
def show_html(html: HTML) -> None:
    """Show an IPython HTML object when running as a plain Python script."""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(html.data)
        path = f.name
    webbrowser.open(f"file://{path}")


# Local adaptation: the notebook uses the "notebook" renderer, which does not
# work in a standalone Python script. "browser" opens the plot in a browser tab.
pio.renderers.default = "browser"

# Load ColBERT
from fastembed import LateInteractionTextEmbedding

# Load ColBERT. LateInteractionTextEmbedding returns one vector per token
# instead of one vector per text; embedding_size is the width of each token
# vector, not the number of tokens.
colbert_model = LateInteractionTextEmbedding(
    model_name="colbert-ir/colbertv2.0"
)
print(colbert_model.embedding_size)

# Create, Tokenize, and Embed Document
# One document walks through the first half of the pipeline: text -> tokens ->
# token embeddings. The token list uses the model's own tokenizer so it matches
# the rows of document_embeddings.
document = """This study examines the environmental benefits of 
electric bus fleets in three major metropolitan areas over a 
two-year period. Our analysis shows that electric buses reduce 
carbon emissions by an average of 65% compared to traditional 
diesel buses, while also decreasing noise pollution in urban 
centers by 40 decibels."""

# Local adaptation: tokenize_late_interaction is defined above (from helper.py)
document_tokens = tokenize_late_interaction(colbert_model, document)
print(document_tokens)

print(len(document_tokens))

# passage_embed returns one (n_doc_tokens, embedding_size) array per text;
# next() pulls that single array out of the generator.
document_embeddings = next(colbert_model.passage_embed([document]))
print(document_embeddings)

# Create, Tokenize, and Embed Query
# Same idea for the query, but query_embed and is_doc=False use ColBERT's query
# mode (query marker token), so each query token also gets its own vector.
query = "advantages of EV cars"

query_embeddings = next(colbert_model.query_embed([query]))
print(query_embeddings.shape)

query_tokens = tokenize_late_interaction(
    colbert_model, query, is_doc=False
)
print(query_tokens)

# Calculate Similarity Matrix Between Query and Document
# Dot every query-token vector against every document-token vector. The result
# is (n_query_tokens, n_doc_tokens), feeding both MaxSim and the heatmap below.
import numpy as np

similarity_matrix = np.dot(query_embeddings, document_embeddings.T)
print(similarity_matrix)

# MaxSim: take the best document token for each query token, then sum those
# best scores. That single number is ColBERT's relevance score for the pair.
maxsim_score = similarity_matrix.max(axis=1).sum()
print(maxsim_score)

# Local adaptation: visualize_maxsim_matrix is defined above (from helper.py)
# The figure filters padding and boxes each query token's best document token,
# showing where the MaxSim sum above came from.
fig = visualize_maxsim_matrix(
    similarity_matrix,
    query_tokens=query_tokens,
    document_tokens=document_tokens,
    width=600,
)
fig.show()

# Importing Text Embedding Model
# A standard dense model for contrast: it maps each whole text to a single
# vector, unlike ColBERT's per-token vectors.
from fastembed import TextEmbedding

dense_model = TextEmbedding("BAAI/bge-small-en-v1.5")

# Creating Collection in Qdrant
# Keep the collection and vector name for easy reference
# One collection stores both representations of each document as named
# vectors. These names are keys that must be reused in the upsert and in the
# query calls to select the right vector space.
collection_name = "colbert-tests"
dense_vector_name = "BAAI-bge-small-en-v1.5"
colbert_vector_name = "colbert-ir-colbertv2.0"

from qdrant_client import QdrantClient, models

# Connect to Qdrant and create a collection
# Local adaptation: the tutorial uses QdrantClient("http://localhost:6333").
# ":memory:" runs Qdrant locally without needing a running server.
client = QdrantClient(":memory:")
client.delete_collection(collection_name)
# create_collection defines a dense space (one vector per document) and a
# multivector space (one vector per token). The multivector uses DOT distance
# with MAX_SIM so Qdrant computes the same max-then-sum score by hand above.
client.create_collection(
    collection_name,
    vectors_config={
        dense_vector_name: models.VectorParams(
            size=dense_model.embedding_size,
            distance=models.Distance.COSINE,
        ),
        colbert_vector_name: models.VectorParams(
            # Size of an individual token vector
            size=colbert_model.embedding_size,
            # Distance function to be used for similarity
            distance=models.Distance.DOT,
            multivector_config=models.MultiVectorConfig(
                # Enable MaxSim comparison for the multivectors
                comparator=models.MultiVectorComparator.MAX_SIM,
            ),
            # Disable HNSW, as it won't be used either way
            hnsw_config=models.HnswConfigDiff(m=0),
        ),
    },
)

# Creating Documents and Adding to Qdrant Collection
# A tiny corpus mixing Qdrant and SQL statements so semantic and lexical
# differences show up in the comparison later.
documents = [
    "Qdrant is a vector database designed for similarity search applications",
    "SQL databases use structured tables with predefined schemas for data storage",
    "Using Qdrant you can store embeddings and perform efficient searches",
    "Traditional SQL queries filter data using exact matches and joins",
    "Qdrant supports multi-vector configurations for late interaction models like ColBERT",
    "SQL performs well for transactional workloads but lacks semantic search capabilities",
    "The Qdrant client allows you to create collections with custom distance metrics",
    "Migrating from SQL to vector databases enables similarity-based retrieval at scale",
    "Qdrant's MaxSim comparator enables token-level similarity scoring for multi-vectors",
    "SQL databases struggle with high-dimensional embeddings unlike specialized vector stores",
]

# upsert stores each document under one id with both vector types and keeps the
# raw text in payload so the query helpers can return it for display.
client.upsert(
    collection_name,
    points=[
        models.PointStruct(
            id=i,
            vector={
                dense_vector_name: next(
                    dense_model.passage_embed([document])
                ),
                colbert_vector_name: next(
                    colbert_model.passage_embed([document])
                ),
            },
            payload={"text": document},
        )
        for i, document in enumerate(documents, start=1)
    ],
)

# Helper Functions for ColBERT and Standard Query
import time


# colbert_query embeds the query as a multivector and searches the ColBERT
# vector space. It times embedding and search separately, then returns only
# payloads (the document text), dropping scores for the side-by-side view.
def colbert_query(q: str, limit: int = 5) -> list[dict]:
    start_time = time.monotonic()
    embedding = next(colbert_model.query_embed(q))
    end_time = time.monotonic()
    print("ColBERT vector generation time:", end_time - start_time)

    start_time = time.monotonic()
    result = client.query_points(
        collection_name,
        query=embedding,
        using=colbert_vector_name,
        limit=limit,
        with_payload=True,
    )
    end_time = time.monotonic()
    print("Query time:", end_time - start_time)

    return [point.payload for point in result.points]


# dense_query is the same search through the single dense vector, giving a
# baseline to compare ranking and latency against ColBERT.
def dense_query(q: str, limit: int = 5) -> list[dict]:
    start_time = time.monotonic()
    embedding = next(dense_model.query_embed(q))
    end_time = time.monotonic()
    print("Dense vector generation time:", end_time - start_time)

    start_time = time.monotonic()
    result = client.query_points(
        collection_name,
        query=embedding,
        using=dense_vector_name,
        limit=limit,
        with_payload=True,
    )
    end_time = time.monotonic()
    print("Query time:", end_time - start_time)

    return [point.payload for point in result.points]


# Creating a Sample Query
# Run one query through both pipelines. The same query string feeds both
# helpers so the side-by-side view compares rankings on equal footing.
query = "search performance in Qdrant"

query_tokens = tokenize_late_interaction(
    colbert_model, query, is_doc=False
)
print(query_tokens)

# Comparing Results from ColBERT and Dense Query
# Query both spaces and display the ranked lists; shared documents get the same
# background color and a badge pointing at their counterpart in the other column.
colbert_hits = colbert_query(query)
dense_hits = dense_query(query)

# Local adaptation: display_results_side_by_side is defined above (from helper.py)
show_html(
    display_results_side_by_side(
        left_results=colbert_hits,
        right_results=dense_hits,
        left_title="ColBERT Results",
        right_title="Dense Results",
        query=query,
    )
)

# Exploring ColBERT Scoring for Top Document Retrieved by ColBERT
# Recompute the winning document's token-level matrix outside Qdrant to confirm
# the stored MAX_SIM score corresponds to the visible MaxSim boxes.
# Get the best match from the ColBERT results and tokenize it
top_document = colbert_hits[0]["text"]
top_document_tokens = tokenize_late_interaction(
    colbert_model, top_document
)

# Calculate the ColBERT representation of the document and query
# Rebundle the winning text and the query as token vectors, then rebuild the
# same dot-product similarity matrix used earlier.
top_document_vector = next(colbert_model.passage_embed([top_document]))
query_vector = next(colbert_model.query_embed([query]))

similarity_matrix = np.dot(query_vector, top_document_vector.T)

fig = visualize_maxsim_matrix(
    similarity_matrix,
    query_tokens=query_tokens,
    document_tokens=top_document_tokens,
    width=600,
)
fig.show()
