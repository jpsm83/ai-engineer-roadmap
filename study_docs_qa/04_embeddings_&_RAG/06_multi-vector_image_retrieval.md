# Multi-Vector Image Retrieval — Q&A

Fast-reference notes for Kacper Łukawski's *Multi-Vector Image Retrieval* (DeepLearning.AI).
**Dense retrieval limits → late interaction and MaxSim → ColBERT text retrieval → ColPali visual document retrieval → memory optimization → MUVERA compression → two-stage retrieval → multi-modal RAG.**

---

## Part 1 — Multi-vector text retrieval

### Late interaction

**Question: What is multi-vector retrieval?**
**Multi-vector retrieval** stores one vector per token or patch instead of one per document, preserving fine-grained term, layout, and visual matching at the cost of larger indexes and slower scoring.

**Question: What is late interaction?**
**Late interaction** encodes queries and documents independently into vector sequences, then compares them at query time with MaxSim. Document vectors are precomputed like a bi-encoder, while token-level matches remain available like a cross-encoder.

**Question: How does MaxSim score a query against a document?**
For each query token, take its highest similarity against any document token or patch, then sum those maxima over all query tokens. Some models normalize the sum by the query token count.

### ColBERT text retrieval

**Question: How do you embed text with ColBERT?**
Load a supported checkpoint with FastEmbed's `LateInteractionTextEmbedding`, then call `query_embed` for queries and `passage_embed` or `embed` for documents so query and document markers match. Each result has shape `(n_tokens, dim)`.

```python
from fastembed import LateInteractionTextEmbedding

encoder = LateInteractionTextEmbedding(model_name=MODEL_ID)  # supported checkpoint
doc_vectors = next(encoder.passage_embed([document]))       # (n_doc_tokens, dim)
query_vectors = next(encoder.query_embed(query))            # (n_query_tokens, dim)
```

**Question: How do you store and search ColBERT vectors in Qdrant?**
Use a named vector whose `size` is the per-token dimension, `Distance.DOT` for the model's metric, `multivector_config=models.MultiVectorConfig(comparator=models.MultiVectorComparator.MAX_SIM)`, and `hnsw_config=models.HnswConfigDiff(m=0)`. Upsert each document matrix as that named vector and query with `client.query_points`.

```python
from qdrant_client import QdrantClient, models

client = QdrantClient(":memory:")
client.create_collection("documents", vectors_config={
    "colbert": models.VectorParams(
        size=encoder.embedding_size,
        distance=models.Distance.DOT,
        multivector_config=models.MultiVectorConfig(
            comparator=models.MultiVectorComparator.MAX_SIM
        ),
        hnsw_config=models.HnswConfigDiff(m=0),
    )
})
hits = client.query_points("documents", query=query_vectors, using="colbert", limit=5).points
```

**Question: Why is ColBERT search expensive at scale?**
Each document contributes many vectors, scoring compares every query token with every document token, and MaxSim multivectors cannot use an HNSW graph. Qdrant also enforces `sub_vectors × vector_size < 1,048,576` per multivector, so pool or split overlength documents.

---

## Part 2 — Multi-vector image retrieval

### ColPali

**Question: What is ColPali?**
**ColPali** is a visual document retriever combining a vision-language backbone with ColBERT-style late interaction. It embeds a page as patch vectors and a query as token vectors, scoring them with MaxSim without OCR or layout parsing; family members include ColQwen and ColSmol.

**Question: What is a patch-level embedding?**
The processor resizes the page and divides it into a patch grid; a fixed-grid PaliGemma-based ColPali page is a 32 × 32 grid of 1,024 image tokens. The model outputs one vector per patch plus prefix and special tokens, and a mask selects image-patch embeddings.

**Question: How do you run a ColPali-family model today?**
Use `MultiVectorEncoder` from `sentence-transformers` v6 (`pip install -U "sentence-transformers[image]>=6.0.0"`), the current recommended API; `colpali-engine` is deprecated and kept for research. The course's `process_images`, `process_queries`, and `model(**batch)` map to `encode_document`, `encode_query`, and `similarity`; FastEmbed offers `LateInteractionMultimodalEmbedding`.

**Question: How do you embed and score a query against page images?**
Call `model.encode_query` for text and `model.encode_document` for image paths, URLs, or PIL images; `model.similarity` returns the MaxSim score matrix.

```python
from sentence_transformers import MultiVectorEncoder

model = MultiVectorEncoder(MODEL_ID)  # visual-document checkpoint from the current model list
query_embeddings = model.encode_query([query])
page_embeddings = model.encode_document(["page_1.png", "page_2.png"])
scores = model.similarity(query_embeddings, page_embeddings)
```

**Question: How do you index and search page embeddings in Qdrant?**
Reuse the `MAX_SIM` multivector collection with `size` equal to the per-token dimension, storing the page path or ID in the payload. Query with the `encode_query` output and read the returned payload to fetch each page image.

**Question: How can you see which patches matched a query token?**
Overlay per-query-token patch similarities on the page as a heatmap. The current API is `sentence_transformers.multi_vector_encoder.interpretability` (`get_n_patches`, `maxsim_heatmap`); use `MultiVectorMask` to keep only image tokens so rows map to patches. The course uses the older `colpali_engine.interpretability` functions.

**Question: When should you use visual document retrieval instead of OCR?**
Use it for visually rich pages where layout, tables, charts, figures, or scanned text matter and OCR plus chunking is brittle or costly. It needs much more compute and storage per page, so compare quality, latency, and cost before replacing a text pipeline.

---

## Part 3 — Memory optimization

### Quantization

**Question: Why do ColPali embeddings need optimization?**
A page produces roughly a thousand vectors, so float32 storage and MaxSim comparisons grow quickly. Quantization compresses each vector, pooling reduces vector count, and both should be measured against an exact baseline.

**Question: What is scalar quantization?**
**Scalar quantization** maps each float32 component to an 8-bit integer, reducing storage about 4× with small quality loss. Configure it with `models.ScalarQuantization(scalar=models.ScalarQuantizationConfig(type=models.ScalarType.INT8))`, and tune `quantile` if outliers hurt recall.

**Question: What is binary quantization?**
**Binary quantization** stores each component in one bit, or up to two bits with newer encodings, giving up to 32× compression and fast comparisons. It loses more accuracy; enable rescoring and oversampling and test recall on your data.

**Question: How does rescoring work in Qdrant?**
Qdrant searches the quantized copy, then can rescore top candidates with original vectors via `SearchParams(quantization=QuantizationSearchParams(rescore=True, oversampling=...))`; `oversampling` rescores `oversampling × limit` candidates. Binary quantization and TurboQuant at 1–2 bits rescore by default; scalar and TurboQuant at 4–8 bits do not unless requested. Current clients use `memory=models.Memory.PINNED` for quantized vectors and `memory=models.Memory.COLD` for originals (older clients used `always_ram=True` and `on_disk=True`).

**Question: Which quantization method should you use now?**
Qdrant now recommends TurboQuant for many workloads, with 4-bit encoding as default and 8-bit, 2-bit, 1.5-bit, and 1-bit options; scalar and binary remain supported. The course compares scalar and binary as baselines, so benchmark TurboQuant, scalar, and binary on your collection.

### Pooling

**Question: What is row and column pooling?**
Reshape patch embeddings into a `rows × columns × dim` grid and average across one axis, reducing a 32 × 32 grid to 32 vectors: averaging across columns gives one vector per row, and across rows gives one per column. It preserves layout and pairs well with original-vector reranking.

**Question: What is hierarchical token pooling?**
**Hierarchical token pooling** clusters document token vectors with Ward-linkage clustering on cosine similarity and mean-pools each cluster, collapsing redundant patches such as white background. `pool_factor=3` keeps roughly one third of tokens while preserving much retrieval quality when tuned on your data.

**Question: How do you apply hierarchical token pooling now?**
Use `HierarchicalTokenPooling` from `sentence_transformers.multi_vector_encoder.modules` during `encode_document`, on cached embeddings, or as a model pipeline module. The course's `colpali_engine.compression.token_pooling.HierarchicalTokenPooler` is the older equivalent.

```python
from sentence_transformers.multi_vector_encoder.modules import HierarchicalTokenPooling

pooling = HierarchicalTokenPooling(pool_factor=3)
page_embeddings = model.encode_document(images, token_pooling=pooling)
# or pool already encoded embeddings:
page_embeddings = pooling.pool(page_embeddings)
```

**Question: Do quantization and pooling combine?**
Yes; quantization shrinks each stored vector and speeds comparisons, while pooling reduces vector count and index build cost. Test combinations, such as pooled first-stage vectors plus original reranking, against recall, latency, and memory on your data.

---

## Part 4 — MUVERA embeddings

### Fixed-dimensional encodings

**Question: What is MUVERA?**
**MUVERA** converts a variable-length multivector into one **fixed dimensional encoding (FDE)** whose dot product approximates MaxSim. The FDE can use Qdrant's HNSW index for fast approximate search, and exact ColPali MaxSim can rerank candidates in a second stage.

**Question: How does MUVERA build an FDE?**
(1) Independent SimHash projections hash token vectors into one of `2^k_sim` clusters using random hyperplanes; (2) each cluster is summarized, averaging document vectors and filling empty document clusters from the nearest occupied cluster, while queries skip normalization and filling; (3) summaries are randomly projected to `dim_proj` dimensions; (4) clusters and repetitions are concatenated.

**Question: What do the MUVERA parameters control?**
`dim` is token-vector size, `k_sim` sets `2^k_sim` clusters per repetition, `dim_proj` is projected dimension per cluster, and `r_reps` is the number of repetitions. Output size is `r_reps × 2^k_sim × dim_proj`; `dim=128, k_sim=6, dim_proj=16, r_reps=20` yields 20,480 dimensions.

**Question: When does MUVERA need centering?**
FastEmbed's `Muvera` accepts `center`, the corpus mean token vector from `Muvera.compute_center`; provide it for models whose token vectors point in a similar direction, including most models newer than ColBERT v2. Leave `center` unset for ColBERT v2.0, where centering makes results worse.

**Question: How do you encode documents and queries for MUVERA?**
Create one `Muvera` encoder with identical settings for both sides, call `process_document` and `process_query`, and build the Qdrant dense vector with `encoder.embedding_size`. Persist it with `to_dict()` and rebuild it with `from_dict()` wherever queries are embedded so both sides share the same random projections.

```python
from fastembed.postprocess.muvera import Muvera

muvera = Muvera(dim=TOKEN_DIM, k_sim=6, dim_proj=16, r_reps=20)
# center = Muvera.compute_center(document_multivectors)  # when centering is needed
doc_fde = muvera.process_document(doc_multivector)        # (muvera.embedding_size,)
query_fde = muvera.process_query(query_multivector)
```

### Two-stage retrieval

**Question: How do you store and query original multivectors with MUVERA in Qdrant?**
Define two named vectors per point: the original multivector with `MAX_SIM` and `hnsw_config=m=0`, and the MUVERA FDE with `size=muvera.embedding_size`, `Distance.DOT`, and normal HNSW. Upsert both per page, query the FDE directly for MUVERA-only search, or prefetch it and rerank with the original multivector.

```python
hits = client.query_points(
    "pages",
    prefetch=[models.Prefetch(query=query_fde, using="muvera_fde", limit=50)],
    query=query_multivector,
    using="colpali_original",
    limit=5,
    with_payload=True,
).points
```

**Question: How does MUVERA compare with exact search, and why not use quantization alone?**
MUVERA-only search is much faster because it uses one vector with HNSW, but it approximates MaxSim and can miss exact top results. Two-stage retrieval recovers most of the exact ranking at prefetch plus rerank cost; quantization speeds distance computations but does not reduce multivector comparisons or provide an HNSW index for MaxSim fields.

---

## Part 5 — Multi-modal RAG

### Retrieval and generation

**Question: What is multi-modal RAG with ColPali?**
Retrieved pages are page images rather than extracted text chunks: embed the question, retrieve top page images with ColPali (optionally via MUVERA plus rerank), then pass the question and images to a vision-capable model for a grounded answer. The generator reads layout, tables, charts, and text directly from the page.

**Question: How do you retrieve pages and pass them to a vision model?**
Embed the query with the page encoder, query the chosen Qdrant named vector, and keep the payload image paths and scores. Use the OpenAI Responses API (Chat Completions also accepts images) with a vision-capable model id from the provider's current model list, sending the question as `input_text` and each page as an `input_image` data URL.

```python
from openai import OpenAI

client = OpenAI()
response = client.responses.create(
    model=VISION_MODEL_ID,  # vision model from the provider's current model list
    instructions="Answer only from the supplied page images and cite page numbers.",
    input=[{"role": "user", "content": [
        {"type": "input_text", "text": question},
        *[{"type": "input_image", "image_url": f"data:image/png;base64,{b64}",
           "detail": "high"} for b64 in page_images_base64],
    ]}],
)
print(response.output_text)
```

**Question: What should you tune in a ColPali RAG pipeline?**
Compare original, quantized, pooled, MUVERA, and MUVERA plus rerank on recall overlap and answer quality, tracking latency, memory, and image-token cost. Keep `top_k` modest, preserve readable detail for dense pages, and rerank when an approximate stage changes the top results.

**Question: What are the main failure modes to check?**
Small or rotated text, complex charts, and layout-heavy pages can still be misread, and a hit can select the right page but miss the relevant region. Inspect heatmaps, test real queries, and keep an OCR or higher-detail fallback.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Late interaction | Comparing separately encoded query and document token vectors at query time. |
| MaxSim | Sum over query tokens of each token's best similarity to a document token or patch. |
| ColBERT | Late-interaction text retriever producing one vector per token. |
| Multivector | Variable-length matrix of same-shaped vectors stored in one Qdrant point. |
| ColPali | Vision-language retriever that embeds page images as patch vectors and scores with MaxSim. |
| Patch embedding | Vector representation of one image patch. |
| Similarity map | Heatmap of which page patches match a query token or query. |
| Scalar quantization | Compressing each float32 component to an 8-bit integer, about 4× smaller. |
| Binary quantization | Compressing each component to one or more bits, up to 32× smaller. |
| Rescoring | Re-ranking top quantized candidates with original full-precision vectors. |
| Row/column pooling | Mean-pooling patch embeddings across one grid axis. |
| Hierarchical token pooling | Clustering token vectors by similarity and mean-pooling clusters. |
| MUVERA | Compresses a multivector into a fixed-dimensional MaxSim approximation. |
| Two-stage retrieval | Approximate prefetch followed by exact multivector reranking. |
| Multi-modal RAG | Retrieval-augmented generation that passes retrieved images to a vision model. |

---

## Formulas

- **MaxSim:** `S(Q, D) = Σ_{i=1}^{|Q|} max_{j=1}^{|D|} (q_i · d_j)`
- **Multi-vector storage:** `bytes ≈ n_tokens × dim × bytes_per_component` (`4` for float32, `1` for int8, `1/8` for one-bit binary)
- **Quantization compression:** scalar `4×`, binary up to `32×` for one bit per component
- **Row/column pooling:** `(R × C × dim) → (R × dim)` or `(C × dim)`
- **Hierarchical token pooling:** `output_tokens ≈ n_tokens / pool_factor`
- **MUVERA FDE dimension:** `r_reps × 2^k_sim × dim_proj`
- **Rescoring candidates:** `oversampling × limit`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
